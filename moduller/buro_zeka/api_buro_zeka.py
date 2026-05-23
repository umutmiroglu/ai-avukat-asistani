"""
moduller/buro_zeka/api_buro_zeka.py — B10: Büro Zeka Paneli

Endpoints:
  GET  /api/buro-zeka/ozet           → finans + kazanma özet metrikleri
  GET  /api/buro-zeka/aktivite        → son 30 gün job aktivitesi (job_history)
  POST /api/buro-zeka/ai-insight      → ARQ: AI koç analizi başlat, job_id döner
  GET  /api/buro-zeka/ai-insight/{job_id} → AI koç analizi sonucu
  GET  /api/buro-zeka/son-insight     → Redis'teki son tamamlanan insight (önbellek)

Veri kaynakları:
  - finans_db.rapor_ozet()       → gelir/gider/müvekkil
  - kazanma_db.dogruluk_istatistigi() → model doğruluğu
  - skills_db.skill_listele()    → skill kullanım sayıları
  - job_history (PostgreSQL)     → aktivite sayacı (psycopg2 varsa)
"""

import json
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

router = APIRouter()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lazy importlar
# ---------------------------------------------------------------------------

def _auth():
    from app import require_auth
    return require_auth


def _arq():
    from app import app as _app
    return _app.state.arq


# ---------------------------------------------------------------------------
# Yardımcı — veri toplama
# ---------------------------------------------------------------------------

def _finans_ozet(kullanici: str) -> dict:
    try:
        from moduller.finans import finans_db as _fdb
        _fdb.init_db()
        return _fdb.rapor_ozet(kullanici)
    except Exception as e:
        logger.warning("finans_db hatası: %s", e)
        return {}


def _kazanma_ozet(kullanici: str) -> dict:
    try:
        from moduller.kazanma import kazanma_db as _kdb
        _kdb.init_db()
        return _kdb.dogruluk_istatistigi(kullanici)
    except Exception as e:
        logger.warning("kazanma_db hatası: %s", e)
        return {"toplam": 0, "dogru": 0, "oran": 0.0}


def _skills_populer(kullanici: str) -> list:
    """En çok kullanılan 5 skill."""
    try:
        from moduller.skills import skills_db as _sdb
        _sdb.init_db()
        liste = _sdb.skill_listele(kullanici)
        return sorted(liste, key=lambda s: s.get("kullanim_sayisi", 0), reverse=True)[:5]
    except Exception as e:
        logger.warning("skills_db hatası: %s", e)
        return []


def _job_aktivitesi(kullanici: str) -> dict:
    """Son 30 gün job sayısı (PostgreSQL job_history). psycopg2 yoksa 0 döner."""
    try:
        import db as _db
        with _db._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT COUNT(*) AS toplam
                    FROM job_history jh
                    JOIN users u ON u.id = jh.user_id
                    WHERE u.username = %s
                      AND jh.created_at >= NOW() - INTERVAL '30 days'
                    """,
                    (kullanici,),
                )
                row = cur.fetchone()
                toplam = row["toplam"] if row else 0
        return {"son_30_gun_job": toplam}
    except Exception as e:
        logger.warning("job_history hatası: %s", e)
        return {"son_30_gun_job": 0}


def _veri_topla(kullanici: str) -> dict:
    """Tüm veri kaynaklarını birleştirip tek dict döner."""
    finans  = _finans_ozet(kullanici)
    kazanma = _kazanma_ozet(kullanici)
    skills  = _skills_populer(kullanici)
    aktivite = _job_aktivitesi(kullanici)

    return {
        "finans":  finans,
        "kazanma": kazanma,
        "skills":  skills,
        "aktivite": aktivite,
    }


# ---------------------------------------------------------------------------
# AI Koç prompt
# ---------------------------------------------------------------------------

def _ai_koc_prompt(veri: dict) -> str:
    finans   = veri.get("finans",   {})
    kazanma  = veri.get("kazanma",  {})
    skills   = veri.get("skills",   [])
    aktivite = veri.get("aktivite", {})

    skill_ozet = ", ".join(
        f"{s['ad']} ({s.get('kullanim_sayisi', 0)} kez)" for s in skills
    ) or "Henüz skill kullanılmamış"

    return (
        "Bir hukuk bürosunun performans verileri:\n\n"
        f"FINANS:\n"
        f"  Toplam Dava (Fatura Edilmiş): {finans.get('toplam_dava', 0)}\n"
        f"  Toplam Ücret: {finans.get('toplam_ucret', 0):,.0f} TRY\n"
        f"  Tahsil Edilen: {finans.get('tahsil_edilen', 0):,.0f} TRY\n"
        f"  Bekleyen Alacak: {finans.get('bekleyen_alacak', 0):,.0f} TRY\n"
        f"  Müvekkil Sayısı: {finans.get('muvekkil_sayisi', 0)}\n\n"
        f"KAZANMA OLASILIK MODELİ:\n"
        f"  Toplam Tahmin: {kazanma.get('toplam', 0)}\n"
        f"  Doğru Tahmin: {kazanma.get('dogru', 0)}\n"
        f"  Doğruluk Oranı: %{kazanma.get('oran', 0)}\n\n"
        f"SKİLL KULLANIMI (Top 5): {skill_ozet}\n\n"
        f"AKTİVİTE:\n"
        f"  Son 30 Gün Yapılan AI Analizi: {aktivite.get('son_30_gun_job', 0)}\n\n"
        "Bu verileri analiz et ve büro yöneticisine haftalık brifing hazırla."
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/api/buro-zeka/ozet")
def buro_zeka_ozet(
    kullanici: str = Depends(_auth()),
):
    """Finans + kazanma + skill özet metriklerini döner."""
    veri = _veri_topla(kullanici)
    return veri


@router.get("/api/buro-zeka/aktivite")
def buro_aktivite(
    kullanici: str = Depends(_auth()),
):
    """Son 30 gün iş aktivitesi."""
    return _job_aktivitesi(kullanici)


@router.post("/api/buro-zeka/ai-insight", status_code=202)
async def ai_insight_baslat(
    kullanici: str = Depends(_auth()),
):
    """
    AI koç analizi başlatır (ARQ pipeline, task_type='buro_zeka').
    Tüm metrikleri toplayan prompt'u hazırlayıp kuyruğa ekler.
    """
    job_id = str(uuid.uuid4())
    veri   = _veri_topla(kullanici)
    prompt = _ai_koc_prompt(veri)

    r = _arq()
    await r.enqueue_job(
        "run_pipeline_task",
        job_id=job_id,
        task_type="buro_zeka",
        prompt=prompt,
        context="",
        user_id=kullanici,
        output_format="markdown",
    )

    return {"job_id": job_id, "durum": "kuyrukta"}


@router.get("/api/buro-zeka/ai-insight/{job_id}")
async def ai_insight_sonuc(
    job_id: str,
    kullanici: str = Depends(_auth()),
):
    """AI koç analizini döner; tamamlandıysa Redis'te önbelleğe alır."""
    r = _arq()
    veri = await r.hgetall(f"pipe:{job_id}")

    if not veri:
        raise HTTPException(404, "İş bulunamadı.")

    durum = veri.get("durum", "bilinmiyor")
    if durum != "tamamlandi":
        adimlar = await r.lrange(f"pipe:{job_id}:adimlar", 0, -1)
        return {"durum": durum, "adimlar": adimlar, "hata": veri.get("hata", "")}

    insight = veri.get("sonuc", "")

    # Son insight'i Redis'e kaydet (son_insight endpoint için önbellek)
    await r.set(f"buro_zeka:{kullanici}:son_insight", insight, ex=86400 * 7)

    return {
        "durum":   "tamamlandi",
        "job_id":  job_id,
        "insight": insight,
        "duration_total": veri.get("duration_total", ""),
    }


@router.get("/api/buro-zeka/son-insight")
async def son_insight(
    kullanici: str = Depends(_auth()),
):
    """Son tamamlanan AI koç analizini Redis önbelleğinden döner."""
    r = _arq()
    insight = await r.get(f"buro_zeka:{kullanici}:son_insight")
    if not insight:
        return {"insight": None, "mesaj": "Henüz AI analizi yapılmamış."}
    return {"insight": insight}
