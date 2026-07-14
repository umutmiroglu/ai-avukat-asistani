"""
moduller/adversarial/api_adversarial.py — B2: Adversarial Dava Simülatörü

Endpoints:
    POST /api/adversarial/baslat          → Yeni simülasyon başlat, ARQ job kuyruğa al
    GET  /api/adversarial/durum/{job_id}  → İş durumu + analiz sonuçları
    POST /api/adversarial/yeni-arguman    → Mevcut oturuma yeni argüman ekle, yeniden analiz
    GET  /api/adversarial/rapor/{job_id}  → Hazırlık raporu (PDF formatı için ham JSON)

Pipeline: task_type="adversarial" → R1 karşı itirazlar JSON → Sonnet Türkçe brifing

Oturum yönetimi: Redis'te oturum geçmişi saklanır (adv_oturum:{session_id})
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional

import kvkk as _kvkk
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()

_OTURUM_TTL = 86400      # 24 saat — oturum geçmişi
_SONUC_TTL  = 86400 * 7  # 7 gün — analiz sonucu


# ---------------------------------------------------------------------------
# Pydantic modeller
# ---------------------------------------------------------------------------

class BaslatGirdi(BaseModel):
    dava_ozeti: str = Field(..., min_length=20, description="Davanın kısa özeti")
    argumanlar: str = Field(..., min_length=10, description="Avukatın mevcut argümanları")
    mod: str = Field(
        default="karsi_taraf",
        description="karsi_taraf | hakim | savci",
    )
    dava_turu: Optional[str] = Field(default="", description="Kira, iş, tazminat vb.")


class YeniArgumanGirdi(BaseModel):
    session_id: str
    yeni_arguman: str = Field(..., min_length=5)


# ---------------------------------------------------------------------------
# Yardımcı: Prompt oluştur
# ---------------------------------------------------------------------------

def _prompt_olustur(girdi: BaslatGirdi) -> tuple[str, str]:
    """Dava özetini ve argümanları birleştirerek pipeline prompt'u oluşturur."""
    mod_aciklamasi = {
        "karsi_taraf": "KARŞI TARAF AVUKATI — davacı/davalı karşı pozisyonunu oyna",
        "hakim":       "TARAFSIZ HAKİM — argümanları nesnel değerlendir",
        "savci":       "SAVCI — suçlama perspektifinden değerlendir (ceza davaları)",
    }.get(girdi.mod, "KARŞI TARAF AVUKATI")

    prompt = (
        f"=== DAVA ÖZETİ ===\n{girdi.dava_ozeti}\n\n"
        f"=== AVUKATIN ARGÜMANLARI ===\n{girdi.argumanlar}"
    )
    if girdi.dava_turu:
        prompt += f"\n\n=== DAVA TÜRÜ ===\n{girdi.dava_turu}"

    context = (
        f"Rol: {mod_aciklamasi}\n"
        "Yukarıdaki argümanlara karşı en güçlü itirazları üret. "
        "Hukuki dayanak ve Yargıtay içtihadı kullan. "
        "SADECE JSON çıktı ver."
    )
    return prompt, context


def _json_temizle(ham: str) -> dict:
    """Model çıktısındaki ``` bloklarını temizleyip JSON parse eder."""
    temiz = ham.strip()
    if temiz.startswith("```"):
        satirlar = temiz.split("\n")
        ic = "\n".join(
            satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:]
        )
        temiz = ic.strip()
    return json.loads(temiz)


# ---------------------------------------------------------------------------
# Endpoint 1 — Simülasyon başlat
# ---------------------------------------------------------------------------

@router.post("/api/adversarial/baslat")
async def adversarial_baslat(request: Request, girdi: BaslatGirdi):
    """
    Yeni adversarial simülasyon başlatır.
    ARQ kuyruğuna task_type="adversarial" ile job ekler.
    Dönüş: {job_id, session_id, mod}
    """
    arq = getattr(request.app.state, "arq", None)
    redis = getattr(request.app.state, "redis", None)

    if arq is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu hazır değil.")

    job_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    girdi.dava_ozeti = _kvkk.anonimize(girdi.dava_ozeti)
    girdi.argumanlar = _kvkk.anonimize(girdi.argumanlar)
    prompt, context = _prompt_olustur(girdi)

    # Oturum meta verisini Redis'e yaz
    if redis:
        oturum_meta = {
            "session_id": session_id,
            "mod": girdi.mod,
            "dava_turu": girdi.dava_turu or "",
            "dava_ozeti": girdi.dava_ozeti[:500],
            "argumanlar_listesi": json.dumps([girdi.argumanlar]),
            "job_id_listesi": json.dumps([job_id]),
            "olusturma": datetime.now(timezone.utc).isoformat(),
        }
        await redis.hset(f"adv_oturum:{session_id}", mapping=oturum_meta)
        await redis.expire(f"adv_oturum:{session_id}", _OTURUM_TTL)

    await arq.enqueue_job(
        "run_pipeline_task",
        job_id=job_id,
        task_type="adversarial",
        prompt=prompt,
        context=context,
        output_format="json",
    )

    logger.info("adversarial_baslat — job_id=%s, session=%s, mod=%s", job_id, session_id, girdi.mod)
    return {"job_id": job_id, "session_id": session_id, "mod": girdi.mod}


# ---------------------------------------------------------------------------
# Endpoint 2 — Durum sorgula
# ---------------------------------------------------------------------------

@router.get("/api/adversarial/durum/{job_id}")
async def adversarial_durum(job_id: str, request: Request):
    """
    İş durumunu ve adversarial analiz sonuçlarını döndürür.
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
# Endpoint 3 — Çok turlu: yeni argüman ekle
# ---------------------------------------------------------------------------

@router.post("/api/adversarial/yeni-arguman")
async def adversarial_yeni_arguman(request: Request, girdi: YeniArgumanGirdi):
    """
    Mevcut oturuma yeni bir avukat argümanı ekler ve yeniden analiz başlatır.
    Önceki argümanlar bağlam olarak taşınır.
    Dönüş: {job_id, session_id, tur_no}
    """
    arq = getattr(request.app.state, "arq", None)
    redis = getattr(request.app.state, "redis", None)

    if arq is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu hazır değil.")

    if redis is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu bağlantısı kurulamadı.")

    oturum_key = f"adv_oturum:{girdi.session_id}"
    oturum = await redis.hgetall(oturum_key)
    if not oturum:
        raise HTTPException(status_code=404, detail="Oturum bulunamadı veya süresi doldu.")

    # Önceki argümanları çek ve yenisini ekle
    argumanlar_listesi: list = json.loads(oturum.get("argumanlar_listesi", "[]"))
    argumanlar_listesi.append(_kvkk.anonimize(girdi.yeni_arguman))
    tur_no = len(argumanlar_listesi)

    mod = oturum.get("mod", "karsi_taraf")
    dava_ozeti = oturum.get("dava_ozeti", "")
    dava_turu = oturum.get("dava_turu", "")

    # Tüm argüman geçmişini birleştir
    birlesik_argumanlar = "\n\n---\n\n".join(
        f"TUR {i+1}: {arg}" for i, arg in enumerate(argumanlar_listesi)
    )

    baslat_girdi = BaslatGirdi(
        dava_ozeti=dava_ozeti,
        argumanlar=birlesik_argumanlar,
        mod=mod,
        dava_turu=dava_turu,
    )
    prompt, context = _prompt_olustur(baslat_girdi)

    job_id = str(uuid.uuid4())
    job_id_listesi: list = json.loads(oturum.get("job_id_listesi", "[]"))
    job_id_listesi.append(job_id)

    await redis.hset(oturum_key, mapping={
        "argumanlar_listesi": json.dumps(argumanlar_listesi),
        "job_id_listesi": json.dumps(job_id_listesi),
    })
    await redis.expire(oturum_key, _OTURUM_TTL)

    await arq.enqueue_job(
        "run_pipeline_task",
        job_id=job_id,
        task_type="adversarial",
        prompt=prompt,
        context=context,
        output_format="json",
    )

    logger.info("adversarial_yeni_arguman — job_id=%s, session=%s, tur=%d", job_id, girdi.session_id, tur_no)
    return {"job_id": job_id, "session_id": girdi.session_id, "tur_no": tur_no}


# ---------------------------------------------------------------------------
# Endpoint 4 — Oturum geçmişi
# ---------------------------------------------------------------------------

@router.get("/api/adversarial/oturum/{session_id}")
async def adversarial_oturum(session_id: str, request: Request):
    """
    Oturum meta verisini ve tüm job_id'lerini döndürür.
    Frontend bunu kullanarak önceki analiz sonuçlarını getirebilir.
    """
    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu bağlantısı kurulamadı.")

    oturum = await redis.hgetall(f"adv_oturum:{session_id}")
    if not oturum:
        raise HTTPException(status_code=404, detail="Oturum bulunamadı.")

    return {
        "session_id": session_id,
        "mod": oturum.get("mod", ""),
        "dava_turu": oturum.get("dava_turu", ""),
        "tur_sayisi": len(json.loads(oturum.get("argumanlar_listesi", "[]"))),
        "job_id_listesi": json.loads(oturum.get("job_id_listesi", "[]")),
        "olusturma": oturum.get("olusturma", ""),
    }
