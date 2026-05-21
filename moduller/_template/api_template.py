"""
moduller/_template/api_template.py — Yeni modül backend şablonu.

Kullanım:
    1. Bu dosyayı kopyala → moduller/{yeni_modul}/api_{modul}.py
    2. TODO'ları doldur
    3. app.py'e include_router() ekle
    4. jobs.py WorkerSettings.functions listesine ekle (pipeline gerektiriyorsa)

Şablon iki endpoint içerir:
    POST /api/{modul}          → pipeline görevi kuyruğa al (ARQ)
    GET  /api/{modul}/{job_id} → sonuç sorgula
    GET  /api/{modul}/{job_id}/events → SSE ilerleme akışı
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

# TODO: auth helper'ı import et
# from auth import require_auth, verify_token

router = APIRouter()

# TODO: Bu modülün adını ve prefix'ini belirle
MODUL_ADI = "template"          # örn: "risk", "celiski", "simulasyon"
REDIS_PREFIX = f"{MODUL_ADI}"  # Redis key prefix → {prefix}:{job_id}
TTL = 86400 * 7                 # 7 gün


# ---------------------------------------------------------------------------
# Pydantic şemaları — TODO: modüle özel alanları ekle / çıkar
# ---------------------------------------------------------------------------

class TemplateGirdi(BaseModel):
    prompt: str
    context: str = ""
    output_format: str = "markdown"
    # TODO: modüle özel alanlar ekle
    # örn: dosya_id: str = ""
    # örn: mod: str = "standart"


class TemplateSonuc(BaseModel):
    job_id: str
    durum: str          # "isleniyor" | "tamamlandi" | "hata"
    sonuc: str = ""
    hata: str = ""
    duration_total: str = ""
    bitis: str = ""


# ---------------------------------------------------------------------------
# Endpoint 1 — Görevi kuyruğa al
# ---------------------------------------------------------------------------

@router.post(f"/api/{MODUL_ADI}", status_code=202)
async def gorevi_baslat(
    girdi: TemplateGirdi,
    request: Request,
    # kullanici: str = Depends(require_auth),  # TODO: auth aktif et
):
    """
    Pipeline görevini ARQ kuyruğuna ekler, job_id döner.

    Frontend flow:
        1. Bu endpoint'e POST → job_id al
        2. /events SSE'yi dinle (ilerleme mesajları)
        3. "bitti" eventi gelince /api/{modul}/{job_id} GET → sonucu al
    """
    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    arq_pool = request.app.state.arq

    # Durumu hemen Redis'e yaz (SSE hemen bağlanabilsin)
    await r.hset(
        f"{REDIS_PREFIX}:{job_id}",
        mapping={
            "durum":     "isleniyor",
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "sonuc":     "",
            "hata":      "",
        },
    )
    await r.expire(f"{REDIS_PREFIX}:{job_id}", TTL)

    # TODO: task_type'ı modüle göre ayarla
    #   "analiz" | "risk" | "simulasyon"
    await arq_pool.enqueue_job(
        "run_pipeline_task",
        job_id,
        "analiz",           # TODO: task_type
        girdi.prompt,
        girdi.context,
        "",                 # TODO: kullanici
        girdi.output_format,
    )

    return {"job_id": job_id, "durum": "isleniyor"}


# ---------------------------------------------------------------------------
# Endpoint 2 — SSE ilerleme akışı
# ---------------------------------------------------------------------------

@router.get(f"/api/{MODUL_ADI}/{{job_id}}/events")
async def gorevi_dinle(
    job_id: str,
    request: Request,
    token: Optional[str] = None,
):
    """
    Server-Sent Events — {prefix}:{job_id}:adimlar listesini 1s aralıkla okur.
    EventSource header taşıyamaz → ?token= query param da desteklenir.
    """
    # TODO: token doğrulama aktif et
    # raw_token = token or request.headers.get("Authorization", "")[7:]
    # if not raw_token:
    #     raise HTTPException(status_code=401, detail="Yetkilendirme gerekli.")
    # verify_token(raw_token)

    import asyncio
    r = request.app.state.redis

    async def generator():
        gonderilen = 0
        while True:
            if await request.is_disconnected():
                return

            adimlar = await r.lrange(
                f"{REDIS_PREFIX}:{job_id}:adimlar", gonderilen, -1
            )
            for adim in adimlar:
                yield {"event": "adim", "data": adim}
                gonderilen += 1

            durum = await r.hget(f"{REDIS_PREFIX}:{job_id}", "durum")
            if durum is None:
                yield {"event": "hata", "data": "Görev bulunamadı"}
                return
            if durum != "isleniyor":
                yield {"event": "bitti", "data": durum}
                return

            await asyncio.sleep(1)

    return EventSourceResponse(generator())


# ---------------------------------------------------------------------------
# Endpoint 3 — Sonuç sorgula
# ---------------------------------------------------------------------------

@router.get(f"/api/{MODUL_ADI}/{{job_id}}")
async def gorevi_sorgula(
    job_id: str,
    request: Request,
    # _: str = Depends(require_auth),  # TODO: auth aktif et
):
    """Pipeline görev sonucunu döner."""
    r = request.app.state.redis
    data = await r.hgetall(f"{REDIS_PREFIX}:{job_id}")
    if not data:
        return {"hata": "Görev bulunamadı.", "job_id": job_id}

    return TemplateSonuc(
        job_id=job_id,
        durum=data.get("durum", ""),
        sonuc=data.get("sonuc", ""),
        hata=data.get("hata", ""),
        duration_total=data.get("duration_total", ""),
        bitis=data.get("bitis", ""),
    )
