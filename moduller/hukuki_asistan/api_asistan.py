"""
Jussi — Hukuki Asistan HTTP API

Çalıştırma:
    .venv/bin/uvicorn moduller.hukuki_asistan.api_asistan:app --reload --port 8002

Endpoint'ler:
    POST /asistan/sohbet          — RAG + Llama sohbet
    POST /asistan/mevzuat/yukle   — PDF yükle → mevzuat_koleksiyonu
    GET  /saglik                  — Servis sağlık kontrolü
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Literal

import chromadb
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from auth import require_auth
from moduller.hukuki_asistan.rag_arama import rag_ara, CHROMA_DIZIN, HMK_KOLEKSIYON, MEV_KOLEKSIYON
from moduller.hukuki_asistan.sohbet_motoru import sohbet_yanitla
from moduller.hukuki_asistan.mevzuat_yukleyici import mevzuat_yukle

app = FastAPI(title="Jussi — Hukuki Asistan API", version="0.1.0", docs_url="/docs")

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
    allow_headers=["Content-Type", "Authorization"],
)


# ---------------------------------------------------------------------------
# Şemalar
# ---------------------------------------------------------------------------

class Mesaj(BaseModel):
    rol:    Literal["kullanici", "asistan"] = Field(..., description="kullanici veya asistan")
    icerik: str

class SohbetIstek(BaseModel):
    soru:     str          = Field(..., min_length=1)
    mesajlar: list[Mesaj]  = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Endpoint'ler
# ---------------------------------------------------------------------------

@app.post("/asistan/sohbet")
async def sohbet(istek: SohbetIstek, _: str = Depends(require_auth)):
    rag_sonuclari = rag_ara(istek.soru)
    sonuc = sohbet_yanitla(
        soru=istek.soru,
        mesajlar=[{"rol": m.rol, "icerik": m.icerik} for m in istek.mesajlar],
        rag_sonuclari=rag_sonuclari,
    )
    if not sonuc.get("ok"):
        raise HTTPException(status_code=500, detail=sonuc.get("hata", "Bilinmeyen hata"))
    return sonuc


@app.post("/asistan/mevzuat/yukle")
async def mevzuat_yukle_endpoint(
    pdf: UploadFile = File(...),
    kanun_adi: str  = Form(...),
    _: str = Depends(require_auth),
):
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(await pdf.read())
        tmp_yolu = Path(tmp.name)
    try:
        sonuc = mevzuat_yukle(tmp_yolu, kanun_adi)
        if not sonuc.get("ok"):
            raise HTTPException(status_code=422, detail=sonuc.get("hata", "Mevzuat yüklenemedi"))
        return sonuc
    finally:
        tmp_yolu.unlink(missing_ok=True)


@app.get("/saglik")
async def saglik():
    koleksiyonlar: dict[str, int] = {}
    try:
        istemci = chromadb.PersistentClient(path=str(CHROMA_DIZIN))
        for ad in (HMK_KOLEKSIYON, MEV_KOLEKSIYON):
            try:
                koleksiyonlar[ad] = istemci.get_collection(ad).count()
            except Exception:
                koleksiyonlar[ad] = 0
    except Exception:
        pass
    return {"durum": "ok", "versiyon": "0.1.0", "koleksiyonlar": koleksiyonlar}
