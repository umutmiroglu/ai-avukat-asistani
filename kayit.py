"""
kayit.py — Self-servis kayıt + e-posta doğrulama + şifre sıfırlama.

Akış:
  POST /api/auth/kayit               → kod üret, Redis'e yaz, e-posta gönder
  POST /api/auth/dogrula             → kod doğruysa hesap aç (deneme, 14 gün) + JWT
  POST /api/auth/sifre-sifirla-istek → sıfırlama kodu e-postayla
  POST /api/auth/sifre-sifirla       → kod + yeni şifre

Redis anahtarları:
  kayit:{email}   hash {kod, sifre_hash, davet_kodu}   TTL 15 dk
  sifre:{email}   string kod               TTL 15 dk
  kayit_ip:{kova}:{ip}   sayaç             TTL 1 saat

Not: Bu yollar RateLimitMiddleware'den muaftır (/api/auth/ prefix'i);
kötüye kullanım koruması buradaki IP limitiyle sağlanır (login'deki desen).
"""
import logging
import re
import secrets

import bcrypt
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

import db as _db
from auth import create_token
from services import eposta as _eposta

logger = logging.getLogger(__name__)
router = APIRouter()

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
KOD_TTL = 900          # 15 dk
IP_SAAT_LIMIT = 5      # IP başına saatte deneme
DENEME_GUN = 14


class KayitGirdi(BaseModel):
    email: str
    sifre: str
    davet_kodu: str


class DogrulaGirdi(BaseModel):
    email: str
    kod: str


class SifirlaIstekGirdi(BaseModel):
    email: str


class SifirlaGirdi(BaseModel):
    email: str
    kod: str
    yeni_sifre: str


def _norm(email: str) -> str:
    return email.strip().lower()


def _kod_uret() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _s(v) -> str:
    """Redis dönüşü bytes olabilir — string'e normalize eder."""
    return v.decode() if isinstance(v, (bytes, bytearray)) else v


async def _ip_limiti(request: Request, kova: str = "kayit") -> None:
    """IP başına saatlik deneme sınırı (login'deki desenle; Redis yoksa fail open).

    kova: akış adı — her akış kendi sayacını taşır (kayit/dogrula/sifre/sifre-istek).
    """
    r = getattr(request.app.state, "redis", None)
    if r is None:
        return
    ip = request.client.host if request.client else "unknown"
    key = f"kayit_ip:{kova}:{ip}"
    try:
        n = int(await r.incr(key))
        if n == 1:
            await r.expire(key, 3600)
        if n > IP_SAAT_LIMIT:
            raise HTTPException(
                status_code=429,
                detail="Çok fazla deneme. Lütfen bir saat sonra tekrar deneyin.",
            )
    except HTTPException:
        raise
    except Exception:
        logger.warning("Kayıt IP limiti Redis hatası — fail open")


@router.post("/api/auth/kayit")
async def kayit(girdi: KayitGirdi, request: Request):
    """E-posta + şifre alır, doğrulama kodunu e-postayla gönderir."""
    await _ip_limiti(request)
    email = _norm(girdi.email)
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Geçerli bir e-posta adresi girin.")
    if len(girdi.sifre) < 8:
        raise HTTPException(status_code=400, detail="Şifre en az 8 karakter olmalı.")

    kod = girdi.davet_kodu.strip().upper()
    try:
        if not _db.davet_kodu_gecerli_mi(kod):
            raise HTTPException(status_code=400, detail="Geçersiz veya kullanılmış davet kodu.")
    except HTTPException:
        raise
    except Exception:
        logger.exception("Davet kodu kontrolü başarısız")
        raise HTTPException(status_code=503, detail="Kayıt şu anda yapılamıyor. Lütfen daha sonra tekrar deneyin.")

    try:
        mevcut = _db.get_user(email)
    except Exception:
        logger.exception("Kayıt DB kontrolü başarısız")
        raise HTTPException(
            status_code=503,
            detail="Kayıt şu anda yapılamıyor. Lütfen daha sonra tekrar deneyin.",
        )
    if mevcut is not None:
        raise HTTPException(
            status_code=409,
            detail="Bu e-posta ile bir hesap zaten var. Giriş yapmayı deneyin.",
        )

    r = request.app.state.redis
    dogrulama_kodu = _kod_uret()
    # Şifre Redis'te yalnızca bcrypt hash olarak bekletilir
    sifre_hash = bcrypt.hashpw(girdi.sifre.encode(), bcrypt.gensalt()).decode()
    try:
        await r.hset(f"kayit:{email}", mapping={"kod": dogrulama_kodu, "sifre_hash": sifre_hash, "davet_kodu": kod})
        await r.expire(f"kayit:{email}", KOD_TTL)
    except Exception:
        logger.exception("Kayıt Redis yazımı başarısız")
        raise HTTPException(
            status_code=503,
            detail="Kayıt şu anda yapılamıyor. Lütfen daha sonra tekrar deneyin.",
        )

    _eposta.gonder(
        email,
        "Jussi doğrulama kodunuz",
        f"Jussi kayıt doğrulama kodunuz: {dogrulama_kodu}\nKod 15 dakika geçerlidir.",
    )
    return {"mesaj": "Doğrulama kodu e-posta adresinize gönderildi."}


@router.post("/api/auth/dogrula")
async def dogrula(girdi: DogrulaGirdi, request: Request):
    """Kod doğruysa 14 günlük deneme hesabı açar ve JWT ile otomatik giriş yapar."""
    await _ip_limiti(request, "dogrula")
    email = _norm(girdi.email)
    r = request.app.state.redis
    kayit_verisi = await r.hgetall(f"kayit:{email}")
    kayit_verisi = { _s(k): _s(v) for k, v in (kayit_verisi or {}).items() }
    if not kayit_verisi:
        raise HTTPException(
            status_code=400,
            detail="Kod bulunamadı veya süresi doldu. Lütfen yeniden kayıt olun.",
        )
    if not secrets.compare_digest(kayit_verisi.get("kod", ""), girdi.kod.strip()):
        raise HTTPException(status_code=400, detail="Kod hatalı.")

    davet_kodu = kayit_verisi.get("davet_kodu", "")
    if davet_kodu and not _db.davet_kodu_kullan(davet_kodu, email):
        raise HTTPException(status_code=409, detail="Davet kodu bu sırada kullanıldı. Yeni bir kod isteyin.")

    try:
        kullanici = _db.create_deneme_kullanici(email, kayit_verisi["sifre_hash"])
    except ValueError:
        raise HTTPException(
            status_code=409, detail="Bu e-posta ile bir hesap zaten var.",
        )
    await r.delete(f"kayit:{email}")

    token = create_token(email, "deneme", deneme_bitis=kullanici["deneme_bitis"])
    logger.info("Yeni deneme hesabı: %s (bitiş: %s)", email, kullanici["deneme_bitis"])
    return {
        "token": token,
        "username": email,
        "tier": "deneme",
        "deneme_bitis": kullanici["deneme_bitis"],
    }


@router.post("/api/auth/sifre-sifirla-istek")
async def sifre_sifirla_istek(girdi: SifirlaIstekGirdi, request: Request):
    """Sıfırlama kodu gönderir. Hesap var/yok bilgisi sızdırılmaz."""
    await _ip_limiti(request, "sifre-istek")
    email = _norm(girdi.email)
    GENEL_YANIT = {"mesaj": "Bu e-posta kayıtlıysa sıfırlama kodu gönderildi."}
    try:
        user = _db.get_user(email)
    except Exception:
        logger.exception("Şifre sıfırlama DB kontrolü başarısız")
        user = None
    if user is None:
        return GENEL_YANIT
    kod = _kod_uret()
    r = request.app.state.redis
    await r.set(f"sifre:{email}", kod, ex=KOD_TTL)
    _eposta.gonder(
        email,
        "Jussi şifre sıfırlama kodunuz",
        f"Şifre sıfırlama kodunuz: {kod}\nKod 15 dakika geçerlidir.",
    )
    return GENEL_YANIT


@router.post("/api/auth/sifre-sifirla")
async def sifre_sifirla(girdi: SifirlaGirdi, request: Request):
    """Kod doğruysa şifreyi günceller."""
    await _ip_limiti(request, "sifre")
    email = _norm(girdi.email)
    if len(girdi.yeni_sifre) < 8:
        raise HTTPException(status_code=400, detail="Şifre en az 8 karakter olmalı.")
    r = request.app.state.redis
    kod = await r.get(f"sifre:{email}")
    kod = _s(kod) if kod else None
    if not kod or not secrets.compare_digest(kod, girdi.kod.strip()):
        raise HTTPException(status_code=400, detail="Kod hatalı veya süresi doldu.")
    _db.update_password(email, girdi.yeni_sifre)
    await r.delete(f"sifre:{email}")
    return {"mesaj": "Şifreniz güncellendi. Giriş yapabilirsiniz."}
