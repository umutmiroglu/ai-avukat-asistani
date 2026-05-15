"""
auth.py — Minimal JWT kimlik doğrulama.

Test credentials (Aşama 4'te PostgreSQL kullanıcı DB'sine taşınır).

Ortam değişkenleri:
  JWT_SECRET     — token imzalama anahtarı (üretimde güçlü bir değer kullanın)
  TEST_PASSWORD  — test kullanıcısının şifresi (varsayılan: jussi2026)
"""
import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

JWT_SECRET = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
ALGORITHM = "HS256"
TOKEN_EXPIRE_DAYS = 7

# Test credentials — Aşama 4'te DB'ye taşınır
_TEST_USERS = {
    "jussi": os.getenv("TEST_PASSWORD", "jussi2026"),
}

_bearer = HTTPBearer(auto_error=False)


class LoginGirdi(BaseModel):
    username: str
    password: str


def create_token(username: str) -> str:
    """JWT access token üretir."""
    payload = {
        "sub": username,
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


async def require_auth(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> str:
    """FastAPI dependency — Authorization: Bearer <token> zorunlu kılar."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yetkilendirme gerekli.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_token(credentials.credentials)


def check_login(username: str, password: str) -> bool:
    """Test credentials kontrolü — Aşama 4'te DB sorgusuyla değiştirilir."""
    return _TEST_USERS.get(username) == password
