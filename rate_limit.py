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
    dk = now.strftime("%Y-%m-%dT%H:%M")
    return f"rl:{username}:{kategori}:{dk}"
