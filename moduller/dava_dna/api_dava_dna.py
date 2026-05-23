"""
moduller/dava_dna/api_dava_dna.py — B4: Dava DNA Haritası

Belgelerden otomatik zaman çizelgesi, taraf ağı ve delil haritası çıkarır.

Endpoints:
    POST /api/dava-dna/yukle           → Belge yükle (metin çıkar, Redis'e kaydet)
    POST /api/dava-dna/olustur         → DNA pipeline başlat (ARQ job)
    GET  /api/dava-dna/durum/{job_id}  → Pipeline iş durumu
    GET  /api/dava-dna/{dava_id}       → Kayıtlı DNA verisi
    GET  /api/dava-dna/liste           → Kullanıcının tüm DNA'ları
    DELETE /api/dava-dna/{dava_id}     → DNA sil

Pipeline: task_type="dava_dna" → R1 JSON çıkarım → Sonnet Türkçe
"""

import io
import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from moduller.dava_dna import dava_dna_db as db

logger = logging.getLogger(__name__)

router = APIRouter()

_BELGE_TTL = 86400        # 24 saat
_SONUC_TTL = 86400 * 7    # 7 gün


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


def _auth_kullanici(request: Request) -> str:
    try:
        from auth import verify_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            return verify_token(auth_header[7:])
    except Exception:
        pass
    return ""


# ---------------------------------------------------------------------------
# POST /api/dava-dna/yukle
# ---------------------------------------------------------------------------

@router.post("/api/dava-dna/yukle")
async def dna_belge_yukle(
    request: Request,
    dosya: UploadFile = File(...),
    etiket: str = Form(default=""),
):
    """Tek belge yükler, metnini çıkarır, Redis'e kaydeder."""
    kullanici = _auth_kullanici(request)
    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    if not dosya.filename:
        raise HTTPException(status_code=422, detail="Dosya adı boş.")

    icerik = await dosya.read()
    if len(icerik) > 3 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Dosya 3 MB sınırını aşıyor.")
    try:
        metin = _metin_cikart(dosya.filename, icerik)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Dosya okunamadı: {e}")

    if len(metin) < 20:
        raise HTTPException(status_code=422, detail="Belgeden yeterli metin çıkarılamadı.")

    try:
        import kvkk as _kvkk
        metin = _kvkk.anonimize(metin)
    except Exception:
        pass

    belge_id = str(uuid.uuid4())
    etiket_son = etiket.strip() or dosya.filename

    r = request.app.state.redis
    await r.setex(
        f"dna_belge:{belge_id}",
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

    return {
        "belge_id": belge_id,
        "dosya_adi": dosya.filename,
        "etiket": etiket_son,
        "karakter_sayisi": len(metin),
    }


# ---------------------------------------------------------------------------
# POST /api/dava-dna/olustur
# ---------------------------------------------------------------------------

class DnaOlusturGirdi(BaseModel):
    dava_id: str
    dava_adi: str
    belge_idler: list[str]


@router.post("/api/dava-dna/olustur")
async def dna_olustur(girdi: DnaOlusturGirdi, request: Request):
    """
    Yüklenen belgelerden DNA çıkarımı için ARQ pipeline başlatır.
    """
    kullanici = _auth_kullanici(request)
    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    if not girdi.belge_idler:
        raise HTTPException(status_code=422, detail="En az 1 belge gerekli.")
    if len(girdi.belge_idler) > 10:
        raise HTTPException(status_code=422, detail="En fazla 10 belge analiz edilebilir.")

    r = request.app.state.redis

    # Belgeleri yükle
    belgeler = []
    for bid in girdi.belge_idler:
        ham = await r.get(f"dna_belge:{bid}")
        if not ham:
            raise HTTPException(status_code=404, detail=f"Belge bulunamadı: {bid}")
        belgeler.append(json.loads(ham))

    # Birleşik prompt
    belge_bloklari = []
    for i, b in enumerate(belgeler, 1):
        belge_bloklari.append(
            f"=== BELGE {i}: {b['etiket']} ===\n{b['metin'][:4000]}"
        )
    birlesik_metin = "\n\n".join(belge_bloklari)

    job_id = str(uuid.uuid4())

    try:
        arq_pool = request.app.state.arq
        await arq_pool.enqueue_job(
            "run_pipeline_task",
            job_id=job_id,
            task_type="dava_dna",
            prompt=birlesik_metin,
            context=(
                f"Dava: {girdi.dava_adi} | "
                f"Belgeler: {', '.join(b['etiket'] for b in belgeler)}"
            ),
            user_id=kullanici,
            output_format="json",
        )
    except Exception as e:
        logger.exception("DNA ARQ enqueue başarısız: %s", e)
        raise HTTPException(status_code=503, detail="İş kuyruğu kullanılamıyor.")

    # Meta kaydet (sonuçla birlikte dava_id eşleştirmek için)
    await r.setex(
        f"dna_meta:{job_id}",
        _SONUC_TTL,
        json.dumps({
            "dava_id": girdi.dava_id,
            "dava_adi": girdi.dava_adi,
            "kullanici": kullanici,
            "belgeler": [{"belge_id": b["belge_id"], "etiket": b["etiket"]} for b in belgeler],
        }, ensure_ascii=False),
    )

    logger.info("dna_olustur — job_id=%s, dava=%s, belge=%d", job_id, girdi.dava_id, len(belgeler))
    return {"job_id": job_id, "belge_sayisi": len(belgeler), "durum": "baslatildi"}


# ---------------------------------------------------------------------------
# GET /api/dava-dna/durum/{job_id}
# ---------------------------------------------------------------------------

@router.get("/api/dava-dna/durum/{job_id}")
async def dna_pipeline_durum(job_id: str, request: Request):
    """Pipeline iş durumunu döner. Tamamlandığında DNA'yı DB'ye kaydeder."""
    kullanici = _auth_kullanici(request)
    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    redis = request.app.state.redis
    veri = await redis.hgetall(f"pipe:{job_id}")
    if not veri:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    durum = veri.get("durum", "bilinmiyor")
    dna_verisi = None

    if durum == "tamamlandi":
        sonuc_ham = veri.get("sonuc", "")
        meta_ham = await redis.get(f"dna_meta:{job_id}")
        meta = json.loads(meta_ham) if meta_ham else {}

        # JSON parse
        try:
            temiz = sonuc_ham.strip()
            if temiz.startswith("```"):
                satirlar = temiz.split("\n")
                ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
                temiz = ic.strip()
            parsed = json.loads(temiz)
        except Exception:
            parsed = {"timeline": [], "parties": [], "evidence_map": []}

        timeline = parsed.get("timeline", [])
        parties = parsed.get("parties", [])
        evidence_map = parsed.get("evidence_map", [])

        # DB'ye kaydet
        dava_id = meta.get("dava_id", job_id)
        dava_adi = meta.get("dava_adi", "İsimsiz Dava")
        kaynak_belgeler = meta.get("belgeler", [])

        if meta.get("kullanici") == kullanici:
            db.dna_kaydet(
                kullanici=kullanici,
                dava_id=dava_id,
                dava_adi=dava_adi,
                timeline=timeline,
                parties=parties,
                evidence_map=evidence_map,
                kaynak_belgeler=kaynak_belgeler,
            )

        dna_verisi = {
            "dava_id": dava_id,
            "dava_adi": dava_adi,
            "timeline": timeline,
            "parties": parties,
            "evidence_map": evidence_map,
        }

    return {
        "job_id": job_id,
        "durum": durum,
        "hata": veri.get("hata", ""),
        "duration_total": float(veri.get("duration_total", 0) or 0),
        "dna": dna_verisi,
    }


# ---------------------------------------------------------------------------
# GET /api/dava-dna/liste
# ---------------------------------------------------------------------------

@router.get("/api/dava-dna/liste")
async def dna_listele(request: Request):
    """Kullanıcının tüm dava DNA'larını listeler."""
    kullanici = _auth_kullanici(request)
    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    return {"davalar": db.dna_listele(kullanici)}


# ---------------------------------------------------------------------------
# GET /api/dava-dna/{dava_id}
# ---------------------------------------------------------------------------

@router.get("/api/dava-dna/{dava_id}")
async def dna_getir(dava_id: str, request: Request):
    """Kayıtlı dava DNA'sını döner."""
    kullanici = _auth_kullanici(request)
    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    dna = db.dna_getir(dava_id, kullanici)
    if not dna:
        raise HTTPException(status_code=404, detail="Bu dava için DNA bulunamadı.")
    return dna


# ---------------------------------------------------------------------------
# DELETE /api/dava-dna/{dava_id}
# ---------------------------------------------------------------------------

@router.delete("/api/dava-dna/{dava_id}")
async def dna_sil(dava_id: str, request: Request):
    """Dava DNA verisini siler."""
    kullanici = _auth_kullanici(request)
    if not kullanici:
        raise HTTPException(status_code=401, detail="Kimlik doğrulaması gerekli.")

    silindi = db.dna_sil(dava_id, kullanici)
    return {"silindi": silindi}
