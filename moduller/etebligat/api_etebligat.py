"""
moduller/etebligat/api_etebligat.py — A6: E-Tebligat Yönetimi API.

Endpoints:
    GET  /api/etebligat/liste          — tebligat listesi (filtreli)
    POST /api/etebligat/ekle           — manuel tebligat ekle
    GET  /api/etebligat/{tid}          — tebligat detayı
    POST /api/etebligat/{tid}/isle     — tebligatı işlendi olarak işaretle
    GET  /api/etebligat/bekleyen-sureler — son günü yaklaşan tebligatlar
    POST /api/etebligat/gonder         — PTT üzerinden tebligat gönder
    POST /api/etebligat/{tid}/siniflandir — AI ile kategori + öncelik
    GET  /api/etebligat/sure-hesapla   — verilen kategori ve tarih için süre
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

import kvkk as _kvkk

logger = logging.getLogger(__name__)

router = APIRouter()


def _auth():
    from app import require_auth
    return require_auth


# ---------------------------------------------------------------------------
# Pydantic modeller
# ---------------------------------------------------------------------------

class TebligatEkleReq(BaseModel):
    yon: str                          # 'gelen' | 'giden'
    konu: str = ""
    gonderen: str = ""
    alici: str = ""
    icerik_tam: str = ""
    tebligat_tarihi: Optional[str] = None
    ptt_id: str = ""
    kategori: Optional[str] = None    # eğer manuel giriliyorsa


class TebligatGonderReq(BaseModel):
    alici: str
    konu: str
    icerik: str


class IsleReq(BaseModel):
    ilgili_dava_id: str = ""


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/api/etebligat/liste")
async def tebligat_listele(
    yon: Optional[str] = Query(None),
    durum: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    kullanici: str = Depends(_auth()),
):
    from moduller.etebligat import etebligat_db
    liste = etebligat_db.tebligat_listele(kullanici, yon=yon, durum=durum, limit=limit)
    return {"tebligatlar": liste, "toplam": len(liste)}


@router.post("/api/etebligat/ekle", status_code=201)
async def tebligat_ekle(
    req: TebligatEkleReq,
    kullanici: str = Depends(_auth()),
):
    from moduller.etebligat import etebligat_db
    from services.etebligat_service import sure_hesapla, ai_siniflandir

    kayit = etebligat_db.tebligat_ekle(
        avukat_id=kullanici,
        yon=req.yon,
        konu=req.konu,
        gonderen=req.gonderen,
        alici=req.alici,
        icerik_tam=req.icerik_tam,
        tebligat_tarihi=req.tebligat_tarihi,
        ptt_id=req.ptt_id,
    )
    tid = kayit["id"]

    # Kategori: manuel veya AI
    if req.kategori:
        kategori = req.kategori
        sinif = {"kategori": kategori, "oncelik": "bilgi", "ozet": ""}
    else:
        sinif = await ai_siniflandir(
            _kvkk.anonimize(req.konu),
            _kvkk.anonimize(req.icerik_tam),
        )
        kategori = sinif["kategori"]

    # Süre hesapla
    tarih = req.tebligat_tarihi or datetime.now(timezone.utc).isoformat()
    sure = sure_hesapla(kategori, tarih)

    etebligat_db.tebligat_guncelle(
        tid, kullanici,
        kategori=kategori,
        oncelik=sinif["oncelik"],
        icerik_ozet=sinif["ozet"],
        **{"son_gün": sure["son_gun"], "son_gun_uyari": sure["uyari"]},
    )
    etebligat_db.log_ekle(tid, "alindi", f"yon={req.yon}, kategori={kategori}")

    kayit.update({
        "kategori": kategori,
        "oncelik": sinif["oncelik"],
        "son_gun": sure["son_gun"],
        "kalan_gun": sure["kalan_gun"],
        "uyari": sure["uyari"],
        "renk": sure["renk"],
    })
    return kayit


@router.get("/api/etebligat/bekleyen-sureler")
async def bekleyen_sureler(kullanici: str = Depends(_auth())):
    from moduller.etebligat import etebligat_db
    from services.etebligat_service import sure_hesapla

    liste = etebligat_db.bekleyen_sureler(kullanici)
    # Kalan gün bilgisini taze hesapla (DB'deki son_gün'den)
    for t in liste:
        if t.get("son_gün"):
            try:
                son = datetime.fromisoformat(t["son_gün"])
                if son.tzinfo is None:
                    son = son.replace(tzinfo=timezone.utc)
                kalan = (son - datetime.now(timezone.utc)).days
                t["kalan_gun"] = kalan
                if kalan < 0:
                    t["uyari_renk"] = "red"
                elif kalan <= 2:
                    t["uyari_renk"] = "red"
                elif kalan <= 7:
                    t["uyari_renk"] = "orange"
                else:
                    t["uyari_renk"] = "green"
            except Exception:
                t["kalan_gun"] = None
    return {"bekleyenler": liste}


@router.get("/api/etebligat/{tid}")
async def tebligat_getir(tid: str, kullanici: str = Depends(_auth())):
    from moduller.etebligat import etebligat_db
    kayit = etebligat_db.tebligat_getir(tid)
    if not kayit or kayit.get("avukat_id") != kullanici:
        raise HTTPException(404, "Tebligat bulunamadı")
    return kayit


@router.post("/api/etebligat/{tid}/isle")
async def isle(tid: str, req: IsleReq, kullanici: str = Depends(_auth())):
    from moduller.etebligat import etebligat_db
    simdi = datetime.now(timezone.utc).isoformat()
    guncel = {"durum": "islendi", "islendi_tarihi": simdi}
    if req.ilgili_dava_id:
        guncel["ilgili_dava_id"] = req.ilgili_dava_id
    basari = etebligat_db.tebligat_guncelle(tid, kullanici, **guncel)
    if not basari:
        raise HTTPException(404, "Tebligat bulunamadı")
    etebligat_db.log_ekle(tid, "islendi", f"dava={req.ilgili_dava_id or '-'}")
    return {"basarili": True}


@router.post("/api/etebligat/gonder", status_code=201)
async def tebligat_gonder(
    req: TebligatGonderReq,
    kullanici: str = Depends(_auth()),
):
    from services.etebligat_service import ptt
    from moduller.etebligat import etebligat_db

    sonuc = await ptt.tebligat_gonder(req.alici, req.konu, req.icerik)

    # Giden tebligatı kaydet
    kayit = etebligat_db.tebligat_ekle(
        avukat_id=kullanici,
        yon="giden",
        konu=req.konu,
        alici=req.alici,
        icerik_tam=req.icerik,
        ptt_id=sonuc.get("ptt_id", ""),
    )
    etebligat_db.tebligat_guncelle(
        kayit["id"], kullanici, durum="gonderildi"
    )
    etebligat_db.log_ekle(kayit["id"], "gonderildi", f"ptt_id={sonuc.get('ptt_id','')}")

    return {"basarili": sonuc.get("basarili", False), "tebligat_id": kayit["id"], **sonuc}


@router.post("/api/etebligat/{tid}/siniflandir")
async def siniflandir(tid: str, kullanici: str = Depends(_auth())):
    from moduller.etebligat import etebligat_db
    from services.etebligat_service import ai_siniflandir, sure_hesapla

    kayit = etebligat_db.tebligat_getir(tid)
    if not kayit or kayit.get("avukat_id") != kullanici:
        raise HTTPException(404, "Tebligat bulunamadı")

    sinif = await ai_siniflandir(
        _kvkk.anonimize(kayit.get("konu", "")),
        _kvkk.anonimize(kayit.get("icerik_tam", "")),
    )
    sure = sure_hesapla(sinif["kategori"], kayit.get("tebligat_tarihi", ""))

    etebligat_db.tebligat_guncelle(
        tid, kullanici,
        kategori=sinif["kategori"],
        oncelik=sinif["oncelik"],
        icerik_ozet=sinif["ozet"],
        **{"son_gün": sure["son_gun"], "son_gun_uyari": sure["uyari"]},
    )
    etebligat_db.log_ekle(tid, "islendi", f"AI sınıflandırma: {sinif['kategori']}")

    return {
        **sinif,
        "son_gun": sure["son_gun"],
        "kalan_gun": sure["kalan_gun"],
        "uyari": sure["uyari"],
        "renk": sure["renk"],
    }


@router.get("/api/etebligat/sure-hesapla")
async def sure_hesapla_endpoint(
    kategori: str = Query(...),
    tarih: str = Query(...),
    kullanici: str = Depends(_auth()),
):
    from services.etebligat_service import sure_hesapla
    return sure_hesapla(kategori, tarih)
