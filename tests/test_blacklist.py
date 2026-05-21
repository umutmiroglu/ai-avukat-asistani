"""JWT blacklist — birim testleri."""
import pytest
from unittest.mock import AsyncMock
from fastapi import HTTPException

from auth import check_blacklist, verify_token_tier, create_token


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
    raw = _jwt.encode({"sub": "ali", "tier": "stajyer"}, secret, algorithm="HS256")
    info = verify_token_tier(raw)
    assert info["iat"] == 0


@pytest.mark.anyio
async def test_check_blacklist_kayit_yok_gecerli():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    await check_blacklist("ali", 1000, redis)  # must not raise


@pytest.mark.anyio
async def test_check_blacklist_iat_oncesi_401():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="2000.0")
    with pytest.raises(HTTPException) as exc_info:
        await check_blacklist("ali", 1000, redis)
    assert exc_info.value.status_code == 401
    assert "Oturum sonlandırıldı" in exc_info.value.detail


@pytest.mark.anyio
async def test_check_blacklist_iat_sonrasi_gecerli():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="1000.0")
    await check_blacklist("ali", 2000, redis)  # must not raise


@pytest.mark.anyio
async def test_check_blacklist_iat_esit_gecerli():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="1000.0")
    await check_blacklist("ali", 1000, redis)  # must not raise


@pytest.mark.anyio
async def test_check_blacklist_iat_sifir_revoke_var_401():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="500.0")
    with pytest.raises(HTTPException) as exc_info:
        await check_blacklist("ali", 0, redis)
    assert exc_info.value.status_code == 401


@pytest.mark.anyio
async def test_check_blacklist_redis_hata_fail_open():
    redis = AsyncMock()
    redis.get = AsyncMock(side_effect=Exception("Redis bağlantı hatası"))
    await check_blacklist("ali", 1000, redis)  # must not raise


@pytest.mark.anyio
async def test_check_blacklist_dogru_key():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    await check_blacklist("emre", 1000, redis)
    redis.get.assert_called_once_with("bl:user:emre")


# ── require_auth blacklist entegrasyonu ───────────────────────────────────────

from unittest.mock import MagicMock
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
    mock_redis.get = AsyncMock(return_value="9999999999.0")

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
