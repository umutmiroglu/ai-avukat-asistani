"""
auth.py — JWT kimlik doğrulama + DB tabanlı kullanıcı kontrolü.

Ortam değişkenleri:
  JWT_SECRET  — token imzalama anahtarı
"""
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

logger = logging.getLogger(__name__)

_DEFAULT_SECRET = "degistir-bunu-production-da"
JWT_SECRET = os.getenv("JWT_SECRET", _DEFAULT_SECRET)
if JWT_SECRET == _DEFAULT_SECRET:
    logger.warning(
        "JWT_SECRET ortam değişkeni ayarlanmamış! "
        "Production'da güçlü bir secret kullanın: JWT_SECRET=<random-256-bit>"
    )
ALGORITHM = "HS256"
TOKEN_EXPIRE_DAYS = 7

_bearer = HTTPBearer(auto_error=False)


class LoginGirdi(BaseModel):
    username: str
    password: str


def create_token(username: str, tier: str = "stajyer",
                 deneme_bitis: Optional[str] = None) -> str:
    """JWT access token üretir; payload'a tier, iat ve (varsa) deneme_bitis ekler."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "tier": tier,
        "iat": int(now.timestamp()),
        "exp": now + timedelta(days=TOKEN_EXPIRE_DAYS),
    }
    if deneme_bitis:
        payload["deneme_bitis"] = deneme_bitis
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def verify_token_tier(token: str) -> dict:
    """Token doğrular, {'sub': username, 'tier': tier, 'deneme_bitis': ...} döner."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        if not sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Geçersiz token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        tier = payload.get("tier", "stajyer")
        deneme_bitis = payload.get("deneme_bitis")
        # Tembel düşürme: deneme süresi geçmişse istek stajyer olarak işlenir.
        # Kalıcı DB düşürmesi login sırasında yapılır (app.py).
        if tier == "deneme":
            if not deneme_bitis:
                # Bitiş tarihi taşımayan deneme token'ına güvenilmez
                tier = "stajyer"
            else:
                try:
                    if datetime.fromisoformat(deneme_bitis) < datetime.now(timezone.utc):
                        tier = "stajyer"
                except (ValueError, TypeError):
                    pass
        return {
            "sub": sub,
            "tier": tier,
            "iat": payload.get("iat", 0),
            "deneme_bitis": deneme_bitis,
        }
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token süresi dolmuş.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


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


def verify_token(token: str) -> str:
    """Token doğrular, username döner; geçersizse 401 fırlatır."""
    return verify_token_tier(token)["sub"]


async def require_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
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
    if redis is not None:
        await check_blacklist(info["sub"], info["iat"], redis)
    return info["sub"]


async def require_auth_info(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    """FastAPI dependency — {'sub', 'tier', 'iat', 'deneme_bitis'} dict'i döner."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yetkilendirme gerekli.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    info = verify_token_tier(credentials.credentials)
    redis = getattr(getattr(getattr(request, "app", None), "state", None), "redis", None)
    if redis is not None:
        await check_blacklist(info["sub"], info["iat"], redis)
    return info


def check_login(username: str, password: str) -> Optional[str]:
    """DB'den kullanıcı kontrol eder; başarılıysa tier döner, hatalıysa None."""
    try:
        import db as _db
    except ImportError:
        logger.error("DB modülü yüklenemedi — giriş reddedildi.")
        return None

    user = _db.get_user(username)
    if user is None or not user["is_active"]:
        return None
    if not _db.verify_password(password, user["password_hash"]):
        return None
    return user["tier"]
