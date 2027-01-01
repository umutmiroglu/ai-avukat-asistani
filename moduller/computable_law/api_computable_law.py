"""
moduller/computable_law/api_computable_law.py — B1: Computable Law Stüdyosu

Endpoints:
  POST /api/computable-law/madde-analiz          → pipeline başlat, job_id döner
  GET  /api/computable-law/sonuc/{job_id}        → pipeline sonucu + ağacı DB'ye kaydet
  GET  /api/computable-law/agaclar               → kullanıcının karar ağaçları
  GET  /api/computable-law/agac/{agac_id}        → tek ağaç (dugumler + sonuclar dahil)
  POST /api/computable-law/dava-degerlendir      → davayı ağaçtan geçir (saf Python, LLM yok)
  DELETE /api/computable-law/agac/{agac_id}      → ağacı sil
"""

import json
import re
import uuid

import yaml
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

router = APIRouter()


# ---------------------------------------------------------------------------
# Lazy import — çevrimsel import önlemi
# ---------------------------------------------------------------------------

def _auth():
    from app import require_auth
    return require_auth


def _redis():
    from app import app as _app
    return _app.state.redis


# ---------------------------------------------------------------------------
# Pydantic modeller
# ---------------------------------------------------------------------------

class MaddeAnalizGirdi(BaseModel):
    madde_metni: str = Field(..., min_length=20, description="Kanun maddesi tam metni")
    kanun: str       = Field(default="", description="TBK / HMK / TTK vb.")
    madde_no: str    = Field(default="", description="Madde numarası (örn. 27, 347/1)")
    ad: str          = Field(default="", description="Avukatın verdiği isim")


class DavaDegerlendirGirdi(BaseModel):
    agac_id: str
    cevaplar: dict = Field(
        default={},
        description="Düğüm id → 'evet' | 'hayir' eşlemesi. "
                    "Boş bırakılırsa ilk düğüm döner.",
    )


# ---------------------------------------------------------------------------
# Yardımcı — JSON temizle + doğrula
# ---------------------------------------------------------------------------

def _json_temizle(metin: str) -> str:
    metin = metin.strip()
    if metin.startswith("```"):
        satirlar = metin.split("\n")
        bitis = len(satirlar) - 1 if satirlar[-1].strip().startswith("```") else len(satirlar)
        metin = "\n".join(satirlar[1:bitis])
    return metin.strip()


def _agac_dogrula(raw: dict) -> dict:
    """Pipeline çıktısından ağaç alanlarını çıkarır; eksikleri varsayılanla doldurur."""
    return {
        "kanun":    raw.get("kanun", ""),
        "madde":    str(raw.get("madde", "")),
        "ad":       raw.get("ad", ""),
        "dugumler": raw.get("dugumler", []),
        "sonuclar": raw.get("sonuclar", []),
    }


def _dava_gec(dugumler: list, sonuclar: list, cevaplar: dict) -> dict:
    """
    Verilen evet/hayır cevaplarıyla ağaçtan geçer.
    Cevap eksikse o düğümde durur (bir sonraki soruyu döner).

    Dönüş:
      { "gecilen_yol": [...], "mevcut_dugum": {...} | None,
        "sonuc": {...} | None, "tamamlandi": bool }
    """
    dugum_map  = {d["id"]: d for d in dugumler}
    sonuc_map  = {s["id"]: s for s in sonuclar}

    mevcut_id  = "D1"
    gecilen    = []

    for _ in range(50):  # sonsuz döngü koruması
        # Sonuç düğümü mü?
        if mevcut_id in sonuc_map:
            return {
                "gecilen_yol":   gecilen,
                "mevcut_dugum":  None,
                "sonuc":         sonuc_map[mevcut_id],
                "tamamlandi":    True,
            }

        dugum = dugum_map.get(mevcut_id)
        if dugum is None:
            break

        if mevcut_id not in cevaplar:
            # Cevap yok — bu düğümde dur
            return {
                "gecilen_yol":  gecilen,
                "mevcut_dugum": dugum,
                "sonuc":        None,
                "tamamlandi":   False,
            }

        raw = cevaplar[mevcut_id]
        cevap = raw.strip().lower() if isinstance(raw, str) else ""
        if cevap == "hayır":
            cevap = "hayir"
        if cevap not in ("evet", "hayir"):
            # A missing or invalid fact cannot establish a negative answer.
            return {
                "gecilen_yol": gecilen,
                "mevcut_dugum": dugum,
                "sonuc": None,
                "tamamlandi": False,
                "hata": "invalid_answer",
            }
        gecilen.append({"dugum_id": mevcut_id, "soru": dugum["soru"], "cevap": cevap})

        if cevap == "evet":
            mevcut_id = dugum.get("evet", "")
        else:
            mevcut_id = dugum.get("hayir", "")

        if not mevcut_id:
            break

    return {
        "gecilen_yol":  gecilen,
        "mevcut_dugum": None,
        "sonuc":        None,
        "tamamlandi":   False,
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/api/computable-law/madde-analiz", status_code=202)
async def madde_analiz_baslat(
    girdi: MaddeAnalizGirdi,
    kullanici: str = Depends(_auth()),
):
    """Kanun maddesini karar ağacına çevirir (ARQ pipeline)."""
    job_id = str(uuid.uuid4())

    prompt_parcalari = [f"Kanun Maddesi:\n{girdi.madde_metni}"]
    if girdi.kanun:
        prompt_parcalari.append(f"Kanun: {girdi.kanun}")
    if girdi.madde_no:
        prompt_parcalari.append(f"Madde No: {girdi.madde_no}")

    prompt = "\n\n".join(prompt_parcalari)

    r = _redis()
    await r.enqueue_job(
        "run_pipeline_task",
        job_id=job_id,
        task_type="computable_law",
        prompt=prompt,
        context="",
        user_id=kullanici,
        output_format="json",
    )

    # Ağaç adını Redis'e meta olarak sakla (sonuç gelince kullanmak için)
    ad = girdi.ad or f"{girdi.kanun} md.{girdi.madde_no}".strip(" md.") or "Karar Ağacı"
    await r.hset(f"pipe:{job_id}", mapping={
        "agac_ad":       ad,
        "agac_kanun":    girdi.kanun,
        "agac_madde_no": girdi.madde_no,
        "agac_madde":    girdi.madde_metni[:500],
    })

    return {"job_id": job_id, "durum": "kuyrukta"}


@router.get("/api/computable-law/sonuc/{job_id}")
async def agac_sonuc_getir(
    job_id: str,
    kullanici: str = Depends(_auth()),
):
    """Pipeline sonucunu döner. İlk başarılı çekimde DB'ye ağaç kaydeder."""
    from moduller.computable_law import computable_law_db as _cldb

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
        return {"durum": "tamamlandi", "sonuc_ham": sonuc_ham, "parse_hatasi": True}

    agac = _agac_dogrula(sonuc_json)

    # DB'ye kaydet (idempotent: aynı job_id için sadece 1 kez)
    _cldb.init_db()
    mevcut = None
    # job_id'yi direkt DB kaydı için kullanamıyoruz (UUID farklı üretilir)
    # Basit çözüm: Redis'e "kaydedildi_agac_id" yazarak idempotency sağla
    kayitli_agac_id = veri.get("kaydedildi_agac_id", "")
    if kayitli_agac_id:
        mevcut = _cldb.agac_getir(kayitli_agac_id)

    if mevcut is None:
        ad = veri.get("agac_ad", agac.get("ad") or "Karar Ağacı")
        yeni = _cldb.agac_kaydet(
            kullanici=kullanici,
            ad=ad,
            kanun=agac.get("kanun") or veri.get("agac_kanun", ""),
            madde=agac.get("madde") or veri.get("agac_madde_no", ""),
            madde_metni=veri.get("agac_madde", ""),
            dugumler=agac["dugumler"],
            sonuclar=agac["sonuclar"],
        )
        await r.hset(f"pipe:{job_id}", "kaydedildi_agac_id", yeni["id"])
        mevcut = yeni

    return {
        "durum":   "tamamlandi",
        "job_id":  job_id,
        "agac_id": mevcut["id"],
        "agac":    mevcut,
    }


@router.get("/api/computable-law/agaclar")
def agac_listele(
    kullanici: str = Depends(_auth()),
):
    """Kullanıcının karar ağaçlarını listeler (özet)."""
    from moduller.computable_law import computable_law_db as _cldb
    _cldb.init_db()
    return _cldb.agac_listele(kullanici)


@router.get("/api/computable-law/agac/{agac_id}")
def agac_getir(
    agac_id: str,
    kullanici: str = Depends(_auth()),
):
    """Tek karar ağacını döner (düğümler + sonuçlar dahil)."""
    from moduller.computable_law import computable_law_db as _cldb
    _cldb.init_db()
    agac = _cldb.agac_getir(agac_id)
    if agac is None or agac["kullanici"] != kullanici:
        raise HTTPException(404, "Karar ağacı bulunamadı.")
    return agac


@router.post("/api/computable-law/dava-degerlendir")
def dava_degerlendir(
    girdi: DavaDegerlendirGirdi,
    kullanici: str = Depends(_auth()),
):
    """
    Bir davayı karar ağacından geçirir (pure Python — LLM yok).
    Tüm cevaplar verilmişse sonucu döner; eksik varsa bir sonraki soruyu döner.
    """
    from moduller.computable_law import computable_law_db as _cldb
    _cldb.init_db()

    agac = _cldb.agac_getir(girdi.agac_id)
    if agac is None or agac["kullanici"] != kullanici:
        raise HTTPException(404, "Karar ağacı bulunamadı.")

    sonuc = _dava_gec(
        dugumler=agac["dugumler"],
        sonuclar=agac["sonuclar"],
        cevaplar=girdi.cevaplar,
    )
    return sonuc


@router.delete("/api/computable-law/agac/{agac_id}", status_code=204)
def agac_sil(
    agac_id: str,
    kullanici: str = Depends(_auth()),
):
    """Karar ağacını siler."""
    from moduller.computable_law import computable_law_db as _cldb
    _cldb.init_db()
    silindi = _cldb.agac_sil(agac_id, kullanici)
    if not silindi:
        raise HTTPException(404, "Karar ağacı bulunamadı.")


@router.get("/api/computable-law/agac/{agac_id}/export")
def agac_export(
    agac_id: str,
    format: str = "json",
    kullanici: str = Depends(_auth()),
):
    """
    Karar ağacını JSON veya YAML olarak export eder.
    ?format=json (varsayılan) veya ?format=yaml
    """
    from moduller.computable_law import computable_law_db as _cldb
    _cldb.init_db()
    agac = _cldb.agac_getir(agac_id)
    if agac is None or agac["kullanici"] != kullanici:
        raise HTTPException(404, "Karar ağacı bulunamadı.")

    export_veri = {
        "kanun":       agac["kanun"],
        "madde":       agac["madde"],
        "ad":          agac["ad"],
        "madde_metni": agac["madde_metni"],
        "dugumler":    agac["dugumler"],
        "sonuclar":    agac["sonuclar"],
    }

    if format.lower() == "yaml":
        icerik = yaml.dump(export_veri, allow_unicode=True, default_flow_style=False)
        dosya_adi = f"{agac['kanun']}_md{agac['madde']}_agac.yaml".replace(" ", "_")
        return Response(
            content=icerik,
            media_type="application/x-yaml",
            headers={"Content-Disposition": f'attachment; filename="{dosya_adi}"'},
        )

    icerik = json.dumps(export_veri, ensure_ascii=False, indent=2)
    dosya_adi = f"{agac['kanun']}_md{agac['madde']}_agac.json".replace(" ", "_")
    return Response(
        content=icerik,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{dosya_adi}"'},
    )
