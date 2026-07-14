"""
moduller/celiski/api_celiski.py — A2: Belgeler Arası Çelişki Tespiti

Endpoints:
    POST /api/celiski/yukle          → Belge yükle, metin çıkar, Redis'e kaydet
    POST /api/celiski/analiz         → Yüklenen belgeleri karşılaştır, ARQ job başlat
    GET  /api/celiski/durum/{job_id} → İş durumu + çelişki sonuçları
    DELETE /api/celiski/belge/{id}   → Yüklenen belgeyi sil

Pipeline: task_type="celiski" → R1 çelişki JSON → Sonnet Türkçe rapor

Belge oturumu: Redis'te 24 saat saklanır (key: celiski_belge:{belge_id})
"""

import hashlib
import io
import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()


def _auth():
    from app import require_auth
    return require_auth

_BELGE_TTL = 86400       # 24 saat — yüklenen belge metni
_SONUC_TTL = 86400 * 7   # 7 gün — analiz sonucu


# ---------------------------------------------------------------------------
# Yardımcı: Dosyadan metin çıkar
# ---------------------------------------------------------------------------

def _metin_cikart(dosya_adi: str, icerik: bytes) -> str:
    adi = dosya_adi.lower()
    if adi.endswith(".pdf"):
        import pdfplumber
        with pdfplumber.open(io.BytesIO(icerik)) as pdf:
            parcalar = [s.extract_text() or "" for s in pdf.pages]
        return "\n".join(parcalar).strip()
    if adi.endswith((".docx", ".doc")):
        from docx import Document
        doc = Document(io.BytesIO(icerik))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return icerik.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Endpoint 1 — Belge yükle
# ---------------------------------------------------------------------------

@router.post("/api/celiski/yukle")
async def celiski_yukle(
    request: Request,
    dosya: UploadFile = File(...),
    etiket: str = Form(default=""),
):
    """
    Tek belge yükler, metnini çıkarır, Redis'e kaydeder.
    Dönüş: {belge_id, dosya_adi, karakter_sayisi}
    """
    if not dosya.filename:
        raise HTTPException(status_code=422, detail="Dosya adı boş.")

    icerik = await dosya.read()
    try:
        metin = _metin_cikart(dosya.filename, icerik)
    except Exception as e:
        logger.warning("Dosya okunamadı: %s", e)
        raise HTTPException(status_code=422, detail="Dosya okunamadı. PDF, DOCX veya TXT formatında geçerli bir dosya yükleyin.")

    if len(metin) < 20:
        raise HTTPException(status_code=422, detail="Belgeden metin çıkarılamadı veya çok kısa.")

    # KVKK
    try:
        import kvkk as _kvkk
        metin = _kvkk.anonimize(metin)
    except Exception:
        pass

    belge_id = str(uuid.uuid4())
    etiket_son = etiket.strip() or dosya.filename

    r = request.app.state.redis
    await r.setex(
        f"celiski_belge:{belge_id}",
        _BELGE_TTL,
        json.dumps({
            "belge_id": belge_id,
            "dosya_adi": dosya.filename,
            "etiket": etiket_son,
            "metin": metin,
            "karakter_sayisi": len(metin),
            "yuklendi": datetime.now(timezone.utc).isoformat(),
        }, ensure_ascii=False),
    )

    logger.info("celiski_yukle — belge_id=%s, dosya=%s, karakter=%d",
                belge_id, dosya.filename, len(metin))

    return {
        "belge_id": belge_id,
        "dosya_adi": dosya.filename,
        "etiket": etiket_son,
        "karakter_sayisi": len(metin),
    }


# ---------------------------------------------------------------------------
# Endpoint 2 — Analiz başlat
# ---------------------------------------------------------------------------

class AnalizGirdi(BaseModel):
    belge_idler: list[str]   # En az 2, en fazla 10 belge


@router.post("/api/celiski/analiz")
async def celiski_analiz(
    girdi: AnalizGirdi,
    request: Request,
    kullanici: str = Depends(_auth()),
):
    """
    Yüklenen belgeleri Redis'ten çeker, birleşik metin oluşturur,
    ARQ pipeline task'ı başlatır.
    """
    if len(girdi.belge_idler) < 2:
        raise HTTPException(status_code=422, detail="En az 2 belge gerekli.")
    if len(girdi.belge_idler) > 10:
        raise HTTPException(status_code=422, detail="En fazla 10 belge analiz edilebilir.")

    r = request.app.state.redis

    # İdempotency: aynı belge seti için tekrar analiz başlatılmasın
    idem_hash = hashlib.sha256(":".join(sorted(girdi.belge_idler)).encode()).hexdigest()
    idem_key = f"celiski_idem:{kullanici}:{idem_hash}"
    varolan_job_id = await r.get(idem_key)
    if varolan_job_id:
        logger.info("celiski_analiz idempotent — mevcut job_id=%s kullanılıyor", varolan_job_id)
        return {"job_id": varolan_job_id, "belge_sayisi": len(girdi.belge_idler), "durum": "mevcut"}

    # Belgeleri Redis'ten yükle
    belgeler = []
    for bid in girdi.belge_idler:
        ham = await r.get(f"celiski_belge:{bid}")
        if not ham:
            raise HTTPException(status_code=404, detail=f"Belge bulunamadı: {bid}")
        belgeler.append(json.loads(ham))

    # Birleşik prompt metni
    belge_bloklari = []
    for i, b in enumerate(belgeler, 1):
        blok = (
            f"=== BELGE {i}: {b['etiket']} ===\n"
            f"{b['metin'][:3000]}"  # Her belge max 3000 karakter
        )
        belge_bloklari.append(blok)

    birlesik_metin = "\n\n".join(belge_bloklari)

    job_id = str(uuid.uuid4())

    try:
        arq_pool = request.app.state.arq
        await arq_pool.enqueue_job(
            "run_pipeline_task",
            job_id=job_id,
            task_type="celiski",
            prompt=birlesik_metin,
            context=(
                f"Karşılaştırılan belgeler: "
                + ", ".join(b["etiket"] for b in belgeler)
            ),
            user_id=kullanici,
            output_format="json",
        )
    except Exception as e:
        logger.exception("ARQ enqueue başarısız: %s", e)
        raise HTTPException(status_code=503, detail="İş kuyruğu kullanılamıyor.")

    # Job meta verisini Redis'e yaz (belge listesi için)
    await r.setex(
        f"celiski_meta:{job_id}",
        _SONUC_TTL,
        json.dumps({
            "belgeler": [{"belge_id": b["belge_id"], "etiket": b["etiket"]} for b in belgeler],
            "baslangic": datetime.now(timezone.utc).isoformat(),
        }, ensure_ascii=False),
    )
    # İdempotency kaydı — aynı belge seti tekrar gönderilirse mevcut job döner
    await r.setex(idem_key, _SONUC_TTL, job_id)

    logger.info("celiski_analiz — job_id=%s, belge_sayisi=%d, avukat=%s",
                job_id, len(belgeler), kullanici)

    return {"job_id": job_id, "belge_sayisi": len(belgeler), "durum": "baslatildi"}


# ---------------------------------------------------------------------------
# Endpoint 3 — Durum + sonuç
# ---------------------------------------------------------------------------

@router.get("/api/celiski/durum/{job_id}")
async def celiski_durum(job_id: str, request: Request):
    """Pipeline işinin durumunu ve çelişki analizini döner."""
    redis = request.app.state.redis
    veri = await redis.hgetall(f"pipe:{job_id}")

    if not veri:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    durum = veri.get("durum", "bilinmiyor")
    sonuc_ham = veri.get("sonuc", "")
    hata = veri.get("hata", "")

    # Meta veri (belge listesi)
    meta_ham = await redis.get(f"celiski_meta:{job_id}")
    meta = json.loads(meta_ham) if meta_ham else {}

    # JSON parse
    analiz_json = None
    if durum == "tamamlandi" and sonuc_ham:
        try:
            temiz = sonuc_ham.strip()
            if temiz.startswith("```"):
                satirlar = temiz.split("\n")
                ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
                temiz = ic.strip()
            analiz_json = json.loads(temiz)
        except Exception:
            analiz_json = None

    return {
        "job_id": job_id,
        "durum": durum,
        "hata": hata,
        "analiz": analiz_json,
        "belgeler": meta.get("belgeler", []),
        "model": veri.get("model", ""),
        "duration_total": float(veri.get("duration_total", 0) or 0),
    }


# ---------------------------------------------------------------------------
# Endpoint 4 — Belgeyi sil
# ---------------------------------------------------------------------------

@router.delete("/api/celiski/belge/{belge_id}")
async def celiski_belge_sil(belge_id: str, request: Request):
    """Redis'teki yüklü belgeyi siler."""
    r = request.app.state.redis
    silindi = await r.delete(f"celiski_belge:{belge_id}")
    return {"silindi": silindi > 0}
