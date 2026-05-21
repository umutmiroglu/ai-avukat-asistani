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
        expected_key = mock_redis.incr.call_args[0][0]
        mock_redis.expire.assert_called_once_with(expected_key, 60)

    def test_expire_sonraki_isteklerde_cagirilmaz(self):
        """count>1 → expire çağrılmamalı."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=2)
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        client.post("/api/dava", headers={"Authorization": _make_token("stajyer")})
        mock_redis.expire.assert_not_called()

    def test_genel_kategori_limit_429(self):
        """GET endpoint genel kategorisinde limit aşımı → 429."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=11)  # stajyer genel limit = 10
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.get("/api/koleksiyonlar", headers={"Authorization": _make_token("stajyer")})
        assert r.status_code == 429

    def test_buro_standard_upgrade_notu_yok(self):
        """buro_standard 429 → upgrade_notu olmamalı."""
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=11)  # buro_standard LLM limit = 10
        mock_redis.expire = AsyncMock()
        app = _make_app(mock_redis)
        client = TestClient(app)
        r = client.post("/api/dava", headers={"Authorization": _make_token("buro_standard")})
        assert r.status_code == 429
        assert "upgrade_notu" not in r.json()
