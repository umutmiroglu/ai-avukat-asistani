"""
moduller/mevzuat_zeka/api_mevzuat_zeka.py — B8: Mevzuat Değişiklik Zekası

Endpoints:
    GET  /api/mevzuat/etki-analizi              → Kullanıcının dava etki analizleri
    GET  /api/mevzuat/etki-analizi/{degisiklik_id} → Belirli değişikliğin etkilenen davaları
    POST /api/mevzuat/etki-analizi/tetikle      → Manuel etki analizi tetikle (belirli değişiklik)
    GET  /api/radar/gecmis-zengin               → Etki seviyesi bilgisiyle zenginleştirilmiş geçmiş
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Auth bağımlılığı — app.py'deki require_auth'u yeniden kullanamayız;
# router kendi lazy import'unu yapar.
# ---------------------------------------------------------------------------

def _auth():
    """app.py'deki require_auth'u lazy import ile kullan."""
    from auth import require_auth
    return require_auth


# ---------------------------------------------------------------------------
# Pydantic
# ---------------------------------------------------------------------------

class TetikleGirdi(BaseModel):
    degisiklik_id: int = Field(..., gt=0, description="Etki analizi yapılacak değişiklik ID'si")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/api/mevzuat/etki-analizi")
async def etki_analizi_listele(kullanici: str = Depends(_auth())):
    """
    Kullanıcının tüm dava etki analizlerini döndürür.
    Kritik → Önemli → Bilgi sırasıyla sıralanır.
    """
    from moduller.mevzuat_zeka import radar_db
    return radar_db.etki_analizi_listele(kullanici, limit=100)


@router.get("/api/mevzuat/etki-analizi/{degisiklik_id}")
async def degisiklik_etkilenen_davalar(
    degisiklik_id: int,
    kullanici: str = Depends(_auth()),
):
    """Belirli bir değişiklikten etkilenen davaları döndürür."""
    from moduller.mevzuat_zeka import radar_db
    return radar_db.degisiklik_etkilenen_davalar(degisiklik_id, kullanici)


@router.post("/api/mevzuat/etki-analizi/tetikle", status_code=202)
async def etki_analizi_tetikle(
    girdi: TetikleGirdi,
    kullanici: str = Depends(_auth()),
):
    """
    Belirli bir mevzuat değişikliği için etki analizini manuel olarak tetikler.
    Mevcut analizleri silerek yeniden çalıştırır.
    """
    from moduller.mevzuat_zeka import radar_db
    from moduller.dava_kasasi import dava_kasasi_db
    from moduller.mevzuat_zeka.radar import dava_etki_analizi

    kayitlar = radar_db.degisiklik_gecmisi(limit=200)
    degisiklik = next((k for k in kayitlar if k["id"] == girdi.degisiklik_id), None)
    if not degisiklik:
        raise HTTPException(status_code=404, detail="Değişiklik bulunamadı.")

    davalar = dava_kasasi_db.davalari_listele(kullanici)
    if not davalar:
        return {"mesaj": "Aktif dava bulunamadı — analiz atlandı.", "etkilenen": 0}

    dava_etki_analizi(
        degisiklik_id=girdi.degisiklik_id,
        degisiklik=degisiklik,
        kullanici=kullanici,
        davalar=davalar,
    )

    etkilenenler = radar_db.degisiklik_etkilenen_davalar(girdi.degisiklik_id, kullanici)
    logger.info(
        "Manuel etki analizi: degisiklik_id=%d kullanici=%s etkilenen_dava=%d",
        girdi.degisiklik_id, kullanici, len(etkilenenler),
    )
    return {"mesaj": "Etki analizi tamamlandı.", "etkilenen": len(etkilenenler)}


@router.get("/api/radar/gecmis-zengin")
async def radar_gecmis_zengin(kullanici: str = Depends(_auth())):
    """
    Değişiklik geçmişini her kayıt için etki seviyesi bilgisiyle döndürür.
    Frontend'in 🔴/🟡/🟢 badge'leri göstermesi için kullanılır.
    """
    from moduller.mevzuat_zeka import radar_db
    kayitlar = radar_db.degisiklik_gecmisi(limit=50)
    for k in kayitlar:
        seviye = radar_db.degisiklik_etki_seviyesi(k["id"], kullanici)
        k["etki_seviyesi"] = seviye  # None | "kritik" | "onemli" | "bilgi"
        k["etkilenen_davalar"] = radar_db.degisiklik_etkilenen_davalar(k["id"], kullanici)
    return kayitlar
