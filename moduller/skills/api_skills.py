"""
moduller/skills/api_skills.py — A3: Skills / Beceri Sistemi

Endpoints:
    POST   /api/skills                      → Yeni skill oluştur
    GET    /api/skills                      → Skill listesi
    GET    /api/skills/{skill_id}           → Tek skill getir
    PUT    /api/skills/{skill_id}           → Skill güncelle
    DELETE /api/skills/{skill_id}           → Skill sil (soft)
    POST   /api/skills/{skill_id}/calistir  → Skill çalıştır
    GET    /api/skills/calistir/{job_id}    → Çalıştırma durumu
    POST   /api/skills/hazir-yukle          → Hazır kütüphaneyi yükle

Skill tipleri:
    "prompt"   → R1→Sonnet pipeline (async ARQ)
    "template" → Parametre ikamesi, sync dönüş
    "kural"    → Sabit metin, sync dönüş
"""

import logging
import re
import uuid
from typing import Optional

import kvkk as _kvkk
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()


def _auth():
    from auth import require_auth
    return require_auth


# ---------------------------------------------------------------------------
# Pydantic modeller
# ---------------------------------------------------------------------------

class SkillOlusturGirdi(BaseModel):
    ad: str = Field(..., min_length=2, max_length=100, description="Skill adı")
    aciklama: str = Field(default="", max_length=500)
    tip: str = Field(default="prompt", description="prompt | template | kural")
    prompt_sablonu: str = Field(
        ..., min_length=5, description="AI prompt şablonu veya metin. {param} ile parametreli olabilir."
    )
    parametreler: list[str] = Field(
        default_factory=list, description="Prompt'taki {parametre} adları listesi"
    )


class SkillGuncelleGirdi(BaseModel):
    ad: Optional[str] = Field(default=None, min_length=2, max_length=100)
    aciklama: Optional[str] = Field(default=None, max_length=500)
    tip: Optional[str] = None
    prompt_sablonu: Optional[str] = Field(default=None, min_length=5)
    parametreler: Optional[list[str]] = None


class CalistirGirdi(BaseModel):
    parametreler: dict[str, str] = Field(
        default_factory=dict,
        description="Prompt şablonundaki {parametre} → değer eşlemeleri",
    )


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------

def _parametre_doldur(sablon: str, parametreler: dict[str, str]) -> str:
    """Prompt şablonundaki {parametre} yer tutucularını değerlerle doldurur."""
    sonuc = sablon
    for k, v in parametreler.items():
        sonuc = sonuc.replace(f"{{{k}}}", v)
    return sonuc


def _eksik_parametreler(sablon: str, verilen: dict[str, str]) -> list[str]:
    """Şablonda tanımlı ama değeri verilmemiş parametreleri döndürür."""
    tanimli = set(re.findall(r"\{(\w+)\}", sablon))
    return [p for p in tanimli if p not in verilen]


# ---------------------------------------------------------------------------
# Endpoints — CRUD
# ---------------------------------------------------------------------------

@router.post("/api/skills", status_code=201)
async def skill_olustur(girdi: SkillOlusturGirdi, kullanici: str = Depends(_auth())):
    """Yeni skill oluşturur."""
    if girdi.tip not in ("prompt", "template", "kural"):
        raise HTTPException(status_code=400, detail="Geçersiz tip. prompt | template | kural olmalı.")
    from moduller.skills import skills_db
    skill = skills_db.skill_olustur(
        kullanici=kullanici,
        ad=girdi.ad,
        aciklama=girdi.aciklama,
        tip=girdi.tip,
        prompt_sablonu=girdi.prompt_sablonu,
        parametreler=girdi.parametreler,
    )
    logger.info("Skill olusturuldu: kullanici=%s ad=%s tip=%s", kullanici, girdi.ad, girdi.tip)
    return skill


@router.get("/api/skills")
async def skill_listele(kullanici: str = Depends(_auth())):
    """Kullanıcının tüm aktif skill'lerini döndürür."""
    from moduller.skills import skills_db
    return skills_db.skill_listele(kullanici)


@router.get("/api/skills/calistir/{job_id}")
async def skill_calistir_durum(job_id: str, request: Request, kullanici: str = Depends(_auth())):
    """Skill çalıştırma durumunu döndürür (pipeline sonucu)."""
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
        yanit["output"] = veri.get("sonuc", "")
    return yanit


@router.get("/api/skills/{skill_id}")
async def skill_getir(skill_id: int, kullanici: str = Depends(_auth())):
    """Tek skill getirir."""
    from moduller.skills import skills_db
    skill = skills_db.skill_getir(skill_id, kullanici)
    if not skill:
        raise HTTPException(status_code=404, detail="Beceri bulunamadı.")
    return skill


@router.put("/api/skills/{skill_id}")
async def skill_guncelle(
    skill_id: int,
    girdi: SkillGuncelleGirdi,
    kullanici: str = Depends(_auth()),
):
    """Skill günceller."""
    from moduller.skills import skills_db
    if girdi.tip and girdi.tip not in ("prompt", "template", "kural"):
        raise HTTPException(status_code=400, detail="Geçersiz tip.")
    skill = skills_db.skill_guncelle(
        skill_id=skill_id,
        kullanici=kullanici,
        ad=girdi.ad,
        aciklama=girdi.aciklama,
        tip=girdi.tip,
        prompt_sablonu=girdi.prompt_sablonu,
        parametreler=girdi.parametreler,
    )
    if not skill:
        raise HTTPException(status_code=404, detail="Beceri bulunamadı.")
    return skill


@router.delete("/api/skills/{skill_id}", status_code=204)
async def skill_sil(skill_id: int, kullanici: str = Depends(_auth())):
    """Skill'i siler (soft delete)."""
    from moduller.skills import skills_db
    silindi = skills_db.skill_sil(skill_id, kullanici)
    if not silindi:
        raise HTTPException(status_code=404, detail="Beceri bulunamadı.")


# ---------------------------------------------------------------------------
# Endpoint — Çalıştır
# ---------------------------------------------------------------------------

@router.post("/api/skills/{skill_id}/calistir")
async def skill_calistir(
    skill_id: int,
    girdi: CalistirGirdi,
    request: Request,
    kullanici: str = Depends(_auth()),
):
    """
    Skill çalıştırır.

    - "template" ve "kural" tipleri: parametre ikamesi yapıp anında döner.
    - "prompt" tipi: ARQ kuyruğuna ekler, job_id döner.
      Durum: GET /api/skills/calistir/{job_id}
    """
    from moduller.skills import skills_db
    skill = skills_db.skill_getir(skill_id, kullanici)
    if not skill:
        raise HTTPException(status_code=404, detail="Beceri bulunamadı.")

    # Eksik parametreleri kontrol et
    eksik = _eksik_parametreler(skill["prompt_sablonu"], girdi.parametreler)
    if eksik:
        raise HTTPException(
            status_code=422,
            detail=f"Eksik parametreler: {', '.join(eksik)}",
        )

    # Prompt'u doldur
    dolu_prompt = _parametre_doldur(skill["prompt_sablonu"], girdi.parametreler)

    # Kullanım sayacını güncelle
    skills_db.kullanim_guncelle(skill_id)

    # Template ve kural: sync dönüş
    if skill["tip"] in ("template", "kural"):
        logger.info("Skill sync calistirildi: id=%d tip=%s", skill_id, skill["tip"])
        return {"tip": skill["tip"], "output": dolu_prompt}

    # Prompt tipi: pipeline via ARQ
    arq = getattr(request.app.state, "arq", None)
    if arq is None:
        raise HTTPException(status_code=503, detail="İş kuyruğu hazır değil.")

    job_id = str(uuid.uuid4())
    await arq.enqueue_job(
        "run_pipeline_task",
        job_id=job_id,
        task_type="skill",
        prompt=_kvkk.anonimize(dolu_prompt),
        context="",
        user_id=kullanici,
        output_format="markdown",
    )

    logger.info("Skill pipeline kuyruğa alındı: id=%d job_id=%s", skill_id, job_id)
    return {"tip": "prompt", "job_id": job_id}


# ---------------------------------------------------------------------------
# Endpoint — Hazır kütüphane
# ---------------------------------------------------------------------------

@router.post("/api/skills/hazir-yukle", status_code=201)
async def hazir_skilllar_yukle(kullanici: str = Depends(_auth())):
    """Kullanıcının skill listesi boşsa hazır şablonları yükler."""
    from moduller.skills import skills_db
    yuklendi = skills_db.hazir_skilllar_yukle(kullanici)
    if yuklendi == 0:
        return {"mesaj": "Hazır skill'ler zaten yüklü.", "yuklendi": 0}
    return {"mesaj": f"{yuklendi} hazır skill yüklendi.", "yuklendi": yuklendi}
