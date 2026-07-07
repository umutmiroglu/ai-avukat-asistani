"""
moduller/arabuluculuk_koc/api_arabuluculuk_koc.py — B6: Arabuluculuk Koç Modu

Endpoints:
    POST /api/arb-koc/analiz             → BATNA/ZOPA hesapla, müzakere stratejisi üret
    GET  /api/arb-koc/durum/{job_id}     → Analiz durumu + sonuçlar
    POST /api/arb-koc/simule             → Karşı taraf tepkisi simüle et (teklif bazlı)
    GET  /api/arb-koc/sim-durum/{job_id} → Simülasyon sonucu

Pipeline:
    task_type="arabuluculuk_koc"    → BATNA/ZOPA JSON → Sonnet müzakere brifing
    task_type="arabuluculuk_simule" → Karşı taraf tepki JSON → Sonnet format

Oturum: Her analiz job_id ile takip edilir (7 gün TTL)
"""

import json
import logging
import uuid
from typing import Optional

import kvkk as _kvkk
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()

_SONUC_TTL = 86400 * 7  # 7 gün


# ---------------------------------------------------------------------------
# Pydantic modeller
# ---------------------------------------------------------------------------

class AnalizGirdi(BaseModel):
    dava_ozeti: str = Field(..., min_length=20, description="Davanın kısa özeti")
    musteri_talep: float = Field(..., gt=0, description="Müvekkilin talep ettiği tutar (TL)")
    musteri_min_kabul: float = Field(..., gt=0, description="Müvekkilin kabul edeceği minimum (TL)")
    kazanma_olasiligi: int = Field(..., ge=0, le=100, description="Tahmini kazanma olasılığı (%)")
    dava_maliyeti: float = Field(default=0.0, ge=0, description="Tahmini dava maliyeti (TL)")
    karsi_taraf_pozisyonu: Optional[str] = Field(default="", description="Karşı tarafın bilinen pozisyonu")
    dava_turu: Optional[str] = Field(default="", description="Kira, iş, tazminat vb.")


class SimuleGirdi(BaseModel):
    analiz_job_id: str = Field(..., description="Daha önce yapılan BATNA analizinin job_id'si")
    teklif_miktar: float = Field(..., gt=0, description="Avukatın önerdiği uzlaşma miktarı (TL)")
    musteri_talep: float = Field(..., gt=0, description="Orijinal müvekkil talebi")
    karsi_taraf_tahmini_batna: Optional[float] = Field(default=0.0, description="Karşı tarafın tahmini BATNA'sı")
    ek_baglam: Optional[str] = Field(default="", description="Müzakere bağlamı hakkında ek bilgi")


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------

def _json_temizle(ham: str) -> dict:
    temiz = ham.strip()
    if temiz.startswith("```"):
        satirlar = temiz.split("\n")
        ic = "\n".join(
            satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:]
        )
        temiz = ic.strip()
    return json.loads(temiz)


def _analiz_prompt_olustur(girdi: AnalizGirdi) -> tuple[str, str]:
    batna_beklenti = (girdi.musteri_talep * girdi.kazanma_olasiligi / 100) - girdi.dava_maliyeti

    prompt = (
        f"=== DAVA BİLGİLERİ ===\n"
        f"Dava özeti: {girdi.dava_ozeti}\n\n"
        f"=== SAYISAL VERİLER ===\n"
        f"Müvekkil talebi: {girdi.musteri_talep:,.0f} TL\n"
        f"Müvekkil min. kabul: {girdi.musteri_min_kabul:,.0f} TL\n"
        f"Kazanma olasılığı: %{girdi.kazanma_olasiligi}\n"
        f"Tahmini dava maliyeti: {girdi.dava_maliyeti:,.0f} TL\n"
        f"BATNA ham hesabı: {batna_beklenti:,.0f} TL (avukat tarafından hesaplandı)\n"
    )
    if girdi.karsi_taraf_pozisyonu:
        prompt += f"\n=== KARŞI TARAF POZİSYONU ===\n{girdi.karsi_taraf_pozisyonu}\n"
    if girdi.dava_turu:
        prompt += f"\nDava türü: {girdi.dava_turu}\n"

    context = (
        "Yukarıdaki bilgilere dayanarak BATNA/ZOPA analizi ve müzakere stratejisi üret. "
        "Türk hukuku ve arabuluculuk pratiğine uygun ol. SADECE JSON çıktı ver."
    )
    return prompt, context


def _simule_prompt_olustur(girdi: SimuleGirdi) -> tuple[str, str]:
    prompt = (
        f"=== MÜZAKEREDEKİ DURUM ===\n"
        f"Avukatın teklifi: {girdi.teklif_miktar:,.0f} TL\n"
        f"Müvekkilin orijinal talebi: {girdi.musteri_talep:,.0f} TL\n"
        f"Karşı tarafın tahmini BATNA'sı: {girdi.karsi_taraf_tahmini_batna:,.0f} TL\n"
    )
    if girdi.ek_baglam:
        prompt += f"\nEk bağlam: {girdi.ek_baglam}\n"

    context = (
        "Karşı taraf temsilcisi olarak bu teklife gerçekçi müzakere tepkisi ver. "
        "Tipik Türk arabuluculuk dinamiklerini yansıt. SADECE JSON çıktı ver."
    )
    return prompt, context


# ---------------------------------------------------------------------------
# Endpoint 1 — BATNA/ZOPA Analizi
# ---------------------------------------------------------------------------

@router.post("/api/arb-koc/analiz")
async def arb_koc_analiz(request: Request, girdi: AnalizGirdi):
    """
    Dava bilgilerini alır, BATNA/ZOPA hesaplar ve müzakere stratejisi üretir.
    ARQ kuyruğuna ekler; job_id döner.
    """
    arq = getattr(request.app.state, "arq", None)
    if arq is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu hazır değil.")

    job_id = str(uuid.uuid4())
    girdi.dava_ozeti = _kvkk.anonimize(girdi.dava_ozeti)
    if girdi.karsi_taraf_pozisyonu:
        girdi.karsi_taraf_pozisyonu = _kvkk.anonimize(girdi.karsi_taraf_pozisyonu)
    prompt, context = _analiz_prompt_olustur(girdi)

    await arq.enqueue_job(
        "run_pipeline_task",
        job_id=job_id,
        task_type="arabuluculuk_koc",
        prompt=prompt,
        context=context,
        output_format="json",
    )

    logger.info("arb_koc_analiz — job_id=%s, talep=%.0f TL", job_id, girdi.musteri_talep)
    return {"job_id": job_id}


# ---------------------------------------------------------------------------
# Endpoint 2 — Analiz durumu
# ---------------------------------------------------------------------------

@router.get("/api/arb-koc/durum/{job_id}")
async def arb_koc_durum(job_id: str, request: Request):
    """
    BATNA/ZOPA analiz sonucunu döndürür.
    Tamamlanmışsa "analiz" alanında yapılandırılmış JSON bulunur.
    """
    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu bağlantısı kurulamadı.")

    veri = await redis.hgetall(f"pipe:{job_id}")
    if not veri:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    durum = veri.get("durum", "bilinmiyor")
    yanit: dict = {
        "job_id": job_id,
        "durum": durum,
        "hata": veri.get("hata", ""),
        "duration_total": float(veri.get("duration_total", 0) or 0),
    }

    if durum == "tamamlandi":
        sonuc_ham = veri.get("sonuc", "")
        try:
            analiz = _json_temizle(sonuc_ham)
        except (json.JSONDecodeError, ValueError):
            analiz = {"ham_cikti": sonuc_ham}
        yanit["analiz"] = analiz

    return yanit


# ---------------------------------------------------------------------------
# Endpoint 3 — Karşı taraf simülasyonu
# ---------------------------------------------------------------------------

@router.post("/api/arb-koc/simule")
async def arb_koc_simule(request: Request, girdi: SimuleGirdi):
    """
    Avukatın teklifine karşı tarafın nasıl tepki vereceğini simüle eder.
    ARQ kuyruğuna ekler; job_id döner.
    """
    arq = getattr(request.app.state, "arq", None)
    if arq is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu hazır değil.")

    job_id = str(uuid.uuid4())
    if girdi.ek_baglam:
        girdi.ek_baglam = _kvkk.anonimize(girdi.ek_baglam)
    prompt, context = _simule_prompt_olustur(girdi)

    await arq.enqueue_job(
        "run_pipeline_task",
        job_id=job_id,
        task_type="arabuluculuk_simule",
        prompt=prompt,
        context=context,
        output_format="json",
    )

    logger.info("arb_koc_simule — job_id=%s, teklif=%.0f TL", job_id, girdi.teklif_miktar)
    return {"job_id": job_id}


# ---------------------------------------------------------------------------
# Endpoint 4 — Simülasyon durumu
# ---------------------------------------------------------------------------

@router.get("/api/arb-koc/sim-durum/{job_id}")
async def arb_koc_sim_durum(job_id: str, request: Request):
    """Simülasyon sonucunu döndürür."""
    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu bağlantısı kurulamadı.")

    veri = await redis.hgetall(f"pipe:{job_id}")
    if not veri:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    durum = veri.get("durum", "bilinmiyor")
    yanit: dict = {
        "job_id": job_id,
        "durum": durum,
        "hata": veri.get("hata", ""),
        "duration_total": float(veri.get("duration_total", 0) or 0),
    }

    if durum == "tamamlandi":
        sonuc_ham = veri.get("sonuc", "")
        try:
            simule = _json_temizle(sonuc_ham)
        except (json.JSONDecodeError, ValueError):
            simule = {"ham_cikti": sonuc_ham}
        yanit["simule"] = simule

    return yanit
