# Rate Limiting Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tier bazlı iki katmanlı rate limiting middleware — LLM endpoint'leri için sıkı, genel authenticated endpoint'ler için geniş limitler; abuse ve maliyet kontrolü sağlar.

**Architecture:** Tek bir `rate_limit.py` modülü `BaseHTTPMiddleware` sınıfı içerir; `app.py`'e tek satırla eklenir. Redis fixed-window algoritması (`INCR` + `EXPIRE 60s`, dakika başına sıfırlanır) ile sayaç tutar. Tier bilgisi JWT token'dan `auth.verify_token_tier()` ile okunur; Redis erişilemezse fail-open.

**Tech Stack:** FastAPI `BaseHTTPMiddleware`, Redis asyncio (`request.app.state.redis`), PyJWT (`auth.verify_token_tier`), pytest + `unittest.mock.AsyncMock`

---

### Task 1: Config + Pure Helper Functions

**Files:**
- Create: `rate_limit.py`
- Create: `tests/test_rate_limit.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_rate_limit.py
import os
import pytest

from rate_limit import (
    _muaf_mi,
    _kategori_belirle,
    _limit_al,
    _redis_key,
)


class TestMuafMi:
    def test_auth_prefix(self):
        assert _muaf_mi("/api/auth/login") is True

    def test_auth_prefix_nested(self):
        assert _muaf_mi("/api/auth/refresh") is True

    def test_saglik(self):
        assert _muaf_mi("/saglik") is True

    def test_health(self):
        assert _muaf_mi("/health") is True

    def test_events_suffix(self):
        assert _muaf_mi("/api/dava/abc123/events") is True

    def test_api_dava_not_muaf(self):
        assert _muaf_mi("/api/dava") is False

    def test_koleksiyonlar_not_muaf(self):
        assert _muaf_mi("/api/koleksiyonlar") is False


class TestKategoriBelirle:
    def test_post_dava_llm(self):
        assert _kategori_belirle("POST", "/api/dava") == "llm"

    def test_post_arabuluculuk_llm(self):
        assert _kategori_belirle("POST", "/api/arabuluculuk") == "llm"

    def test_post_icra_llm(self):
        assert _kategori_belirle("POST", "/api/icra") == "llm"

    def test_post_ictihat_toplu_llm(self):
        assert _kategori_belirle("POST", "/api/ictihat/toplu") == "llm"

    def test_post_kontrol_llm(self):
        assert _kategori_belirle("POST", "/api/kontrol") == "llm"

    def test_get_dava_genel(self):
        assert _kategori_belirle("GET", "/api/dava/abc") == "genel"

    def test_get_koleksiyonlar_genel(self):
        assert _kategori_belirle("GET", "/api/koleksiyonlar") == "genel"

    def test_post_bilinmeyen_genel(self):
        assert _kategori_belirle("POST", "/api/bilinmeyen") == "genel"


class TestLimitAl:
    def test_stajyer_llm(self):
        assert _limit_al("stajyer", "llm") == 2

    def test_stajyer_genel(self):
        assert _limit_al("stajyer", "genel") == 10

    def test_solo_pro_llm(self):
        assert _limit_al("solo_pro", "llm") == 5

    def test_solo_pro_genel(self):
        assert _limit_al("solo_pro", "genel") == 30

    def test_buro_standard_llm(self):
        assert _limit_al("buro_standard", "llm") == 10

    def test_buro_standard_genel(self):
        assert _limit_al("buro_standard", "genel") == 60

    def test_buro_pro_llm(self):
        assert _limit_al("buro_pro", "llm") == 30

    def test_buro_pro_genel(self):
        assert _limit_al("buro_pro", "genel") == 200

    def test_bilinmeyen_tier_stajyer_fallback_llm(self):
        assert _limit_al("bilinmeyen", "llm") == 2

    def test_bilinmeyen_tier_stajyer_fallback_genel(self):
        assert _limit_al("bilinmeyen", "genel") == 10


class TestRedisKey:
    def test_llm_format(self):
        key = _redis_key("emre", "llm")
        assert key.startswith("rl:emre:llm:")

    def test_genel_format(self):
        key = _redis_key("testuser", "genel")
        assert key.startswith("rl:testuser:genel:")

    def test_same_minute_same_key(self):
        k1 = _redis_key("u", "llm")
        k2 = _redis_key("u", "llm")
        assert k1 == k2
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /Users/asliozdemir/ai-avukat-asistani
pytest tests/test_rate_limit.py -v 2>&1 | head -15
```

Expected: `ModuleNotFoundError: No module named 'rate_limit'`

- [ ] **Step 3: Create rate_limit.py with config + pure helpers**

```python
# rate_limit.py
"""
Tier bazlı iki katmanlı rate limiting middleware.
"""
import logging
from datetime import datetime, timezone

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from auth import verify_token_tier

logger = logging.getLogger(__name__)

LIMITLER = {
    "stajyer":       {"llm": 2,  "genel": 10},
    "solo_pro":      {"llm": 5,  "genel": 30},
    "buro_standard": {"llm": 10, "genel": 60},
    "buro_pro":      {"llm": 30, "genel": 200},
}

LLM_ENDPOINTLER = frozenset({
    "POST /api/dava",
    "POST /api/arabuluculuk",
    "POST /api/icra",
    "POST /api/ictihat/toplu",
    "POST /api/kontrol",
})

_MUAF_PREFIXLER = ("/api/auth/", "/saglik", "/health")
_MUAF_SONEKLER = ("/events",)


def _muaf_mi(path: str) -> bool:
    for prefix in _MUAF_PREFIXLER:
        if path.startswith(prefix):
            return True
    for suffix in _MUAF_SONEKLER:
        if path.endswith(suffix):
            return True
    return False


def _kategori_belirle(method: str, path: str) -> str:
    anahtar = f"{method.upper()} {path}"
    return "llm" if anahtar in LLM_ENDPOINTLER else "genel"


def _limit_al(tier: str, kategori: str) -> int:
    return LIMITLER.get(tier, LIMITLER["stajyer"])[kategori]


def _redis_key(username: str, kategori: str) -> str:
    now = datetime.now(timezone.utc)
    dk = now.strftime("%Y-%m-%d%H:%M")
    return f"rl:{username}:{kategori}:{dk}"
```

- [ ] **Step 4: Run pure function tests to verify they pass**

```bash
pytest tests/test_rate_limit.py -v 2>&1 | tail -15
```

Expected: `22 passed`

- [ ] **Step 5: Commit**

```bash
git add rate_limit.py tests/test_rate_limit.py
git commit -m "feat(rate-limit): config + pure helper functions + tests"
```

---

### Task 2: RateLimitMiddleware

**Files:**
- Modify: `rate_limit.py` (sona `RateLimitMiddleware` sınıfı eklenir)
- Modify: `tests/test_rate_limit.py` (sona middleware testleri eklenir)

- [ ] **Step 1: Append failing middleware tests to tests/test_rate_limit.py**

Dosyanın sonuna ekle:

```python
# --- Middleware testleri ---

from unittest.mock import AsyncMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from rate_limit import RateLimitMiddleware


def _make_app(redis_mock):
    """Minimal test uygulaması — middleware + üç örnek endpoint."""
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware)
    app.state.redis = redis_mock

    @app.get("/saglik")
    async def saglik():
        return {"ok": True}

    @app.post("/api/dava")
    async def dava():
        return {"ok": True}

    @app.get("/api/koleksiyonlar")
    async def koleksiyonlar():
        return {"ok": True}

    return app


def _make_token(tier: str = "stajyer") -> str:
    from auth import create_token
    return f"Bearer {create_token('testuser', tier)}"


class TestRateLimitMiddleware:
    def test_muaf_endpoint_redis_none(self):
        """Muaf path Redis'e hiç dokunmaz."""
        app = _make_app(None)
        client = TestClient(app)
        r = client.get("/saglik")
        assert r.status_code == 200

    def test_auth_header_yok_gecmeli(self):
        """Authorization header olmayan istek middleware'den geçmeli."""
        app = _make_app(AsyncMock())
        client = TestClient(app)
        r = client.post("/api/dava")
        assert r.status_code == 200

    def test_limit_altinda_istek_200(self):
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": _make_token("stajyer")})
        assert r.status_code == 200

    def test_stajyer_llm_ucuncu_istek_429(self):
        """stajyer LLM limiti 2; 3. istek 429 almalı."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=3)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": _make_token("stajyer")})
        assert r.status_code == 429
        assert "Retry-After" in r.headers
        assert "hata" in r.json()

    def test_buro_pro_llm_otuz_birinci_istek_429(self):
        """buro_pro LLM limiti 30; 31. istek 429 almalı."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=31)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": _make_token("buro_pro")})
        assert r.status_code == 429

    def test_stajyer_upgrade_notu_var(self):
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=3)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": _make_token("stajyer")})
        assert r.status_code == 429
        assert "upgrade_notu" in r.json()

    def test_solo_pro_upgrade_notu_var(self):
        """solo_pro LLM limiti 5; 6. istek 429 + upgrade_notu içermeli."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=6)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": _make_token("solo_pro")})
        assert r.status_code == 429
        assert "upgrade_notu" in r.json()

    def test_buro_pro_upgrade_notu_yok(self):
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=31)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": _make_token("buro_pro")})
        assert r.status_code == 429
        assert "upgrade_notu" not in r.json()

    def test_redis_down_fail_open(self):
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(side_effect=Exception("Redis bağlantı hatası"))
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": _make_token("stajyer")})
        assert r.status_code == 200

    def test_bilinmeyen_tier_stajyer_limiti_uygulanir(self):
        """Bilinmeyen tier → stajyer limitleri (llm=2). count=3 → 429."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=3)
        mock_redis.expire = AsyncMock()
        import jwt
        token = jwt.encode(
            {"sub": "testuser", "tier": "hacker_tier", "exp": 9999999999},
            os.environ["JWT_SECRET"],
            algorithm="HS256",
        )
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 429

    def test_expire_yalnizca_ilk_incr_da_cagirilir(self):
        """count==1 → expire çağrılmalı."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        client.post("/api/dava", headers={"Authorization": _make_token("stajyer")})
        mock_redis.expire.assert_called_once_with(
            mock_redis.incr.call_args[0][0], 60
        )

    def test_expire_sonraki_isteklerde_cagirilmaz(self):
        """count>1 → expire çağrılmamalı."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=2)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        client.post("/api/dava", headers={"Authorization": _make_token("stajyer")})
        mock_redis.expire.assert_not_called()
```

- [ ] **Step 2: Run new tests to verify they fail**

```bash
pytest tests/test_rate_limit.py::TestRateLimitMiddleware -v 2>&1 | head -20
```

Expected: `ImportError: cannot import name 'RateLimitMiddleware' from 'rate_limit'`

- [ ] **Step 3: Add RateLimitMiddleware class to rate_limit.py**

`_redis_key` fonksiyonunun hemen altına ekle:

```python
class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        if _muaf_mi(path):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return await call_next(request)

        token = auth_header[7:]
        try:
            info = verify_token_tier(token)
            username = info["sub"]
            tier = info["tier"]
        except Exception:
            return await call_next(request)

        kategori = _kategori_belirle(request.method, path)
        limit = _limit_al(tier, kategori)
        key = _redis_key(username, kategori)

        r = getattr(getattr(request.app, "state", None), "redis", None)
        if r is None:
            return await call_next(request)

        try:
            count = await r.incr(key)
            if count == 1:
                await r.expire(key, 60)
        except Exception:
            logger.warning("Rate limit Redis erişim hatası — fail open: key=%s", key)
            return await call_next(request)

        if count > limit:
            now = datetime.now(timezone.utc)
            kalan = 60 - now.second
            body: dict = {
                "hata": f"Çok fazla istek. {kalan} saniye sonra tekrar deneyin."
            }
            if tier in ("stajyer", "solo_pro"):
                body["upgrade_notu"] = (
                    "Solo Pro planına geçerek limitinizi artırabilirsiniz."
                    if tier == "stajyer"
                    else "Büro Standard planına geçerek limitinizi artırabilirsiniz."
                )
            return JSONResponse(
                status_code=429,
                content=body,
                headers={"Retry-After": str(kalan)},
            )

        return await call_next(request)
```

- [ ] **Step 4: Run all rate limit tests to verify they pass**

```bash
pytest tests/test_rate_limit.py -v
```

Expected: `34 passed` (22 pure function tests + 12 middleware tests)

- [ ] **Step 5: Commit**

```bash
git add rate_limit.py tests/test_rate_limit.py
git commit -m "feat(rate-limit): RateLimitMiddleware + integration tests"
```

---

### Task 3: Wire RateLimitMiddleware into app.py

**Files:**
- Modify: `app.py` (satır ~38 import, satır ~286 middleware kaydı)

- [ ] **Step 1: Add import to app.py**

`app.py` satır 38'deki `from fastapi.middleware.cors import CORSMiddleware` satırından hemen sonra ekle:

```python
from rate_limit import RateLimitMiddleware
```

- [ ] **Step 2: Register middleware after CORSMiddleware block**

`app.py`'deki `app.add_middleware(CORSMiddleware, ...)` bloğunun (kapanış parantezinin) hemen altına ekle:

```python
app.add_middleware(RateLimitMiddleware)
```

Bu ekleme sonrasında ilgili bölüm şöyle görünmeli:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://tauri.localhost",
        "https://tauri.localhost",
        "tauri://localhost",
        "http://localhost:1420",
        "http://localhost:5173",
    ],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(RateLimitMiddleware)
```

- [ ] **Step 3: Run existing test suite to verify no regressions**

```bash
pytest tests/ -v --ignore=tests/test_rate_limit.py -x 2>&1 | tail -20
```

Expected: aynı sonuçlar — middleware, Bearer token içermeyen test isteklerini fark etmeden geçirir.

- [ ] **Step 4: Commit**

```bash
git add app.py
git commit -m "feat(rate-limit): register RateLimitMiddleware in app.py"
```

---

## Self-Review

**1. Spec coverage:**
- ✅ Tier tablosu — stajyer/solo_pro/buro_standard/buro_pro × llm/genel (tüm 8 değer)
- ✅ LLM_ENDPOINTLER — 5 endpoint (dava/arabuluculuk/icra/ictihat/toplu/kontrol)
- ✅ Muaf endpoint'ler — /api/auth/*, /saglik, /health, *events
- ✅ Redis key yapısı — `rl:{username}:{kategori}:{YYYY-MM-DDHH:MM}`
- ✅ INCR + EXPIRE 60s yalnızca count==1'de
- ✅ 429 response — hata mesajı + Retry-After header
- ✅ upgrade_notu — stajyer + solo_pro'da var, buro_* tier'larında yok
- ✅ fail open — Redis exception → istek geçer, log atılır
- ✅ Bilinmeyen tier → stajyer limitleri (LIMITLER.get fallback)
- ✅ Token yok/geçersiz → middleware geçer, require_auth halleder
- ✅ app.py entegrasyonu — import + add_middleware

**2. Placeholder scan:** Tüm adımlar gerçek kod, gerçek komut, gerçek beklenti içeriyor. ✅

**3. Type consistency:** `verify_token_tier()` → `{"sub": str, "tier": str}` — Task 2'de `info["sub"]` ve `info["tier"]` olarak kullanılıyor. ✅
