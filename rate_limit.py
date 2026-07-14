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
    "deneme":        {"llm": 5,  "genel": 30},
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


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        if _muaf_mi(path):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            # Anonim istek: IP bazlı, stajyer tier limitleriyle sınırla
            client_ip = (request.client.host if request.client else "unknown")
            username = f"_anon_{client_ip}"
            tier = "stajyer"
        else:
            token = auth_header[7:]
            try:
                info = verify_token_tier(token)
                username = info["sub"]
                tier = info["tier"]
            except Exception:
                client_ip = (request.client.host if request.client else "unknown")
                username = f"_anon_{client_ip}"
                tier = "stajyer"

        kategori = _kategori_belirle(request.method, path)
        limit = _limit_al(tier, kategori)
        key = _redis_key(username, kategori)

        r = getattr(getattr(request.app, "state", None), "redis", None)
        if r is None:
            return await call_next(request)

        try:
            count = int(await r.incr(key))
            if count == 1:
                await r.expire(key, 60)
            if count > limit:
                now = datetime.now(timezone.utc)
                kalan = 60 - now.second
                body: dict = {
                    "hata": f"Çok fazla istek. {kalan} saniye sonra tekrar deneyin."
                }
                if tier in ("stajyer", "solo_pro"):
                    body["upgrade_notu"] = (
                        "Solo Pro planına geçerek limitinizi artırabilirsiniz."
                        if tier == "stajyer"
                        else "Büro Standard planına geçerek limitinizi artırabilirsiniz."
                    )
                return JSONResponse(
                    status_code=429,
                    content=body,
                    headers={"Retry-After": str(kalan)},
                )
        except Exception:
            logger.warning("Rate limit Redis erişim hatası — fail open: key=%s", key)

        return await call_next(request)
