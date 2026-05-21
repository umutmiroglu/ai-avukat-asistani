"""
moduller/kazanma/api_kazanma.py — A1: Kazanma Olasılığı Analizi

Endpoints:
  POST /api/kazanma/analiz          → pipeline başlat, job_id döner
  GET  /api/kazanma/sonuc/{job_id}  → pipeline sonucu (tamamlandıysa DB'ye de kaydeder)
  GET  /api/kazanma/gecmis          → kullanıcının tahmin geçmişi
  PATCH /api/kazanma/{tahmin_id}/gercek-sonuc → gerçek sonucu kaydet
  GET  /api/kazanma/dogruluk        → model doğruluk istatistiği
"""

import json
import re
import uuid
from typing import Optional

import kvkk as _kvkk
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

router = APIRouter()


# ---------------------------------------------------------------------------
# Lazy import — app.py çevrimsel import önlemi
# ---------------------------------------------------------------------------

def _auth():
    from app import require_auth
    return require_auth


def _redis():
    from app import app as _app
    return _app.state.redis_async


# ---------------------------------------------------------------------------
# Pydantic modeller
# ---------------------------------------------------------------------------

class KazanmaAnalizGirdi(BaseModel):
    dava_ozeti: str = Field(..., min_length=30, description="Dava özeti")
    dava_turu:  str = Field(default="", description="Kira / İş / Ticaret vb.")
    deliller:   str = Field(default="", description="Mevcut delil durumu")
    ek_bilgi:   str = Field(default="", description="Mahkeme, tarih, diğer bilgiler")


class GercekSonucGirdi(BaseModel):
    gercek_sonuc: str = Field(..., description="kazandi | kaybetti | uzlasma | bekliyor")


# ---------------------------------------------------------------------------
# Yardımcı — JSON temizle
# ---------------------------------------------------------------------------

def _json_temizle(metin: str) -> str:
    """LLM'in ```json ... ``` bloğunu temizler."""
    metin = metin.strip()
    if metin.startswith("```"):
        satirlar = metin.split("\n")
        bitis = len(satirlar) - 1 if satirlar[-1].strip().startswith("```") else len(satirlar)
        metin = "\n".join(satirlar[1:bitis])
    return metin.strip()


def _json_dogrula(sonuc_json: dict) -> dict:
    """Pipeline çıktısından kazanma alanlarını çıkarır; eksik alanları varsayılanla doldurur."""
    olasilik = int(sonuc_json.get("kazanma_olasiligi", 50))
    olasilik = max(0, min(100, olasilik))

    guven = sonuc_json.get("guven_araligi", {})
    guven_alt = max(0, min(100, int(guven.get("alt", max(0, olasilik - 15)))))
    guven_ust = max(0, min(100, int(guven.get("ust", min(100, olasilik + 15)))))

    return {
        "kazanma_olasiligi":    olasilik,
        "guven_araligi_alt":    guven_alt,
        "guven_araligi_ust":    guven_ust,
        "kritik_faktorler":     sonuc_json.get("kritik_faktorler", []),
        "risk_faktorleri":      sonuc_json.get("risk_faktorleri", []),
        "ictihat_referanslari": sonuc_json.get("ictihat_referanslari", []),
        "strateji_onerisi":     sonuc_json.get("strateji_onerisi", ""),
        "genel_degerlendirme":  sonuc_json.get("genel_degerlendirme", ""),
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/api/kazanma/analiz", status_code=202)
async def kazanma_analiz_baslat(
    girdi: KazanmaAnalizGirdi,
    kullanici: str = Depends(_auth()),
):
    """
    Kazanma olasılığı analizini başlatır (ARQ pipeline).
    Döner: {job_id} — poll /api/kazanma/sonuc/{job_id}
    """
    job_id = str(uuid.uuid4())

    dava_ozeti = _kvkk.anonimize(girdi.dava_ozeti)
    deliller   = _kvkk.anonimize(girdi.deliller) if girdi.deliller else ""
    ek_bilgi   = _kvkk.anonimize(girdi.ek_bilgi) if girdi.ek_bilgi else ""

    prompt_parcalari = [f"Dava Özeti:\n{dava_ozeti}"]
    if girdi.dava_turu:
        prompt_parcalari.append(f"Dava Türü: {girdi.dava_turu}")
    if deliller:
        prompt_parcalari.append(f"Mevcut Deliller:\n{deliller}")
    if ek_bilgi:
        prompt_parcalari.append(f"Ek Bilgi:\n{ek_bilgi}")

    prompt = "\n\n".join(prompt_parcalari)

    r = _redis()
    from arq.jobs import EnqueueJob
    from tasks.pipeline_tasks import run_pipeline_task
    await r.enqueue_job(
        "run_pipeline_task",
        job_id=job_id,
        task_type="kazanma",
        prompt=prompt,
        context="",
        user_id=kullanici,
        output_format="json",
    )

    return {"job_id": job_id, "durum": "kuyrukta"}


@router.get("/api/kazanma/sonuc/{job_id}")
async def kazanma_sonuc_getir(
    job_id: str,
    kullanici: str = Depends(_auth()),
):
    """Pipeline sonucunu döner. Tamamlandıysa DB'ye tahmin kaydeder."""
    import kazanma_db as _kdb

    r = _redis()
    veri = await r.hgetall(f"pipe:{job_id}")

    if not veri:
        raise HTTPException(404, "İş bulunamadı.")

    durum = veri.get("durum", "bilinmiyor")

    if durum != "tamamlandi":
        adimlar = await r.lrange(f"pipe:{job_id}:adimlar", 0, -1)
        return {"durum": durum, "adimlar": adimlar, "hata": veri.get("hata", "")}

    # Sonuç var — JSON parse et
    sonuc_ham = veri.get("sonuc", "{}")
    try:
        sonuc_json = json.loads(_json_temizle(sonuc_ham))
    except Exception:
        # Tam JSON parse başarısızsa ham metni döndür
        return {"durum": "tamamlandi", "sonuc_ham": sonuc_ham, "parse_hatasi": True}

    analiz = _json_dogrula(sonuc_json)

    # Dava özetini Redis'ten yeniden çekemeyiz — job_id'nin meta'sında yok.
    # Kaydetmek için /api/kazanma/kaydet endpoint kullanılabilir ya da ilk analiz sırasında meta saklanabilir.
    # Basit çözüm: sonuç ilk kez çekildiğinde DB'ye kaydet (idempotent UUID kullanarak).
    _kdb.init_db()
    mevcut = _kdb.tahmin_getir(job_id)
    if mevcut is None:
        _kdb.tahmin_kaydet(
            kullanici=kullanici,
            dava_ozeti=veri.get("prompt_preview", "")[:500] or "(dava özeti)",
            dava_turu="",
            **analiz,
        )
        # job_id'yi DB primary key olarak kullanamıyoruz (UUID farklı)
        # tahmin_kaydet yeni UUID üretir — job_id eşleşmez
        # Basit çözüm: job_id'yi Redis'e ilk analiz sırasında de meta olarak kaydet
        # Şimdilik sonuç payload olarak dönelim, DB kaydı /kaydet endpoint'iyle yapılır

    return {
        "durum": "tamamlandi",
        "job_id": job_id,
        "analiz": analiz,
        "duration_total": veri.get("duration_total", ""),
    }


@router.post("/api/kazanma/kaydet")
async def kazanma_kaydet(
    girdi: dict,
    kullanici: str = Depends(_auth()),
):
    """
    Frontend analizden memnun kaldıysa DB'ye tahmin kaydeder.
    Body: {dava_ozeti, dava_turu, analiz: {...}}
    """
    import kazanma_db as _kdb
    _kdb.init_db()

    analiz = girdi.get("analiz", {})
    validated = _json_dogrula(analiz)

    tahmin = _kdb.tahmin_kaydet(
        kullanici=kullanici,
        dava_ozeti=girdi.get("dava_ozeti", "")[:500],
        dava_turu=girdi.get("dava_turu", ""),
        **validated,
    )
    return tahmin


@router.get("/api/kazanma/gecmis")
def kazanma_gecmis(
    kullanici: str = Depends(_auth()),
):
    """Kullanıcının son 20 kazanma tahminini döner."""
    import kazanma_db as _kdb
    _kdb.init_db()
    return _kdb.tahmin_listele(kullanici)


@router.patch("/api/kazanma/{tahmin_id}/gercek-sonuc")
def gercek_sonuc_gir(
    tahmin_id: str,
    girdi: GercekSonucGirdi,
    kullanici: str = Depends(_auth()),
):
    """Dava sonuçlandığında gerçek sonucu kaydeder; model doğruluğunu hesaplar."""
    import kazanma_db as _kdb
    _kdb.init_db()

    gecerli = {"kazandi", "kaybetti", "uzlasma", "bekliyor"}
    if girdi.gercek_sonuc not in gecerli:
        raise HTTPException(400, f"Geçersiz sonuç. Seçenekler: {gecerli}")

    guncellendi = _kdb.gercek_sonuc_kaydet(tahmin_id, kullanici, girdi.gercek_sonuc)
    if not guncellendi:
        raise HTTPException(404, "Tahmin bulunamadı.")
    return guncellendi


@router.get("/api/kazanma/dogruluk")
def kazanma_dogruluk(
    kullanici: str = Depends(_auth()),
):
    """Son 20 tahmin için model doğruluk istatistiği döner."""
    import kazanma_db as _kdb
    _kdb.init_db()
    return _kdb.dogruluk_istatistigi(kullanici)
