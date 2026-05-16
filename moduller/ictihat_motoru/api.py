"""
Jussi — HTTP API (FastAPI)

Çalıştırma:
    .venv/bin/uvicorn moduller.ictihat_motoru.api:app --reload --port 8000

Endpoint'ler:
    POST /mutalaa          — Yargıtay'dan karar çek + Notion'a yaz
    POST /mutalaa/dry-run  — Notion'a yazmadan önizleme
    GET  /saglik           — Servis sağlık kontrolü
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from moduller.ictihat_motoru.yargi_arama import emsal_getir
from moduller.ictihat_motoru.notion_yazici import mutalaa_yaz_notion, notion_parent_kesfet

# ---------------------------------------------------------------------------
# Uygulama
# ---------------------------------------------------------------------------

app = FastAPI(title="Jussi API", version="0.1.0", docs_url="/docs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:1420",
        "tauri://localhost",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# ---------------------------------------------------------------------------
# Şemalar
# ---------------------------------------------------------------------------

class MutalaaIstek(BaseModel):
    sorgu: str = Field(default="", description="Serbest metin arama sorgusu")
    daire: str | None = Field(default=None, description="Yargıtay dairesi (ör. '9. Hukuk Dairesi')")
    karar_yil: int | None = Field(default=None, ge=2000, le=2100)
    sayfa_boyutu: int = Field(default=3, ge=1, le=10)


class MutalaaYanit(BaseModel):
    ok: bool
    notion_url: str | None = None
    hata: str | None = None


class OnizlemeYanit(BaseModel):
    ok: bool
    onizleme: str | None = None
    hata: str | None = None


class SaglikYanit(BaseModel):
    durum: str
    versiyon: str

# ---------------------------------------------------------------------------
# Ortak iş mantığı
# ---------------------------------------------------------------------------

def _arama_yap(istek: MutalaaIstek) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str | None]:
    """Yargıtay araması yapar. (karar, meta, hata) döner."""
    karar_yil_str = str(istek.karar_yil) if istek.karar_yil else None
    rapor = emsal_getir(
        sorgu=istek.sorgu,
        daire=istek.daire,
        karar_yil=karar_yil_str,
        sayfa_boyutu=istek.sayfa_boyutu,
        sikilastirma=True,
    )
    if not rapor["ok"]:
        return None, None, rapor["hata"]
    if rapor["kayit_sayisi"] == 0:
        return None, None, "Sonuç bulunamadı — sorguyu veya filtreyi gevşetin."
    return rapor["kararlar"][0], rapor["meta"], None


def _parent_id() -> str | None:
    return (
        os.getenv("NOTION_PARENT_PAGE_ID")
        or os.getenv("NOTION_PARENT_PAGE")
        or None
    )


def _db_id() -> str | None:
    return os.getenv("NOTION_DATABASE_ID") or None

# ---------------------------------------------------------------------------
# Endpoint'ler
# ---------------------------------------------------------------------------

@app.get("/saglik", response_model=SaglikYanit)
def saglik() -> SaglikYanit:
    return SaglikYanit(durum="çalışıyor", versiyon="0.1.0")


@app.post("/mutalaa", response_model=MutalaaYanit)
def mutalaa_olustur(istek: MutalaaIstek) -> MutalaaYanit:
    karar, meta, hata = _arama_yap(istek)
    if hata:
        return MutalaaYanit(ok=False, hata=hata)

    database_id  = _db_id()
    parent_page_id = _parent_id()

    if not (database_id or parent_page_id):
        token = os.getenv("NOTION_TOKEN")
        if not token:
            return MutalaaYanit(ok=False, hata="NOTION_TOKEN bulunamadı.")
        kesif = notion_parent_kesfet(token)
        if kesif["tip"] == "database":
            database_id = kesif["id"]
        elif kesif["tip"] == "page":
            parent_page_id = kesif["id"]
        else:
            return MutalaaYanit(ok=False, hata="Entegrasyona paylaşılmış Notion sayfası/veritabanı bulunamadı.")

    sonuc = mutalaa_yaz_notion(
        karar,
        sorgu=istek.sorgu,
        meta=meta,
        database_id=database_id,
        parent_page_id=parent_page_id,
    )

    if sonuc["ok"]:
        return MutalaaYanit(ok=True, notion_url=sonuc["url"])
    return MutalaaYanit(ok=False, hata=sonuc["hata"])


@app.post("/mutalaa/dry-run", response_model=OnizlemeYanit)
def mutalaa_onizle(istek: MutalaaIstek) -> OnizlemeYanit:
    karar, _, hata = _arama_yap(istek)
    if hata:
        return OnizlemeYanit(ok=False, hata=hata)

    baslik = (
        f"Hukuki Mütalaa — {istek.sorgu or 'içtihat'} • "
        f"E. {karar['esas_no']} / K. {karar['karar_no']}"
    )
    onizleme = (
        f"Başlık : {baslik}\n"
        f"Daire  : {karar['daire']}\n"
        f"Tarih  : {karar.get('karar_tarihi', '-')}\n"
        f"Özet   : {karar['ozet']}\n"
        f"Link   : {karar['orijinal_link']}"
    )
    return OnizlemeYanit(ok=True, onizleme=onizleme)
