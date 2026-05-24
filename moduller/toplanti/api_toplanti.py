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

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from moduller.toplanti import toplanti_db as _tdb

router = APIRouter()


def _auth():
    from app import require_auth
    return require_auth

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
async def toplanti_olustur(
    girdi: ToplantıGirdi,
    kullanici: str = Depends(_auth()),
):
    """
    Benzersiz oda adıyla Jitsi toplantısı oluşturur.
    Frontend bu linki müvekkile gönderir; her iki taraf aynı odaya girer.
    """
    # Güvenli, benzersiz oda adı: "jussi-" + UUID'nin ilk 12 hanesi
    oda_adi = "jussi-" + str(uuid.uuid4()).replace("-", "")[:12]
    link = f"{JITSI_BASE}/{oda_adi}"

    toplanti_id = str(uuid.uuid4())
    tarih = datetime.now(timezone.utc).isoformat()

    _tdb.toplanti_kaydet(
        toplanti_id=toplanti_id,
        avukat_id=kullanici,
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
async def toplanti_gecmis(
    limit: int = 20,
    kullanici: str = Depends(_auth()),
):
    """Avukatın geçmiş toplantılarını döner (son 20, en yeni üstte)."""
    toplantılar = _tdb.gecmis_listele(kullanici, limit=min(limit, 50))
    return {"toplantılar": toplantılar, "toplam": len(toplantılar)}


# ---------------------------------------------------------------------------
# Endpoint 3 — Toplantıyı sonlandır
# ---------------------------------------------------------------------------

@router.post("/api/toplanti/{toplanti_id}/sonlandir")
async def toplanti_sonlandir(toplanti_id: str, girdi: ToplantıSonucGirdi):
    """Toplantıyı kapatır ve süreyi kaydeder."""
    _tdb.toplanti_sonlandir(toplanti_id, girdi.sure_dk)
    return {"durum": "tamam"}
