"""
moduller/uyap_zeka/api_uyap_zeka.py — B3: UYAP Zeka Katmanı

Chrome extension'dan gelen UYAP olaylarını işler, pipeline ile otomatik
hazırlık raporu ve karar analizi üretir.

Endpoints:
    POST /api/uyap/olay           → Chrome extension'dan olay al, işleme başlat
    GET  /api/uyap/aktiviteler    → Kullanıcının UYAP aktivite listesi
    GET  /api/uyap/aktivite/{id}  → Tek aktivite + pipeline sonucu
    GET  /api/uyap/durum/{job_id} → Pipeline iş durumu
"""

import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from moduller.uyap_zeka import uyap_aktivite_db as db

logger = logging.getLogger(__name__)

router = APIRouter()

_SONUC_TTL = 86400 * 7


# ---------------------------------------------------------------------------
# Modeller
# ---------------------------------------------------------------------------

class UyapOlay(BaseModel):
    olay_tipi: str = Field(
        ...,
        description="yeni_dava | durusma_tarihi | karar | belge",
    )
    dava_no: str = ""
    mahkeme: str = ""
    aciklama: str = ""
    ek_veri: dict = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Yardımcı
# ---------------------------------------------------------------------------

def _prompt_olustur(olay: UyapOlay) -> tuple[str, str, str]:
    """(task_type, prompt, context) döner."""
    if olay.olay_tipi == "durusma_tarihi":
        task_type = "uyap_durusma"
        prompt = (
            f"Dava No: {olay.dava_no}\n"
            f"Mahkeme: {olay.mahkeme}\n"
            f"Duruşma Bilgisi: {olay.aciklama}\n"
            f"Ek Bilgiler: {json.dumps(olay.ek_veri, ensure_ascii=False)}"
        )
        context = f"UYAP'tan alınan duruşma tarihi bildirimi. Dava: {olay.dava_no}"

    elif olay.olay_tipi == "karar":
        task_type = "uyap_karar"
        prompt = (
            f"Dava No: {olay.dava_no}\n"
            f"Mahkeme: {olay.mahkeme}\n"
            f"Karar Özeti: {olay.aciklama}\n"
            f"Karar Detayları: {json.dumps(olay.ek_veri, ensure_ascii=False)}"
        )
        context = f"UYAP'tan alınan karar bildirimi. Dava: {olay.dava_no}"

    else:
        # yeni_dava veya belge — genel analiz
        task_type = "analiz"
        prompt = (
            f"Olay Türü: {olay.olay_tipi}\n"
            f"Dava No: {olay.dava_no}\n"
            f"Mahkeme: {olay.mahkeme}\n"
            f"Açıklama: {olay.aciklama}"
        )
        context = f"UYAP otomatik bildirimi. Dava: {olay.dava_no}"

    return task_type, prompt, context


# ---------------------------------------------------------------------------
# POST /api/uyap/olay
# ---------------------------------------------------------------------------

@router.post("/api/uyap/olay")
async def uyap_olay_al(olay: UyapOlay, request: Request):
    """
    Chrome extension'dan UYAP olayı alır.
    Duruşma ve karar olaylarında otomatik pipeline başlatır.
    """
    # Kimlik doğrulama
    kullanici = ""
    try:
        from auth import verify_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            kullanici = verify_token(auth_header[7:])
    except Exception:
        pass

    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    # Aktiviteyi kaydet
    aktivite_id = db.aktivite_kaydet(
        kullanici=kullanici,
        olay_tipi=olay.olay_tipi,
        dava_no=olay.dava_no,
        mahkeme=olay.mahkeme,
        aciklama=olay.aciklama,
        ham_veri=olay.ek_veri,
    )

    # Sadece duruşma ve karar için pipeline başlat
    job_id = None
    if olay.olay_tipi in ("durusma_tarihi", "karar"):
        task_type, prompt, context = _prompt_olustur(olay)
        job_id = str(uuid.uuid4())

        try:
            arq_pool = request.app.state.arq
            await arq_pool.enqueue_job(
                "run_pipeline_task",
                job_id=job_id,
                task_type=task_type,
                prompt=prompt,
                context=context,
                user_id=kullanici,
                output_format="markdown",
            )
            db.pipeline_job_guncelle(aktivite_id, job_id, "isleniyor")
        except Exception as e:
            logger.exception("UYAP pipeline başlatılamadı: %s", e)
            db.durum_guncelle(aktivite_id, "hata")

    logger.info(
        "uyap_olay — tip=%s, dava=%s, kullanici=%s, aktivite=%s",
        olay.olay_tipi, olay.dava_no, kullanici, aktivite_id,
    )

    return {
        "aktivite_id": aktivite_id,
        "job_id": job_id,
        "mesaj": (
            "Duruşma hazırlık raporu hazırlanıyor." if olay.olay_tipi == "durusma_tarihi"
            else "Karar analizi başlatıldı." if olay.olay_tipi == "karar"
            else "Aktivite kaydedildi."
        ),
    }


# ---------------------------------------------------------------------------
# GET /api/uyap/aktiviteler
# ---------------------------------------------------------------------------

@router.get("/api/uyap/aktiviteler")
async def uyap_aktiviteler(request: Request, limit: int = 30):
    """Kullanıcının UYAP aktivitelerini döner."""
    kullanici = ""
    try:
        from auth import verify_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            kullanici = verify_token(auth_header[7:])
    except Exception:
        pass

    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    aktiviteler = db.aktiviteleri_listele(kullanici, min(limit, 100))
    return {"aktiviteler": aktiviteler}


# ---------------------------------------------------------------------------
# GET /api/uyap/aktivite/{aktivite_id}
# ---------------------------------------------------------------------------

@router.get("/api/uyap/aktivite/{aktivite_id}")
async def uyap_aktivite_detay(aktivite_id: str, request: Request):
    """Tek aktivite + varsa pipeline sonucunu döner."""
    kullanici = ""
    try:
        from auth import verify_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            kullanici = verify_token(auth_header[7:])
    except Exception:
        pass

    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    aktivite = db.aktivite_getir(aktivite_id, kullanici)
    if not aktivite:
        raise HTTPException(status_code=404, detail="Aktivite bulunamadı.")

    # Pipeline sonucunu Redis'ten çek
    rapor = None
    job_id = aktivite.get("pipeline_job", "")
    if job_id:
        try:
            r = request.app.state.redis
            veri = await r.hgetall(f"pipe:{job_id}")
            if veri:
                durum = veri.get("durum", "")
                if durum == "tamamlandi":
                    rapor = veri.get("sonuc", "")
                    db.durum_guncelle(aktivite_id, "tamamlandi")
                elif durum == "hata":
                    db.durum_guncelle(aktivite_id, "hata")
        except Exception:
            pass

    return {**aktivite, "rapor": rapor}


# ---------------------------------------------------------------------------
# GET /api/uyap/durum/{job_id}
# ---------------------------------------------------------------------------

@router.get("/api/uyap/durum/{job_id}")
async def uyap_pipeline_durum(job_id: str, request: Request):
    """Pipeline iş durumunu ve sonucunu döner."""
    kullanici = ""
    try:
        from auth import verify_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            kullanici = verify_token(auth_header[7:])
    except Exception:
        pass

    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    r = request.app.state.redis
    veri = await r.hgetall(f"pipe:{job_id}")
    if not veri:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    return {
        "job_id": job_id,
        "durum": veri.get("durum", "bilinmiyor"),
        "sonuc": veri.get("sonuc", "") if veri.get("durum") == "tamamlandi" else "",
        "hata": veri.get("hata", ""),
        "duration_total": float(veri.get("duration_total", 0) or 0),
    }
