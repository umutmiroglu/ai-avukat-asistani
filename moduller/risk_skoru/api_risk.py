"""
moduller/risk_skoru/api_risk.py — B5: Hukuki Risk Skoru (Sözleşme Analizi)

Endpoints:
    POST /api/risk-skoru/analiz      → Sözleşme metni veya dosya yükle, ARQ job başlat
    GET  /api/risk-skoru/durum/{id}  → İş durumu + sonuç
    GET  /api/risk-skoru/gecmis      → Avukatın geçmiş analizleri
    POST /api/risk-skoru/duzelt/{id} → Riskli madde için düzeltilmiş taslak üret

Pipeline: task_type="sozlesme_risk" → Haiku JSON analizi → Sonnet Türkçe rapor
Risk skoru ağırlıklandırma:
    Risk 8-10 → 3x ağırlık (kritik)
    Risk 5-7  → 1.5x ağırlık (orta)
    Risk 1-4  → 1x ağırlık (düşük)
    Eksik madde → her biri -5 puan
    Haksız şart → her biri -10 puan
"""

import io
import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Yardımcı: Dosyadan metin çıkar
# ---------------------------------------------------------------------------

def _metin_cikart(dosya_adi: str, icerik: bytes) -> str:
    """PDF veya DOCX'ten düz metin çıkarır."""
    adi = dosya_adi.lower()

    if adi.endswith(".pdf"):
        import pdfplumber
        with pdfplumber.open(io.BytesIO(icerik)) as pdf:
            parcalar = [sayfa.extract_text() or "" for sayfa in pdf.pages]
        return "\n".join(parcalar).strip()

    if adi.endswith((".docx", ".doc")):
        from docx import Document
        doc = Document(io.BytesIO(icerik))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())

    # Düz metin fallback
    return icerik.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Yardımcı: Risk skoru hesapla (JSON analizinden)
# ---------------------------------------------------------------------------

def _risk_skoru_hesapla(analiz_json: dict) -> int:
    """
    Analiz JSON'undan ağırlıklı risk skoru hesaplar.
    Düşük skor = düşük risk (0=ideal, 100=kritik riskli).
    """
    maddeler = analiz_json.get("maddeler", [])
    if not maddeler:
        return analiz_json.get("genel_skor", 50)

    toplam_agirlik = 0
    agirlikli_risk = 0

    for madde in maddeler:
        r = madde.get("risk_seviyesi", 5)
        if r >= 8:
            agirlik = 3
        elif r >= 5:
            agirlik = 1.5
        else:
            agirlik = 1
        toplam_agirlik += agirlik
        agirlikli_risk += r * agirlik

    if toplam_agirlik == 0:
        ham_skor = 50
    else:
        # Risk 1-10 skalasını 0-100'e normalize et
        ortalama = agirlikli_risk / toplam_agirlik
        ham_skor = int((ortalama / 10) * 100)

    # Cezalar
    eksik = len(analiz_json.get("eksik_maddeler", []))
    haksiz = len(analiz_json.get("haksiz_sartlar", []))
    ceza = eksik * 5 + haksiz * 10

    skor = min(100, ham_skor + ceza)
    return skor


# ---------------------------------------------------------------------------
# Endpoint 1 — Analiz başlat
# ---------------------------------------------------------------------------

class MetinGirdi(BaseModel):
    metin: str


@router.post("/api/risk-skoru/analiz")
async def risk_skoru_analiz(
    request: Request,
    metin: str = Form(default=""),
    dosya: UploadFile = File(default=None),
):
    """
    Sözleşme metnini veya dosyasını alır, ARQ pipeline task'ı başlatır.
    Dönüş: {job_id} — frontend bu id ile /durum/{job_id} endpoint'ini dinler.
    """
    # --- Kimlik doğrulama ---
    avukat_id = ""
    try:
        from auth import verify_token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = verify_token(auth_header[7:])
            avukat_id = payload.get("sub", "")
    except Exception:
        pass

    # --- Metin kaynağı: dosya veya form ---
    sozlesme_metni = ""
    dosya_adi = ""
    if dosya and dosya.filename:
        dosya_adi = dosya.filename
        icerik = await dosya.read()
        try:
            sozlesme_metni = _metin_cikart(dosya_adi, icerik)
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Dosya okunamadı: {e}")
    elif metin.strip():
        sozlesme_metni = metin.strip()
    else:
        raise HTTPException(status_code=422, detail="Metin veya dosya gerekli.")

    if len(sozlesme_metni) < 50:
        raise HTTPException(status_code=422, detail="Metin çok kısa (en az 50 karakter).")

    # --- KVKK anonimleştirme ---
    try:
        import kvkk as _kvkk
        sozlesme_metni = _kvkk.anonimize(sozlesme_metni)
    except Exception:
        pass

    # --- ARQ task enqueue ---
    job_id = str(uuid.uuid4())

    try:
        arq_pool = request.app.state.arq_pool
        await arq_pool.enqueue_job(
            "run_pipeline_task",
            job_id=job_id,
            task_type="sozlesme_risk",
            prompt=sozlesme_metni,
            context=(
                f"Sözleşme analizi için yüklenen dosya: {dosya_adi}"
                if dosya_adi else "Yapıştırılan sözleşme metni"
            ),
            user_id=avukat_id,
            output_format="json",
        )
    except Exception as e:
        logger.exception("ARQ enqueue başarısız: %s", e)
        raise HTTPException(status_code=503, detail="İş kuyruğu kullanılamıyor.")

    # Redis'e meta bilgi ekle
    try:
        r = request.app.state.arq_pool
        # arq_pool üzerinden doğrudan Redis erişimi yok — pipeline_task kendisi yazacak
        pass
    except Exception:
        pass

    logger.info("risk_skoru_analiz — job_id=%s, avukat=%s, metin_boy=%d",
                job_id, avukat_id, len(sozlesme_metni))

    return {"job_id": job_id, "durum": "baslatildi"}


# ---------------------------------------------------------------------------
# Endpoint 2 — İş durumu + sonuç
# ---------------------------------------------------------------------------

@router.get("/api/risk-skoru/durum/{job_id}")
async def risk_skoru_durum(job_id: str, request: Request):
    """
    Pipeline işinin durumunu ve tamamlanmışsa sonucunu döner.
    Sonuç JSON ise ayrıca parse edilip risk_skoru alanı eklenir.
    """
    redis = request.app.state.redis
    veri = await redis.hgetall(f"pipe:{job_id}")

    if not veri:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    durum = veri.get("durum", "bilinmiyor")
    sonuc_ham = veri.get("sonuc", "")
    hata = veri.get("hata", "")

    # Sonuç JSON parse dene
    analiz_json = None
    risk_skoru_hesaplandi = None
    if durum == "tamamlandi" and sonuc_ham:
        try:
            # Sonnet bazen ```json ... ``` bloğu ekleyebilir — temizle
            temiz = sonuc_ham.strip()
            if temiz.startswith("```"):
                satirlar = temiz.split("\n")
                ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
                temiz = ic.strip()
            analiz_json = json.loads(temiz)
            risk_skoru_hesaplandi = _risk_skoru_hesapla(analiz_json)
        except Exception:
            analiz_json = None

    return {
        "job_id": job_id,
        "durum": durum,
        "hata": hata,
        "sonuc_ham": sonuc_ham,
        "analiz": analiz_json,
        "risk_skoru": risk_skoru_hesaplandi,
        "model": veri.get("model", ""),
        "duration_total": float(veri.get("duration_total", 0) or 0),
        "baslangic": veri.get("baslangic", ""),
        "bitis": veri.get("bitis", ""),
    }


# ---------------------------------------------------------------------------
# Endpoint 3 — Geçmiş analizler (Redis'ten basit liste — gerçek projede PostgreSQL)
# ---------------------------------------------------------------------------

@router.get("/api/risk-skoru/gecmis")
async def risk_skoru_gecmis(request: Request):
    """
    Şu an Redis tabanlı basit implementasyon.
    İleride PostgreSQL'e job_history ile kayıt yapılacak.
    """
    return {"analizler": [], "toplam": 0, "not": "Geçmiş kaydı yakında eklenecek."}


# ---------------------------------------------------------------------------
# Endpoint 4 — Riskli madde için düzeltilmiş taslak
# ---------------------------------------------------------------------------

class DuzeltGirdi(BaseModel):
    madde_icerik: str
    risk_aciklama: str
    ilgili_kanun: str = ""


@router.post("/api/risk-skoru/duzelt")
async def risk_skoru_duzelt(girdi: DuzeltGirdi, request: Request):
    """
    Riskli bir sözleşme maddesinin TBK'ya uygun düzeltilmiş versiyonunu üretir.
    Doğrudan Sonnet çağrısı — kısa, hızlı (ARQ gereksiz).
    """
    from services.model_router import _call_sonnet

    sistem = (
        "Sen Türk hukuku uzmanı bir sözleşme avukatısın. "
        "Sana verilen sözleşme maddesini TBK/TTK/TKHK'ya tam uyumlu, "
        "taraflara dengeli, haksız şart içermeyen şekilde yeniden yaz. "
        "Sadece düzeltilmiş madde metnini ver; açıklama ekleme."
    )

    prompt = (
        f"Aşağıdaki sözleşme maddesi şu riski taşıyor: {girdi.risk_aciklama}\n"
        f"İlgili kanun: {girdi.ilgili_kanun}\n\n"
        f"Orijinal madde:\n{girdi.madde_icerik}\n\n"
        "Bu maddeyi TBK'ya uygun, hukuki açıdan dengeli şekilde yeniden yaz."
    )

    try:
        duzeltilmis = await _call_sonnet(
            prompt=prompt,
            system=sistem,
            temperature=0.3,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Model hatası: {e}")

    return {"duzeltilmis_madde": duzeltilmis}
