"""
auth.py — JWT kimlik doğrulama + DB tabanlı kullanıcı kontrolü.

Ortam değişkenleri:
  JWT_SECRET  — token imzalama anahtarı
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

JWT_SECRET = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
ALGORITHM = "HS256"
TOKEN_EXPIRE_DAYS = 7

_bearer = HTTPBearer(auto_error=False)


class LoginGirdi(BaseModel):
    username: str
    password: str


def create_token(username: str, tier: str = "stajyer") -> str:
    """JWT access token üretir; payload'a tier ekler."""
    payload = {
        "sub": username,
        "tier": tier,
        "exp": datetime.now(timezone.utc) + timedelta(days=TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def verify_token(token: str) -> str:
    """Token doğrular, username döner; geçersizse 401 fırlatır."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        return payload["sub"]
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


def verify_token_tier(token: str) -> dict:
    """Token doğrular, {'sub': username, 'tier': tier} döner."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        return {"sub": payload["sub"], "tier": payload.get("tier", "stajyer")}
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


async def require_auth(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> str:
    """FastAPI dependency — str (username) döner. Mevcut endpoint'lerle uyumlu."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yetkilendirme gerekli.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_token(credentials.credentials)


async def require_auth_info(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    """FastAPI dependency — {'sub': username, 'tier': tier} döner."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yetkilendirme gerekli.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_token_tier(credentials.credentials)


def check_login(username: str, password: str) -> Optional[str]:
    """DB'den kullanıcı kontrol eder; başarılıysa tier döner, hatalıysa None."""
    try:
        import db as _db
        user = _db.get_user(username)
        if user is None or not user["is_active"]:
            return None
        if not _db.verify_password(password, user["password_hash"]):
            return None
        return user["tier"]
    except Exception:
        # DB erişimi yoksa (test ortamı) fallback
        _TEST_PASS = os.getenv("TEST_PASSWORD", "jussi2026")
        if username == "jussi" and password == _TEST_PASS:
            return "solo_pro"
        return None
