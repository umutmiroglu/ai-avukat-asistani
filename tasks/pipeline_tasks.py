"""
tasks/pipeline_tasks.py — Yeni özellikler için ARQ async pipeline task şablonu.

Her yeni modül (risk skoru, çelişki tespiti, adversarial simülatör vb.)
aynı run_pipeline_task() fonksiyonunu kullanır; task_type ile ayrışır.

ARQ flow:
    1. FastAPI endpoint → arq_pool.enqueue_job("run_pipeline_task", ...) → job_id döner
    2. ARQ worker bu fonksiyonu çalıştırır
    3. Her adımda Redis list'e ilerleme mesajı yazar
    4. Sonuç Redis hash'e kaydedilir
    5. Frontend SSE ile pipe:{job_id}:adimlar listesini dinler

Redis key yapısı:
    pipe:{job_id}           → hash  (durum, sonuc, reasoning, task_type, meta)
    pipe:{job_id}:adimlar   → list  (SSE ilerleme mesajları)
"""

import json
import logging
import sys
from datetime import datetime, timezone

sys.path.insert(0, ".")
from config import JOB_TTL_BASARILI, JOB_TTL_HATA  # noqa: E402
from services.pipeline_service import reasoning_pipeline  # noqa: E402

logger = logging.getLogger(__name__)

# Görev tipi → Türkçe açıklama (SSE mesajları için)
_GOREV_ACIKLAMALARI: dict[str, tuple[str, str, str]] = {
    #  task_type         başlangıç mesajı                   bitti mesajı
    "analiz":         ("Hukuki analiz yapılıyor...",        "Analiz tamamlandı."),
    "risk":           ("Risk analizi yapılıyor...",         "Risk raporu hazır."),
    "simulasyon":     ("Dava simülasyonu yürütülüyor...",         "Simülasyon tamamlandı."),
    "sozlesme_risk":  ("Sözleşme maddeleri inceleniyor...", "Sözleşme analizi hazır."),
    "celiski":        ("Belgeler karşılaştırılıyor...",     "Çelişki raporu hazır."),
    "adversarial":         ("Karşı taraf argümanları üretiliyor...", "Simülasyon analizi tamamlandı."),
    "arabuluculuk_koc":    ("BATNA/ZOPA hesaplanıyor...",          "Müzakere analizi hazır."),
    "arabuluculuk_simule": ("Karşı taraf tepkisi simüle ediliyor...", "Simülasyon tamamlandı."),
    "skill":               ("Skill çalıştırılıyor...",             "Skill tamamlandı."),
    "kazanma":             ("Dava analizi yapılıyor...",           "Kazanma analizi hazır."),
    "computable_law":      ("Karar ağacı çıkarılıyor...",         "Karar ağacı hazır."),
    "buro_zeka":           ("Büro verileri analiz ediliyor...",    "Büro analizi hazır."),
    "uyap_durusma":        ("Duruşma hazırlık raporu üretiliyor...", "Duruşma brifing hazır."),
    "uyap_karar":          ("Karar analiz ediliyor...",            "Karar analizi hazır."),
    "dava_dna":            ("Belge DNA'sı çıkarılıyor...",         "Dava DNA haritası hazır."),
}


async def run_pipeline_task(
    ctx,
    job_id: str,
    task_type: str,
    prompt: str,
    context: str = "",
    user_id: str = "",
    output_format: str = "markdown",
) -> None:
    """
    ARQ tarafından çağrılır. pipeline_service.reasoning_pipeline()'ı
    async olarak çalıştırır; ilerlemeyi Redis'e yazar.

    Args:
        ctx:           ARQ context (ctx["redis"] → async Redis bağlantısı)
        job_id:        Benzersiz iş kimliği (UUID)
        task_type:     "analiz" | "risk" | "simulasyon"
        prompt:        Analiz edilecek metin / soru
        context:       Ek bağlam (dava bilgileri, sözleşme özeti vb.)
        user_id:       Kullanıcı adı (loglama + ileride PostgreSQL için)
        output_format: "markdown" | "prose" | "json"
    """
    r = ctx["redis"]
    baslangic, bitis_mesaj = _GOREV_ACIKLAMALARI.get(
        task_type, ("İşlem başlatılıyor...", "Tamamlandı.")
    )

    async def adim_ekle(mesaj: str) -> None:
        await r.rpush(f"pipe:{job_id}:adimlar", mesaj)

    # Durumu "işleniyor" olarak işaretle
    await r.hset(
        f"pipe:{job_id}",
        mapping={
            "durum": "isleniyor",
            "task_type": task_type,
            "kullanici": user_id,
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "sonuc": "",
            "reasoning": "",
            "hata": "",
        },
    )
    await r.expire(f"pipe:{job_id}", JOB_TTL_HATA)  # işlenirken bile hata TTL — iptal/çöküş durumu

    try:
        await adim_ekle(baslangic)

        await adim_ekle(f"Model yükleniyor... ({task_type})")

        result = await reasoning_pipeline(
            prompt=prompt,
            context=context,
            task_type=task_type,
            output_format=output_format,
        )

        await adim_ekle(bitis_mesaj)

        await r.hset(
            f"pipe:{job_id}",
            mapping={
                "durum":        "tamamlandi",
                "sonuc":        result["output"],
                "reasoning":    result.get("reasoning", ""),
                "model":        result.get("model", ""),
                "duration_r1":  str(round(result.get("duration_r1", 0), 1)),
                "duration_sonnet": str(round(result.get("duration_sonnet", 0), 1)),
                "duration_total":  str(round(result.get("duration_total", 0), 1)),
                "bitis":        datetime.now(timezone.utc).isoformat(),
                "hata":         "",
            },
        )
        await r.expire(f"pipe:{job_id}", JOB_TTL_BASARILI)
        await r.expire(f"pipe:{job_id}:adimlar", JOB_TTL_BASARILI)

        logger.info(
            "run_pipeline_task tamamlandi — job_id=%s, task=%s, sure=%.1fs",
            job_id,
            task_type,
            result.get("duration_total", 0),
        )

    except Exception as exc:
        logger.exception(
            "run_pipeline_task basarisiz — job_id=%s, task=%s: %s",
            job_id, task_type, exc,
        )
        await adim_ekle(f"Hata: {exc}")
        await r.hset(
            f"pipe:{job_id}",
            mapping={
                "durum": "hata",
                "hata":  str(exc),
                "bitis": datetime.now(timezone.utc).isoformat(),
                "sonuc": "",
            },
        )
        await r.expire(f"pipe:{job_id}", JOB_TTL_HATA)
        await r.expire(f"pipe:{job_id}:adimlar", JOB_TTL_HATA)
