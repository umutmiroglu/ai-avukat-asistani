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
