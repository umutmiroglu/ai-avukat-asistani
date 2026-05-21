"""
moduller/toplanti/api_toplanti.py — A8: Video Konferans

Endpoints:
    POST /api/toplanti/olustur          → Yeni toplantı oluştur, link döner
    GET  /api/toplanti/gecmis           → Avukatın geçmiş toplantıları
    POST /api/toplanti/{id}/sonlandir   → Toplantıyı kapat, süreyi kaydet

Jitsi: Varsayılan olarak meet.jit.si kullanılır.
       VPS'e Jitsi kurulunca JITSI_BASE_URL=https://meet.jussi.tr ile geçiş yapılır.
"""

import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from pydantic import BaseModel

import toplanti_db as _tdb

router = APIRouter()

# VPS'e Jitsi kurulunca env'den override edilir
JITSI_BASE = os.getenv("JITSI_BASE_URL", "https://meet.jit.si").rstrip("/")
SURE_SINIRI_DK = 60  # bilgi amaçlı; Jitsi cloud'da zorunlu değil


# ---------------------------------------------------------------------------
# Pydantic şemaları
# ---------------------------------------------------------------------------

class ToplantıGirdi(BaseModel):
    muvekkil: str = ""
    baslik: str = "Hukuki Görüşme"


class ToplantıSonucGirdi(BaseModel):
    sure_dk: int = 0


class ToplantıBilgi(BaseModel):
    id: str
    muvekkil: str
    baslik: str
    link: str
    oda_adi: str
    tarih: str
    sure_dk: int
    aktif: bool
    jitsi_base: str


# ---------------------------------------------------------------------------
# Endpoint 1 — Toplantı oluştur
# ---------------------------------------------------------------------------

@router.post("/api/toplanti/olustur", response_model=ToplantıBilgi)
async def toplanti_olustur(girdi: ToplantıGirdi, request: Request):
    """
    Benzersiz oda adıyla Jitsi toplantısı oluşturur.
    Frontend bu linki müvekkile gönderir; her iki taraf aynı odaya girer.
    """
    # Güvenli, benzersiz oda adı: "jussi-" + UUID'nin ilk 12 hanesi
    oda_adi = "jussi-" + str(uuid.uuid4()).replace("-", "")[:12]
    link = f"{JITSI_BASE}/{oda_adi}"

    toplanti_id = str(uuid.uuid4())
    tarih = datetime.now(timezone.utc).isoformat()

    # Kullanıcı adını auth'tan al (yoksa boş)
    avukat_id = ""
    try:
        from auth import verify_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = verify_token(auth_header[7:])
            avukat_id = payload.get("sub", "")
    except Exception:
        pass

    _tdb.toplanti_kaydet(
        toplanti_id=toplanti_id,
        avukat_id=avukat_id,
        muvekkil=girdi.muvekkil,
        baslik=girdi.baslik,
        link=link,
        oda_adi=oda_adi,
        tarih=tarih,
    )

    return ToplantıBilgi(
        id=toplanti_id,
        muvekkil=girdi.muvekkil,
        baslik=girdi.baslik,
        link=link,
        oda_adi=oda_adi,
        tarih=tarih,
        sure_dk=0,
        aktif=True,
        jitsi_base=JITSI_BASE,
    )


# ---------------------------------------------------------------------------
# Endpoint 2 — Geçmiş toplantılar
# ---------------------------------------------------------------------------

@router.get("/api/toplanti/gecmis")
async def toplanti_gecmis(request: Request, limit: int = 20):
    """Avukatın geçmiş toplantılarını döner (son 20, en yeni üstte)."""
    avukat_id = ""
    try:
        from auth import verify_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = verify_token(auth_header[7:])
            avukat_id = payload.get("sub", "")
    except Exception:
        pass

    toplantılar = _tdb.gecmis_listele(avukat_id, limit=min(limit, 50))
    return {"toplantılar": toplantılar, "toplam": len(toplantılar)}


# ---------------------------------------------------------------------------
# Endpoint 3 — Toplantıyı sonlandır
# ---------------------------------------------------------------------------

@router.post("/api/toplanti/{toplanti_id}/sonlandir")
async def toplanti_sonlandir(toplanti_id: str, girdi: ToplantıSonucGirdi):
    """Toplantıyı kapatır ve süreyi kaydeder."""
    _tdb.toplanti_sonlandir(toplanti_id, girdi.sure_dk)
    return {"durum": "tamam"}
