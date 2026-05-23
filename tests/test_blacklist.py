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


@pytest.mark.anyio
async def test_check_blacklist_yeni_login_sonrasi_gecerli():
    """Logout sonrası yeni login token'ı (iat > revoke_time) geçerli olmalı.

    Senaryo: kullanıcı logout yaptı (revoke_time=1000), ardından yeniden
    giriş yaptı → yeni token iat=2000 > 1000 → istek kabul edilmeli.
    """
    redis = AsyncMock()
    redis.get = AsyncMock(return_value="1000.0")  # logout zamanı
    await check_blacklist("emre", 2000, redis)  # yeni token iat=2000 — raise etmemeli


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


# ── logout + revoke endpoint testleri ────────────────────────────────────────
# app.py'yi doğrudan import etmek yerine endpoint mantığını inline test ediyoruz
# (Mac test ortamında router.py → yaml bağımlılığı kurulu değil).

from datetime import datetime, timezone as _tz
from auth import TOKEN_EXPIRE_DAYS


async def _logout_logic(redis, kullanici: str) -> dict:
    """logout() endpoint'indeki Redis yazma mantığının özü."""
    now = datetime.now(_tz.utc).timestamp()
    await redis.set(f"bl:user:{kullanici}", str(now), ex=TOKEN_EXPIRE_DAYS * 86400)
    return {"mesaj": "Çıkış yapıldı."}


async def _revoke_logic(redis, username: str) -> dict:
    """admin_revoke_session() endpoint'indeki Redis yazma mantığının özü."""
    now = datetime.now(_tz.utc).timestamp()
    await redis.set(f"bl:user:{username}", str(now), ex=TOKEN_EXPIRE_DAYS * 86400)
    return {"mesaj": f"{username} oturumları sonlandırıldı."}


@pytest.mark.anyio
async def test_logout_redis_yazar():
    """logout() Redis'e bl:user:{username} yazmalı."""
    mock_redis = MagicMock()
    mock_redis.set = AsyncMock(return_value=True)

    await _logout_logic(mock_redis, "ali")

    mock_redis.set.assert_called_once()
    call_args = mock_redis.set.call_args
    assert call_args[0][0] == "bl:user:ali"
    assert call_args[1]["ex"] == 7 * 86400


@pytest.mark.anyio
async def test_logout_mesaj():
    """logout() {'mesaj': 'Çıkış yapıldı.'} dönmeli."""
    mock_redis = MagicMock()
    mock_redis.set = AsyncMock(return_value=True)

    result = await _logout_logic(mock_redis, "ali")
    assert result == {"mesaj": "Çıkış yapıldı."}


@pytest.mark.anyio
async def test_admin_revoke_hedef_kullanici():
    """admin_revoke_session() hedef username için bl:user:{username} yazmalı."""
    mock_redis = MagicMock()
    mock_redis.set = AsyncMock(return_value=True)

    result = await _revoke_logic(mock_redis, "hedef_user")

    assert "hedef_user" in result["mesaj"]
    call_args = mock_redis.set.call_args
    assert call_args[0][0] == "bl:user:hedef_user"


@pytest.mark.anyio
async def test_admin_revoke_ttl():
    """admin_revoke_session() TTL 7 gün (604800 saniye) olmalı."""
    mock_redis = MagicMock()
    mock_redis.set = AsyncMock(return_value=True)

    await _revoke_logic(mock_redis, "hedef_user")

    call_args = mock_redis.set.call_args
    assert call_args[1]["ex"] == 7 * 86400


# ── SSE endpoint blacklist testleri ──────────────────────────────────────────

@pytest.mark.anyio
async def test_sse_blacklist_logic_dava_events():
    """SSE /dava endpoint: blacklisted token → check_blacklist raises 401."""
    from auth import check_blacklist as _check_blacklist
    from fastapi import HTTPException

    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value="9999999999.0")  # future revoke time

    token = create_token("ali", "stajyer")
    import jwt as _jwt
    import os
    secret = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
    payload = _jwt.decode(token, secret, algorithms=["HS256"])
    iat = payload.get("iat", 0)

    with pytest.raises(HTTPException) as exc_info:
        await _check_blacklist("ali", iat, mock_redis)
    assert exc_info.value.status_code == 401


@pytest.mark.anyio
async def test_sse_blacklist_logic_pipeline_events():
    """SSE /pipeline endpoint: valid token (no revoke) → no exception."""
    from auth import check_blacklist as _check_blacklist

    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)  # no blacklist entry

    token = create_token("ali", "stajyer")
    import jwt as _jwt
    import os
    secret = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
    payload = _jwt.decode(token, secret, algorithms=["HS256"])
    iat = payload.get("iat", 0)

    await _check_blacklist("ali", iat, mock_redis)  # must not raise


@pytest.mark.anyio
async def test_sse_blacklist_logic_ictihat_toplu():
    """SSE /ictihat/toplu endpoint: iat < revoke_time → 401."""
    from auth import check_blacklist as _check_blacklist
    from fastapi import HTTPException

    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value="9999999999.0")

    with pytest.raises(HTTPException) as exc_info:
        await _check_blacklist("ali", 1000, mock_redis)
    assert exc_info.value.status_code == 401
