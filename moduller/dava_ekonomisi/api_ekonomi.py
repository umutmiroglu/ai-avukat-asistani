"""
Jussi — Dava Ekonomisi API (FastAPI)

Çalıştırma:
    uvicorn moduller.dava_ekonomisi.api_ekonomi:app --reload --port 8003

Endpoint'ler:
    GET  /ekonomi/saglik  — Servis sağlık kontrolü
    GET  /ekonomi/veriler — Piyasa verileri (BIST100, Altın, Gümüş, USDTRY, BTC)
    POST /ekonomi/rapor   — Dava ekonomisi hesabı + AI rapor
"""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from auth import require_auth
from moduller.dava_ekonomisi.rapor_uretici import VARSAYILAN_HUKUKI_FAIZ, hesapla, rapor_olustur
from moduller.dava_ekonomisi.veri_getirici import tum_oranlari_getir

app = FastAPI(title="Jussi — Dava Ekonomisi API", version="0.1.0", docs_url="/docs")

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


class RaporIstek(BaseModel):
    talep: float = Field(..., gt=0, description="Ana para (TRY)")
    dava_yili: float = Field(..., gt=0, le=30, description="Dava süresi (yıl)")
    yasal_faiz: float = Field(
        default=VARSAYILAN_HUKUKI_FAIZ,
        ge=0,
        le=100,
        description="Yıllık yasal faiz oranı (%)",
    )


@app.get("/ekonomi/saglik")
def saglik() -> dict:
    return {"durum": "ok", "versiyon": "0.1.0"}


@app.get("/ekonomi/veriler")
def veriler(_: str = Depends(require_auth)) -> dict:
    return tum_oranlari_getir()


@app.post("/ekonomi/rapor")
def rapor(istek: RaporIstek, _: str = Depends(require_auth)) -> dict:
    piyasa = tum_oranlari_getir()
    hesap = hesapla(istek.talep, istek.dava_yili, istek.yasal_faiz, piyasa["veriler"])
    sonuc = rapor_olustur(hesap)
    if not sonuc["ok"]:
        raise HTTPException(status_code=502, detail=sonuc["hata"])
    return {
        "ok": True,
        "rapor": sonuc["rapor"],
        "hesaplamalar": hesap,
        "piyasa_hatalari": piyasa.get("hatalar", {}),
    }
