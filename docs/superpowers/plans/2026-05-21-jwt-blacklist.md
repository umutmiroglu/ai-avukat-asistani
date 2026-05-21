# JWT Token Blacklist Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Redis-based JWT token revocation so logout and admin force-revoke immediately invalidate active tokens.

**Architecture:** Each logout/revoke writes a unix timestamp to `bl:user:{username}` in Redis (TTL 7 days). Every authenticated request compares the token's `iat` against this timestamp — `iat < revoke_time` → 401. SSE endpoints cannot use `Depends` so they call `check_blacklist` manually after `verify_token`. Redis errors fail-open.

**Tech Stack:** PyJWT (`jwt`), FastAPI `Request` injection, `redis.asyncio`, existing `auth.py`/`app.py` patterns.

---

### Task 1: `check_blacklist` helper + `verify_token_tier` iat

**Files:**
- Modify: `auth.py`
- Create: `tests/test_blacklist.py`

This task adds the low-level building blocks: `verify_token_tier` returns `iat`, and the new async `check_blacklist` helper is unit-tested with a mock Redis.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_blacklist.py
"""JWT blacklist — birim testleri."""
import pytest
from unittest.mock import AsyncMock
from fastapi import HTTPException

from auth import check_blacklist, verify_token_tier, create_token


# ── verify_token_tier iat alanı ───────────────────────────────────────────────

def test_verify_token_tier_iat_donus():
    """verify_token_tier iat içermeli."""
    token = create_token("ali", "stajyer")
    info = verify_token_tier(token)
    assert "iat" in info
    assert isinstance(info["iat"], int)
    assert info["iat"] > 0


def test_verify_token_tier_iat_sifir_eksik_token():
    """iat alanı olmayan token için 0 varsayılmalı."""
    import jwt as _jwt, os
    secret = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
    # iat'sız token üret
    raw = _jwt.encode({"sub": "ali", "tier": "stajyer"}, secret, algorithm="HS256")
    info = verify_token_tier(raw)
    assert info["iat"] == 0


# ── check_blacklist ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_check_blacklist_kayit_yok_gecerli():
    """Redis'te kayıt yoksa istek geçmeli."""
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    await check_blacklist("ali", 1000, redis)  # fırlatmamalı


@pytest.mark.asyncio
async def test_check_blacklist_iat_oncesi_401():
    """Token iat < revoke_time → 401."""
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="2000.0")
    with pytest.raises(HTTPException) as exc_info:
        await check_blacklist("ali", 1000, redis)
    assert exc_info.value.status_code == 401
    assert "Oturum sonlandırıldı" in exc_info.value.detail


@pytest.mark.asyncio
async def test_check_blacklist_iat_sonrasi_gecerli():
    """Token iat >= revoke_time → geçerli."""
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="1000.0")
    await check_blacklist("ali", 2000, redis)  # fırlatmamalı


@pytest.mark.asyncio
async def test_check_blacklist_iat_esit_gecerli():
    """Token iat == revoke_time → geçerli (yeni login senaryosu)."""
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="1000.0")
    await check_blacklist("ali", 1000, redis)  # fırlatmamalı


@pytest.mark.asyncio
async def test_check_blacklist_iat_sifir_revoke_var_401():
    """iat=0 (eksik) + revoke_time var → 401 (güvenli varsayılan)."""
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="500.0")
    with pytest.raises(HTTPException) as exc_info:
        await check_blacklist("ali", 0, redis)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_check_blacklist_redis_hata_fail_open():
    """Redis exception → fail open (istek geçmeli)."""
    redis = AsyncMock()
    redis.get = AsyncMock(side_effect=Exception("Redis bağlantı hatası"))
    await check_blacklist("ali", 1000, redis)  # fırlatmamalı


@pytest.mark.asyncio
async def test_check_blacklist_dogru_key():
    """Redis bl:user:{username} key'iyle sorgulanmalı."""
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    await check_blacklist("emre", 1000, redis)
    redis.get.assert_called_once_with("bl:user:emre")
```

- [ ] **Step 2: Testlerin başarısız olduğunu doğrula**

```bash
cd /Users/asliozdemir/ai-avukat-asistani
pytest tests/test_blacklist.py -v 2>&1 | head -30
```

Beklenen: `ImportError: cannot import name 'check_blacklist' from 'auth'` veya `AssertionError` — `iat` alanı yok.

- [ ] **Step 3: `auth.py`'i güncelle**

`verify_token_tier` return satırını değiştir:

```python
# ÖNCE (satır 58):
        return {"sub": sub, "tier": payload.get("tier", "stajyer")}

# SONRA:
        return {
            "sub": sub,
            "tier": payload.get("tier", "stajyer"),
            "iat": payload.get("iat", 0),
        }
```

`verify_token_tier`'dan hemen sonra `check_blacklist` fonksiyonu ekle:

```python
async def check_blacklist(username: str, iat: int, redis) -> None:
    """Token iat değeri revoke zamanından önceyse 401 fırlatır. Redis hatası → fail open."""
    try:
        revoke_time = await redis.get(f"bl:user:{username}")
        if revoke_time and iat < float(revoke_time):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Oturum sonlandırıldı. Lütfen tekrar giriş yapın.",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except HTTPException:
        raise
    except Exception:
        logger.warning("Blacklist Redis erişim hatası — fail open: user=%s", username)
```

- [ ] **Step 4: Testlerin geçtiğini doğrula**

```bash
pytest tests/test_blacklist.py -v
```

Beklenen: 9/9 PASSED

- [ ] **Step 5: Commit**

```bash
git add auth.py tests/test_blacklist.py
git commit -m "feat(auth): verify_token_tier iat döner, check_blacklist helper eklendi"
```

---

### Task 2: `require_auth` ve `require_auth_info` blacklist entegrasyonu

**Files:**
- Modify: `auth.py`
- Modify: `tests/test_blacklist.py` (yeni testler ekle)

`require_auth` ve `require_auth_info` dependency'lerine `Request` inject ederek her authenticated request'te blacklist kontrolü yap.

- [ ] **Step 1: Testleri yaz**

`tests/test_blacklist.py` sonuna ekle:

```python
# ── require_auth blacklist entegrasyonu ───────────────────────────────────────

import asyncio
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from fastapi import FastAPI, Depends
from auth import require_auth, require_auth_info


def _make_app_with_auth():
    app = FastAPI()
    mock_redis = AsyncMock()

    @app.on_event("startup")
    async def startup():
        app.state.redis = mock_redis

    @app.get("/korunan")
    async def korunan(kullanici: str = Depends(require_auth)):
        return {"kullanici": kullanici}

    @app.get("/korunan-info")
    async def korunan_info(info: dict = Depends(require_auth_info)):
        return info

    return app, mock_redis


def test_require_auth_blacklist_aktif_401():
    """require_auth blacklist kaydı varsa 401 dönmeli."""
    app, mock_redis = _make_app_with_auth()
    token = create_token("ali", "stajyer")
    mock_redis.get = AsyncMock(return_value="9999999999.0")  # gelecekte bir revoke zamanı

    with TestClient(app) as client:
        r = client.get("/korunan", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401
    assert "Oturum sonlandırıldı" in r.json()["detail"]


def test_require_auth_blacklist_yok_200():
    """require_auth blacklist kaydı yoksa 200 dönmeli."""
    app, mock_redis = _make_app_with_auth()
    token = create_token("ali", "stajyer")
    mock_redis.get = AsyncMock(return_value=None)

    with TestClient(app) as client:
        r = client.get("/korunan", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["kullanici"] == "ali"


def test_require_auth_info_blacklist_aktif_401():
    """require_auth_info blacklist kaydı varsa 401 dönmeli."""
    app, mock_redis = _make_app_with_auth()
    token = create_token("ali", "stajyer")
    mock_redis.get = AsyncMock(return_value="9999999999.0")

    with TestClient(app) as client:
        r = client.get("/korunan-info", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_require_auth_redis_yok_200():
    """Redis erişilemezse (state yok) istek geçmeli."""
    app = FastAPI()

    @app.get("/korunan")
    async def korunan(kullanici: str = Depends(require_auth)):
        return {"kullanici": kullanici}

    token = create_token("ali", "stajyer")
    with TestClient(app) as client:
        r = client.get("/korunan", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
```

- [ ] **Step 2: Testlerin başarısız olduğunu doğrula**

```bash
pytest tests/test_blacklist.py::test_require_auth_blacklist_aktif_401 -v
```

Beklenen: FAILED — `require_auth` henüz blacklist kontrolü yapmıyor.

- [ ] **Step 3: `auth.py`'de `require_auth` ve `require_auth_info`'yu güncelle**

`from fastapi import Depends, HTTPException, Query, status` satırındaki importa `Request` ekle:

```python
from fastapi import Depends, HTTPException, Query, Request, status
```

`require_auth` fonksiyonunu güncelle:

```python
async def require_auth(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    request: Request = None,
) -> str:
    """FastAPI dependency — str (username) döner. Mevcut endpoint'lerle uyumlu."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yetkilendirme gerekli.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    info = verify_token_tier(credentials.credentials)
    redis = getattr(getattr(getattr(request, "app", None), "state", None), "redis", None)
    if redis:
        await check_blacklist(info["sub"], info["iat"], redis)
    return info["sub"]
```

`require_auth_info` fonksiyonunu güncelle:

```python
async def require_auth_info(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    request: Request = None,
) -> dict:
    """FastAPI dependency — {'sub': username, 'tier': tier} döner."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yetkilendirme gerekli.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    info = verify_token_tier(credentials.credentials)
    redis = getattr(getattr(getattr(request, "app", None), "state", None), "redis", None)
    if redis:
        await check_blacklist(info["sub"], info["iat"], redis)
    return info
```

- [ ] **Step 4: Testlerin geçtiğini doğrula**

```bash
pytest tests/test_blacklist.py -v
```

Beklenen: 13/13 PASSED (9 + 4 yeni)

- [ ] **Step 5: Mevcut testlerin bozulmadığını doğrula**

```bash
pytest tests/test_app.py tests/test_rate_limit.py -v 2>&1 | tail -5
```

Beklenen: tüm mevcut testler hâlâ geçiyor.

- [ ] **Step 6: Commit**

```bash
git add auth.py tests/test_blacklist.py
git commit -m "feat(auth): require_auth/require_auth_info blacklist kontrolü eklendi"
```

---

### Task 3: Logout + admin revoke endpoint'leri ve `cikisYap()` JS

**Files:**
- Modify: `app.py`
- Modify: `tests/test_blacklist.py` (yeni testler ekle)

`POST /api/auth/logout`, `POST /api/admin/kullanici/{username}/revoke`, ve web UI `cikisYap()` JS fonksiyonu.

- [ ] **Step 1: Testleri yaz**

`tests/test_blacklist.py` sonuna ekle:

```python
# ── logout + revoke endpoint testleri ────────────────────────────────────────

from fastapi.testclient import TestClient


def _get_app():
    """app modülünü import et."""
    import app as _app_module
    return _app_module.app


def test_logout_redis_yazar():
    """POST /api/auth/logout blacklist kaydı yazmalı."""
    from unittest.mock import patch, AsyncMock as AM
    mock_redis = MagicMock()
    mock_redis.get = AM(return_value=None)
    mock_redis.set = AM(return_value=True)

    token = create_token("ali", "stajyer")
    app = _get_app()

    with patch.object(app.state, "redis", mock_redis, create=True):
        with TestClient(app, raise_server_exceptions=False) as client:
            r = client.post(
                "/api/auth/logout",
                headers={"Authorization": f"Bearer {token}"},
            )

    assert r.status_code == 200
    assert r.json() == {"mesaj": "Çıkış yapıldı."}
    mock_redis.set.assert_called_once()
    call_args = mock_redis.set.call_args
    assert call_args[0][0] == "bl:user:ali"
    assert call_args[1]["ex"] == 7 * 86400


def test_logout_yetkisiz_401():
    """POST /api/auth/logout token olmadan 401 dönmeli."""
    app = _get_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        r = client.post("/api/auth/logout")
    assert r.status_code == 401


def test_admin_revoke_hedef_kullanici():
    """POST /api/admin/kullanici/{username}/revoke hedef username için blacklist yazmalı."""
    from unittest.mock import patch, AsyncMock as AM
    mock_redis = MagicMock()
    mock_redis.get = AM(return_value=None)
    mock_redis.set = AM(return_value=True)

    admin_token = create_token("admin", "stajyer")

    import db as _db
    app = _get_app()

    with patch.object(_db, "get_user", return_value={"username": "admin", "is_admin": True}):
        with patch.object(app.state, "redis", mock_redis, create=True):
            with TestClient(app, raise_server_exceptions=False) as client:
                r = client.post(
                    "/api/admin/kullanici/hedef_user/revoke",
                    headers={"Authorization": f"Bearer {admin_token}"},
                )

    assert r.status_code == 200
    assert "hedef_user" in r.json()["mesaj"]
    call_args = mock_redis.set.call_args
    assert call_args[0][0] == "bl:user:hedef_user"


def test_admin_revoke_yetkisiz_403():
    """POST /api/admin/kullanici/{username}/revoke admin olmayan kullanıcı 403 dönmeli."""
    from unittest.mock import patch, AsyncMock as AM
    mock_redis = MagicMock()
    mock_redis.get = AM(return_value=None)

    token = create_token("normal_user", "stajyer")

    import db as _db
    app = _get_app()

    with patch.object(_db, "get_user", return_value={"username": "normal_user", "is_admin": False}):
        with patch.object(app.state, "redis", mock_redis, create=True):
            with TestClient(app, raise_server_exceptions=False) as client:
                r = client.post(
                    "/api/admin/kullanici/hedef/revoke",
                    headers={"Authorization": f"Bearer {token}"},
                )

    assert r.status_code == 403
```

- [ ] **Step 2: Testlerin başarısız olduğunu doğrula**

```bash
pytest tests/test_blacklist.py::test_logout_redis_yazar -v
```

Beklenen: FAILED — endpoint yok.

- [ ] **Step 3: `app.py`'e logout endpoint ekle**

Mevcut admin endpoint'lerinden hemen önce (satır 695 civarında, `@app.post("/api/admin/kullanici")` öncesinde) ekle:

```python
@app.post("/api/auth/logout")
async def logout(request: Request, kullanici: str = Depends(require_auth)):
    """Kullanıcının aktif token'ını blacklist'e ekler."""
    r = request.app.state.redis
    now = datetime.now(timezone.utc).timestamp()
    await r.set(f"bl:user:{kullanici}", str(now), ex=TOKEN_EXPIRE_DAYS * 86400)
    return {"mesaj": "Çıkış yapıldı."}
```

`app.py` başındaki importlara `TOKEN_EXPIRE_DAYS` ekle (auth.py'den import ediyorsa):

```python
from auth import TOKEN_EXPIRE_DAYS, check_login, create_token, require_auth, require_auth_info, verify_token
```

Mevcut import satırını bul ve `TOKEN_EXPIRE_DAYS` ekle. Satır aşağı yukarı şöyle görünüyor:

```python
from auth import check_login, create_token, require_auth, require_auth_info, verify_token
```

- [ ] **Step 4: `app.py`'e admin revoke endpoint ekle**

`admin_tier_guncelle` endpoint'inden (`@app.patch("/api/admin/kullanici/{username}/tier")`) hemen sonra ekle:

```python
@app.post("/api/admin/kullanici/{username}/revoke")
async def admin_revoke_session(
    username: str,
    request: Request,
    mevcut: str = Depends(require_auth),
):
    """Hedef kullanıcının tüm oturumlarını sonlandırır. Yalnızca admin."""
    _admin_gerektir(mevcut)
    r = request.app.state.redis
    now = datetime.now(timezone.utc).timestamp()
    await r.set(f"bl:user:{username}", str(now), ex=TOKEN_EXPIRE_DAYS * 86400)
    return {"mesaj": f"{username} oturumları sonlandırıldı."}
```

- [ ] **Step 5: Web UI `cikisYap()` fonksiyonunu güncelle**

`app.py` satır ~4277'deki `cikisYap` fonksiyonunu bul:

```javascript
    function cikisYap() {
      localStorage.removeItem('jussi_token');
      localStorage.removeItem('jussi_user');
      gosterLoginForm();
    }
```

Şununla değiştir:

```javascript
    async function cikisYap() {
      const token = getToken();
      if (token) {
        await fetch('/api/auth/logout', {
          method: 'POST',
          headers: { 'Authorization': 'Bearer ' + token }
        }).catch(() => {});
      }
      localStorage.removeItem('jussi_token');
      localStorage.removeItem('jussi_user');
      gosterLoginForm();
    }
```

- [ ] **Step 6: Testlerin geçtiğini doğrula**

```bash
pytest tests/test_blacklist.py -v
```

Beklenen: 17/17 PASSED (13 + 4 yeni)

- [ ] **Step 7: Commit**

```bash
git add app.py tests/test_blacklist.py
git commit -m "feat(auth): logout + admin revoke endpoint'leri, cikisYap JS güncellendi"
```

---

### Task 4: SSE endpoint'lerinde blacklist kontrolü

**Files:**
- Modify: `app.py` (3 SSE endpoint: satır ~613, ~807, ~1163)
- Modify: `tests/test_blacklist.py` (yeni testler ekle)

SSE endpoint'leri `Depends(require_auth)` kullanamaz (EventSource header kısıtı). Manuel token parse sonrası `check_blacklist` çağrılır.

- [ ] **Step 1: Testleri yaz**

`tests/test_blacklist.py` sonuna ekle:

```python
# ── SSE endpoint blacklist testleri ──────────────────────────────────────────

def test_dava_events_blacklisted_401():
    """/api/dava/{job_id}/events blacklist'teki kullanıcıya 401 dönmeli."""
    from unittest.mock import patch, AsyncMock as AM
    mock_redis = MagicMock()
    # get çağrısı: ilk çağrı blacklist kontrolü için (yüksek revoke_time), sonrakiler job için
    mock_redis.get = AM(side_effect=["9999999999.0", None])
    mock_redis.hget = AM(return_value="ali")

    token = create_token("ali", "stajyer")
    app = _get_app()

    with patch.object(app.state, "redis", mock_redis, create=True):
        with TestClient(app, raise_server_exceptions=False) as client:
            r = client.get(
                "/api/dava/test-job-id/events",
                headers={"Authorization": f"Bearer {token}"},
            )

    assert r.status_code == 401


def test_ictihat_toplu_events_blacklisted_401():
    """/api/ictihat/toplu/{job_id}/events blacklist'teki kullanıcıya 401 dönmeli."""
    from unittest.mock import patch, AsyncMock as AM
    mock_redis = MagicMock()
    mock_redis.get = AM(return_value="9999999999.0")
    mock_redis.hget = AM(return_value="ali")

    token = create_token("ali", "stajyer")
    app = _get_app()

    with patch.object(app.state, "redis", mock_redis, create=True):
        with TestClient(app, raise_server_exceptions=False) as client:
            r = client.get(
                "/api/ictihat/toplu/test-job-id/events",
                headers={"Authorization": f"Bearer {token}"},
            )

    assert r.status_code == 401


def test_pipeline_events_blacklisted_401():
    """/api/pipeline/{job_id}/events blacklist'teki kullanıcıya 401 dönmeli."""
    from unittest.mock import patch, AsyncMock as AM
    mock_redis = MagicMock()
    mock_redis.get = AM(return_value="9999999999.0")

    token = create_token("ali", "stajyer")
    app = _get_app()

    with patch.object(app.state, "redis", mock_redis, create=True):
        with TestClient(app, raise_server_exceptions=False) as client:
            r = client.get(
                "/api/pipeline/test-job-id/events",
                headers={"Authorization": f"Bearer {token}"},
            )

    assert r.status_code == 401
```

- [ ] **Step 2: Testlerin başarısız olduğunu doğrula**

```bash
pytest tests/test_blacklist.py::test_dava_events_blacklisted_401 -v
```

Beklenen: FAILED — SSE endpoint blacklist kontrolü yapmıyor.

- [ ] **Step 3: `/api/dava/{job_id}/events` güncelle (satır ~613)**

`mevcut_kullanici = verify_token(raw_token)` satırından sonra ekle:

```python
    mevcut_kullanici = verify_token(raw_token)
    # Blacklist kontrolü — verify_token sadece sub döner, iat için yeniden decode
    _raw_payload = jwt.decode(raw_token, JWT_SECRET, algorithms=[ALGORITHM])
    await check_blacklist(mevcut_kullanici, _raw_payload.get("iat", 0), r)
```

`app.py`'nin import bölümünde `check_blacklist`, `JWT_SECRET`, `ALGORITHM` ve `jwt` importlarının var olduğunu doğrula. `check_blacklist` auth.py'den import edilmeli:

```python
from auth import TOKEN_EXPIRE_DAYS, check_blacklist, check_login, create_token, require_auth, require_auth_info, verify_token
```

`JWT_SECRET` ve `ALGORITHM` için — `app.py`'de `jwt.decode` çağrısı halihazırda var mı kontrol et. Eğer yoksa:

```python
import jwt
from auth import ALGORITHM, JWT_SECRET, TOKEN_EXPIRE_DAYS, check_blacklist, check_login, create_token, require_auth, require_auth_info, verify_token
```

- [ ] **Step 4: `/api/pipeline/{job_id}/events` güncelle (satır ~807)**

`verify_token(raw_token)` satırından sonra ekle:

```python
    verify_token(raw_token)
    # Blacklist kontrolü
    _pipe_user = verify_token(raw_token)  # sub'ı al
    _raw_payload = jwt.decode(raw_token, JWT_SECRET, algorithms=[ALGORITHM])
    await check_blacklist(_pipe_user, _raw_payload.get("iat", 0), request.app.state.redis)
```

**Not:** Bu endpoint `verify_token(raw_token)` çağırıyor ama sonucu bir değişkene atmıyor. `_pipe_user` değişkenine ata ve blacklist kontrolü ekle. Mevcut satır:

```python
    verify_token(raw_token)
```

Şununla değiştir:

```python
    _pipe_user = verify_token(raw_token)
    _raw_payload = jwt.decode(raw_token, JWT_SECRET, algorithms=[ALGORITHM])
    r = request.app.state.redis
    await check_blacklist(_pipe_user, _raw_payload.get("iat", 0), r)
```

`r = request.app.state.redis` satırı bu endpoint'te zaten varsa tekrar ekleme — mevcut satırı kontrol et.

- [ ] **Step 5: `/api/ictihat/toplu/{job_id}/events` güncelle (satır ~1163)**

`mevcut_kullanici = verify_token(raw_token)` satırından sonra ekle:

```python
    mevcut_kullanici = verify_token(raw_token)
    # Blacklist kontrolü
    _raw_payload = jwt.decode(raw_token, JWT_SECRET, algorithms=[ALGORITHM])
    await check_blacklist(mevcut_kullanici, _raw_payload.get("iat", 0), r)
```

Bu endpoint'te `r = request.app.state.redis` satırı blacklist kontrolünden sonra geliyorsa önce taşı:

```python
    mevcut_kullanici = verify_token(raw_token)
    r = request.app.state.redis
    _raw_payload = jwt.decode(raw_token, JWT_SECRET, algorithms=[ALGORITHM])
    await check_blacklist(mevcut_kullanici, _raw_payload.get("iat", 0), r)
```

- [ ] **Step 6: Tüm testlerin geçtiğini doğrula**

```bash
pytest tests/test_blacklist.py -v
```

Beklenen: 20/20 PASSED

- [ ] **Step 7: Tam test suite çalıştır**

```bash
pytest tests/ -v 2>&1 | tail -10
```

Beklenen: mevcut testlerin hepsi geçiyor (161+ PASSED).

- [ ] **Step 8: Commit**

```bash
git add app.py tests/test_blacklist.py
git commit -m "feat(auth): SSE endpoint'lerinde JWT blacklist kontrolü eklendi"
```

---

## Self-Review

**Spec coverage:**
- ✅ `verify_token_tier` `iat` döner — Task 1
- ✅ `check_blacklist` helper, fail-open, timestamp karşılaştırması — Task 1
- ✅ `require_auth` + `require_auth_info` Request inject + blacklist kontrolü — Task 2
- ✅ `POST /api/auth/logout` endpoint — Task 3
- ✅ `POST /api/admin/kullanici/{username}/revoke` endpoint — Task 3
- ✅ `cikisYap()` JS güncellendi — Task 3
- ✅ SSE endpoint'leri (/api/dava, /api/pipeline, /api/ictihat/toplu) — Task 4
- ✅ Redis key `bl:user:{username}`, TTL 7 gün — Task 3
- ✅ `iat=0` → revoke_time varsa 401 — Task 1 test
- ✅ Yeni login (iat > revoke_time) geçerli — Task 1 test
- ✅ Blacklist kaydı yok → geçerli — Task 1 test

**Test planı coverage (spec'ten):**
- ✅ Logout → sonraki istek 401 — Task 3 test (logout_redis_yazar) + Task 2 entegrasyon
- ✅ Admin revoke → hedef kullanıcı 401 — Task 3 test
- ✅ Revoke sonrası yeni login tokeni 200 — Task 1 test (iat_sonrasi_gecerli)
- ✅ Blacklist kaydı yok 200 — Task 1 test
- ✅ Redis down → fail open 200 — Task 1 test
- ✅ `iat=0` + revoke_time var 401 — Task 1 test
- ✅ `check_blacklist` direkt unit test — Task 1

**Muaf endpoint'ler:** `/api/auth/logout` `require_auth` çağırıyor ama token henüz blacklist'te yok (logout çağrısı blacklist'e yazar) — çift logout zararsız. Rate limiting ile aynı muafiyetler `rate_limit.py`'de `_MUAF_PREFIXLER = ("/api/auth/", ...)` ile halihazırda var.
