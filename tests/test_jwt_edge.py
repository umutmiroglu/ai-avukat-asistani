"""
tests/test_jwt_edge.py — JWT kimlik doğrulama edge case testleri

Gruplar:
  TestVerifyTokenTier      — 6 test: süresi dolmuş, bozuk imza, geçersiz format,
                              sub eksik, geçerli token
  TestRequireAuth          — 5 test: Bearer olmadan, boş header, blacklist devreye girince,
                              Redis hatası → fail open, geçerli token geçer
  TestCheckBlacklist       — 3 test: iat revoke zamanından önce → 401,
                              iat revoke zamanından sonra → geçer,
                              Redis hatası → fail open

Toplam: 14 test
"""

import asyncio
import sys
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest

sys.path.insert(0, ".")


# ---------------------------------------------------------------------------
# Yardımcı
# ---------------------------------------------------------------------------

_JWT_SECRET = "test-secret-key"
_ALGORITHM = "HS256"


def _token_uret(sub="testuser", tier="solo_pro", expire_delta_days=7, extra=None):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "tier": tier,
        "iat": int(now.timestamp()),
        "exp": now + timedelta(days=expire_delta_days),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, _JWT_SECRET, algorithm=_ALGORITHM)


def _suresi_dolmus_token():
    """1 saniye önce expire etmiş token."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "expireduser",
        "tier": "stajyer",
        "iat": int((now - timedelta(days=8)).timestamp()),
        "exp": now - timedelta(seconds=1),
    }
    return jwt.encode(payload, _JWT_SECRET, algorithm=_ALGORITHM)


# ===========================================================================
# TestVerifyTokenTier — düşük seviye token doğrulama
# ===========================================================================

class TestVerifyTokenTier:
    """auth.verify_token_tier() edge case'leri."""

    def test_suresi_dolmus_token_401(self):
        """Süresi dolmuş token → 401, 'Token süresi dolmuş.' mesajı."""
        from fastapi import HTTPException
        with patch("auth.JWT_SECRET", _JWT_SECRET):
            from auth import verify_token_tier
            token = _suresi_dolmus_token()
            with pytest.raises(HTTPException) as exc:
                verify_token_tier(token)
        assert exc.value.status_code == 401
        assert "süresi dolmuş" in exc.value.detail.lower()

    def test_bozuk_imza_401(self):
        """Farklı secret ile imzalanmış token → 401, 'Geçersiz token.' mesajı."""
        from fastapi import HTTPException
        with patch("auth.JWT_SECRET", _JWT_SECRET):
            from auth import verify_token_tier
            token = jwt.encode(
                {"sub": "hacker", "tier": "buro_pro", "iat": 0, "exp": 9999999999},
                "yanlis-secret",
                algorithm=_ALGORITHM,
            )
            with pytest.raises(HTTPException) as exc:
                verify_token_tier(token)
        assert exc.value.status_code == 401
        assert "geçersiz" in exc.value.detail.lower()

    def test_tamamen_bozuk_token_401(self):
        """Rastgele string token → 401."""
        from fastapi import HTTPException
        with patch("auth.JWT_SECRET", _JWT_SECRET):
            from auth import verify_token_tier
            with pytest.raises(HTTPException) as exc:
                verify_token_tier("bu.gecersiz.bir.token")
        assert exc.value.status_code == 401

    def test_sub_eksik_401(self):
        """Payload'da sub alanı yoksa → 401."""
        from fastapi import HTTPException
        with patch("auth.JWT_SECRET", _JWT_SECRET):
            from auth import verify_token_tier
            token = jwt.encode(
                {"tier": "stajyer", "iat": 0, "exp": 9999999999},
                _JWT_SECRET,
                algorithm=_ALGORITHM,
            )
            with pytest.raises(HTTPException) as exc:
                verify_token_tier(token)
        assert exc.value.status_code == 401

    def test_gecerli_token_sub_ve_tier_doner(self):
        """Geçerli token → {'sub': ..., 'tier': ..., 'iat': ...} döner."""
        with patch("auth.JWT_SECRET", _JWT_SECRET):
            from auth import verify_token_tier
            token = _token_uret(sub="avukat1", tier="buro_pro")
            result = verify_token_tier(token)
        assert result["sub"] == "avukat1"
        assert result["tier"] == "buro_pro"
        assert "iat" in result

    def test_varsayilan_tier_stajyer(self):
        """Payload'da tier yoksa varsayılan 'stajyer' döner."""
        with patch("auth.JWT_SECRET", _JWT_SECRET):
            from auth import verify_token_tier
            token = jwt.encode(
                {"sub": "noTierUser", "iat": 0, "exp": 9999999999},
                _JWT_SECRET,
                algorithm=_ALGORITHM,
            )
            result = verify_token_tier(token)
        assert result["tier"] == "stajyer"


# ===========================================================================
# TestRequireAuth — FastAPI dependency katmanı
# ===========================================================================

class TestRequireAuth:
    """require_auth() Depends davranışları."""

    def test_bearer_olmadan_401(self):
        """Authorization header hiç yoksa → 401 'Yetkilendirme gerekli.'"""
        from fastapi import HTTPException
        from auth import require_auth

        req = MagicMock()
        req.app.state.redis = None

        async def _run():
            return await require_auth(request=req, credentials=None)

        with pytest.raises(HTTPException) as exc:
            asyncio.run(_run())
        assert exc.value.status_code == 401

    def test_gecerli_bearer_kullanici_adi_doner(self):
        """Geçerli Bearer token → kullanıcı adı string döner."""
        from auth import require_auth
        from fastapi.security import HTTPAuthorizationCredentials

        token = _token_uret(sub="av_testi")
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        req = MagicMock()
        req.app.state.redis = None

        with patch("auth.JWT_SECRET", _JWT_SECRET):
            result = asyncio.run(
                require_auth(request=req, credentials=creds)
            )
        assert result == "av_testi"

    def test_suresi_dolmus_bearer_401(self):
        """Süresi dolmuş Bearer token → 401."""
        from fastapi import HTTPException
        from fastapi.security import HTTPAuthorizationCredentials
        from auth import require_auth

        token = _suresi_dolmus_token()
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        req = MagicMock()
        req.app.state.redis = None

        with patch("auth.JWT_SECRET", _JWT_SECRET):
            with pytest.raises(HTTPException) as exc:
                asyncio.run(
                    require_auth(request=req, credentials=creds)
                )
        assert exc.value.status_code == 401

    def test_blacklist_redis_hatasi_fail_open(self):
        """Redis erişilemez olsa bile auth başarılı geçer (fail open)."""
        from auth import require_auth
        from fastapi.security import HTTPAuthorizationCredentials

        token = _token_uret(sub="av_failopen")
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(side_effect=ConnectionError("Redis çöktü"))

        req = MagicMock()
        req.app.state.redis = mock_redis

        with patch("auth.JWT_SECRET", _JWT_SECRET):
            result = asyncio.run(
                require_auth(request=req, credentials=creds)
            )
        assert result == "av_failopen"

    def test_blacklist_devredeyken_401(self):
        """Token iat değeri revoke zamanından önce ise → 401."""
        from fastapi import HTTPException
        from fastapi.security import HTTPAuthorizationCredentials
        from auth import require_auth

        # İat değerini geçmiş, revoke_time = şimdiki zaman (iat < revoke → reddedilir)
        iat_gecmis = int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp())
        now_ts = str(datetime.now(timezone.utc).timestamp())
        token = jwt.encode(
            {"sub": "revoked_user", "tier": "stajyer", "iat": iat_gecmis, "exp": 9999999999},
            _JWT_SECRET,
            algorithm=_ALGORITHM,
        )
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=now_ts)

        req = MagicMock()
        req.app.state.redis = mock_redis

        with patch("auth.JWT_SECRET", _JWT_SECRET):
            with pytest.raises(HTTPException) as exc:
                asyncio.run(
                    require_auth(request=req, credentials=creds)
                )
        assert exc.value.status_code == 401


# ===========================================================================
# TestCheckBlacklist — blacklist mekanizması
# ===========================================================================

class TestCheckBlacklist:
    """check_blacklist() doğrudan testleri."""

    def test_iat_revoke_oncesi_401(self):
        """Token iat < revoke_time → 401 fırlatır."""
        from fastapi import HTTPException
        from auth import check_blacklist

        revoke_time = datetime.now(timezone.utc).timestamp()
        iat_eski = int(revoke_time) - 3600  # 1 saat önce

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=str(revoke_time))

        with pytest.raises(HTTPException) as exc:
            asyncio.run(
                check_blacklist("testuser", iat_eski, mock_redis)
            )
        assert exc.value.status_code == 401

    def test_iat_revoke_sonrasi_gecerse(self):
        """Token iat > revoke_time → exception fırlatmaz (geçer)."""
        from auth import check_blacklist

        eski_revoke = (datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()
        iat_yeni = int(datetime.now(timezone.utc).timestamp())  # revoke'dan sonra

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=str(eski_revoke))

        # Exception fırlatmamalı
        asyncio.run(
            check_blacklist("testuser", iat_yeni, mock_redis)
        )

    def test_redis_hatasi_fail_open(self):
        """Redis erişim hatası → exception fırlatmaz (fail open)."""
        from auth import check_blacklist

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(side_effect=Exception("Redis timeout"))

        # Exception fırlatmamalı
        asyncio.run(
            check_blacklist("testuser", 1000, mock_redis)
        )
