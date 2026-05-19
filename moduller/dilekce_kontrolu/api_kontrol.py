"""
Jussi — Dilekçe Kontrolü HTTP API

Çalıştırma:
    .venv/bin/uvicorn moduller.dilekce_kontrolu.api_kontrol:app --reload --port 8001

Endpoint'ler:
    POST /kontrol                      — Katman 1 + Katman 2 analizi
    GET  /kontrol/rapor/pdf?job_id=... — PDF rapor (fpdf2)
    GET  /kontrol/rapor/word?job_id=.. — Word rapor (python-docx)
"""

from __future__ import annotations

import io
import uuid
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from auth import require_auth
from moduller.dilekce_kontrolu.katman1_prosedur import prosedur_kontrol
from moduller.dilekce_kontrolu.katman2_strateji import strateji_analiz

# ---------------------------------------------------------------------------
# Uygulama + CORS
# ---------------------------------------------------------------------------

app = FastAPI(title="Jussi — Dilekçe Kontrolü API", version="0.1.0", docs_url="/docs")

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
# In-memory job store (max 200 kayıt — FIFO)
# Ham dilekçe metni saklanmaz; sadece analiz sonuçları tutulur.
# ---------------------------------------------------------------------------

_JOB_STORE: OrderedDict[str, dict[str, Any]] = OrderedDict()
_MAX_JOB = 200


def _job_kaydet(job_id: str, veri: dict[str, Any]) -> None:
    if len(_JOB_STORE) >= _MAX_JOB:
        _JOB_STORE.popitem(last=False)
    _JOB_STORE[job_id] = veri


def _job_getir(job_id: str) -> dict[str, Any]:
    if job_id not in _JOB_STORE:
        raise HTTPException(status_code=404, detail=f"job_id bulunamadı: {job_id}")
    return _JOB_STORE[job_id]


# ---------------------------------------------------------------------------
# Şemalar
# ---------------------------------------------------------------------------

class KontrolIstek(BaseModel):
    dilekce_metni: str = Field(..., min_length=50)
    dava_konusu:   str = Field(..., min_length=3)


class KontrolYanit(BaseModel):
    ok:             bool
    job_id:         str | None = None
    katman1:        list[dict[str, Any]] = []
    katman2:        dict[str, Any] = {}
    ozet_skoru:     str | None = None
    hata:           str | None = None


# ---------------------------------------------------------------------------
# Özet skor hesaplama
# ---------------------------------------------------------------------------

_RENK_AGIRLIK = {"KIRMIZI": 2, "SARI": 1, "YEŞİL": 0}


def _ozet_skor(katman1_unsurlar: list[dict[str, Any]]) -> str:
    en_kotu = 0
    for u in katman1_unsurlar:
        agirlik = _RENK_AGIRLIK.get(u.get("durum", "SARI").upper(), 1)
        if agirlik > en_kotu:
            en_kotu = agirlik
    return {2: "KIRMIZI", 1: "SARI", 0: "YEŞİL"}[en_kotu]


# ---------------------------------------------------------------------------
# Endpoint: POST /kontrol
# ---------------------------------------------------------------------------

@app.post("/kontrol", response_model=KontrolYanit)
def kontrol_et(istek: KontrolIstek, _: str = Depends(require_auth)) -> KontrolYanit:
    k1 = prosedur_kontrol(istek.dilekce_metni)
    k2 = strateji_analiz(istek.dilekce_metni, istek.dava_konusu)

    if not k1["ok"]:
        return KontrolYanit(ok=False, hata=k1.get("hata", "Katman 1 hatası"))

    unsurlar   = k1["unsurlar"]
    ozet_skor  = _ozet_skor(unsurlar)
    hata_notu  = k1.get("hata") or k2.get("hata") or None

    job_id = str(uuid.uuid4())
    _job_kaydet(job_id, {
        "job_id":     job_id,
        "dava_konusu": istek.dava_konusu,
        "katman1":    unsurlar,
        "katman2":    k2,
        "ozet_skor":  ozet_skor,
        "tarih":      datetime.now().strftime("%d.%m.%Y %H:%M"),
    })

    return KontrolYanit(
        ok=True,
        job_id=job_id,
        katman1=unsurlar,
        katman2={
            "zamanasimi":       k2["zamanasimi"],
            "aleyhe_emsaller":  k2["aleyhe_emsaller"],
            "karsi_argumanlar": k2["karsi_argumanlar"],
        },
        ozet_skoru=ozet_skor,
        hata=hata_notu,
    )


# ---------------------------------------------------------------------------
# PDF üretici (fpdf2)
# ---------------------------------------------------------------------------

_RENK_RGB = {
    "YEŞİL":   (34, 139, 34),
    "SARI":    (204, 153, 0),
    "KIRMIZI": (178, 34, 34),
}


_ARIAL_TTF  = "/System/Library/Fonts/Supplemental/Arial.ttf"
_ARIAL_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
_ARIAL_ITAL = "/System/Library/Fonts/Supplemental/Arial Italic.ttf"

_FONT_REGULAR = ("Arial", "")
_FONT_BOLD    = ("Arial", "B")
_FONT_ITALIC  = ("Arial", "I")


def _pdf_uret(job: dict[str, Any]) -> bytes:
    import logging
    logging.getLogger("fontTools").setLevel(logging.WARNING)

    from fpdf import FPDF  # type: ignore

    class Rapor(FPDF):
        def header(self):
            self.set_font(*_FONT_BOLD, size=13)
            self.cell(0, 10, "Dilekçe Kontrol Raporu", align="C", new_x="LMARGIN", new_y="NEXT")
            self.set_font(*_FONT_REGULAR, size=9)
            self.cell(0, 6, f"Dava Konusu: {job['dava_konusu']}  |  Tarih: {job['tarih']}",
                      align="C", new_x="LMARGIN", new_y="NEXT")
            self.ln(3)

        def footer(self):
            self.set_y(-13)
            self.set_font(*_FONT_ITALIC, size=8)
            self.cell(0, 8,
                      "Bu rapor hukuki tavsiye değildir. Avukat kontrolü zorunludur. — Jussi",
                      align="C")

    pdf = Rapor()
    pdf.add_font("Arial", style="",  fname=_ARIAL_TTF)
    pdf.add_font("Arial", style="B", fname=_ARIAL_BOLD)
    pdf.add_font("Arial", style="I", fname=_ARIAL_ITAL)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # --- Bölüm 1: Prosedürel Kontrol ---
    pdf.set_font(*_FONT_BOLD, size=11)
    pdf.cell(0, 8, "Bölüm 1 — Prosedürel Kontrol (HMK md. 119)", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    skor_renk = _RENK_RGB.get(job["ozet_skor"], (100, 100, 100))
    pdf.set_font(*_FONT_BOLD, size=10)
    pdf.set_text_color(*skor_renk)
    pdf.cell(0, 7, f"Genel Skor: {job['ozet_skor']}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(2)

    col_w = [75, 22, 90]
    pdf.set_font(*_FONT_BOLD, size=9)
    pdf.set_fill_color(230, 230, 230)
    for baslik, genis in zip(["Unsur", "Durum", "Açıklama"], col_w):
        pdf.cell(genis, 7, baslik, border=1, fill=True)
    pdf.ln()

    pdf.set_font(*_FONT_REGULAR, size=9)
    for u in job["katman1"]:
        durum = u.get("durum", "SARI").upper()
        r, g, b = _RENK_RGB.get(durum, (100, 100, 100))
        pdf.set_text_color(r, g, b)
        pdf.cell(col_w[0], 6, u.get("unsur", "")[:45], border=1)
        pdf.cell(col_w[1], 6, durum, border=1, align="C")
        pdf.set_text_color(0, 0, 0)
        aciklama = (u.get("aciklama") or "")[:55]
        pdf.cell(col_w[2], 6, aciklama, border=1)
        pdf.ln()

    # --- Bölüm 2: Stratejik Uyarılar ---
    pdf.ln(5)
    pdf.set_font(*_FONT_BOLD, size=11)
    pdf.cell(0, 8, "Bölüm 2 — Stratejik Uyarılar", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    k2 = job["katman2"]
    z = k2.get("zamanasimi", {})
    pdf.set_font(*_FONT_BOLD, size=10)
    risk_renk = (178, 34, 34) if z.get("risk") else (34, 139, 34)
    pdf.set_text_color(*risk_renk)
    pdf.cell(0, 7, f"Zamanaşımı: {'RİSK VAR' if z.get('risk') else 'Risk Yok'}  ({z.get('sure', '?')})",
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.set_font(*_FONT_REGULAR, size=9)
    aciklama = (z.get("aciklama") or "")[:180]
    pdf.multi_cell(0, 6, aciklama, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    aleyhe = k2.get("aleyhe_emsaller", [])
    pdf.set_font(*_FONT_BOLD, size=10)
    pdf.cell(0, 7, f"Aleyhe Emsal ({len(aleyhe)} karar):", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(*_FONT_REGULAR, size=9)
    for e in aleyhe:
        pdf.multi_cell(0, 6, f"• {e.get('baslik', '')}  {e.get('tarih', '')}", new_x="LMARGIN", new_y="NEXT")
        pdf.multi_cell(0, 5, f"  {(e.get('ozet') or '')[:120]}", new_x="LMARGIN", new_y="NEXT")
    if not aleyhe:
        pdf.cell(0, 6, "  Aleyhe emsal bulunamadı.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    argumanlar = k2.get("karsi_argumanlar", [])
    pdf.set_font(*_FONT_BOLD, size=10)
    pdf.cell(0, 7, "Karşı Taraf Argümanları:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(*_FONT_REGULAR, size=9)
    for i, a in enumerate(argumanlar, 1):
        pdf.multi_cell(0, 6, f"{i}. {a}", new_x="LMARGIN", new_y="NEXT")
    if not argumanlar:
        pdf.cell(0, 6, "  Argüman üretilemedi.", new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


# ---------------------------------------------------------------------------
# Word üretici (python-docx)
# ---------------------------------------------------------------------------

def _word_uret(job: dict[str, Any]) -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # Başlık
    baslik = doc.add_heading("Dilekçe Kontrol Raporu", level=0)
    baslik.alignment = WD_ALIGN_PARAGRAPH.CENTER
    alt = doc.add_paragraph(f"Dava Konusu: {job['dava_konusu']}  |  Tarih: {job['tarih']}")
    alt.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()

    # --- Bölüm 1 ---
    doc.add_heading("Bölüm 1 — Prosedürel Kontrol (HMK md. 119)", level=1)

    skor_p = doc.add_paragraph()
    run = skor_p.add_run(f"Genel Skor: {job['ozet_skor']}")
    run.bold = True
    r, g, b = _RENK_RGB.get(job["ozet_skor"], (100, 100, 100))
    run.font.color.rgb = RGBColor(r, g, b)

    tablo = doc.add_table(rows=1, cols=3)
    tablo.style = "Table Grid"
    baslik_h = tablo.rows[0].cells
    for i, h in enumerate(["Unsur", "Durum", "Açıklama"]):
        baslik_h[i].text = h
        baslik_h[i].paragraphs[0].runs[0].bold = True

    for u in job["katman1"]:
        satir = tablo.add_row().cells
        satir[0].text = u.get("unsur", "")
        durum = u.get("durum", "SARI").upper()
        satir[1].text = durum
        r2, g2, b2 = _RENK_RGB.get(durum, (100, 100, 100))
        satir[1].paragraphs[0].runs[0].font.color.rgb = RGBColor(r2, g2, b2)
        satir[2].text = (u.get("aciklama") or "")[:100]

    doc.add_paragraph()

    # --- Bölüm 2 ---
    doc.add_heading("Bölüm 2 — Stratejik Uyarılar", level=1)
    k2 = job["katman2"]
    z  = k2.get("zamanasimi", {})

    doc.add_heading("Zamanaşımı", level=2)
    p = doc.add_paragraph()
    risk_label = "RİSK VAR" if z.get("risk") else "Risk Yok"
    run = p.add_run(f"{risk_label}  ({z.get('sure', '?')})")
    run.bold = True
    rr, gg, bb = (178, 34, 34) if z.get("risk") else (34, 139, 34)
    run.font.color.rgb = RGBColor(rr, gg, bb)
    doc.add_paragraph(z.get("aciklama") or "")

    doc.add_heading("Aleyhe Emsal", level=2)
    for e in k2.get("aleyhe_emsaller", []):
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(e.get("baslik", "")).bold = True
        p.add_run(f"  {e.get('tarih', '')}\n{(e.get('ozet') or '')[:150]}")
    if not k2.get("aleyhe_emsaller"):
        doc.add_paragraph("Aleyhe emsal bulunamadı.")

    doc.add_heading("Karşı Taraf Argümanları", level=2)
    for i, a in enumerate(k2.get("karsi_argumanlar", []), 1):
        doc.add_paragraph(f"{i}. {a}", style="List Number")
    if not k2.get("karsi_argumanlar"):
        doc.add_paragraph("Argüman üretilemedi.")

    doc.add_paragraph()
    disclaimer = doc.add_paragraph(
        "Bu rapor hukuki tavsiye değildir. Avukat kontrolü zorunludur. — Jussi"
    )
    disclaimer.alignment = WD_ALIGN_PARAGRAPH.CENTER

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Endpoint: GET /kontrol/rapor/pdf
# ---------------------------------------------------------------------------

@app.get("/kontrol/rapor/pdf")
def rapor_pdf(job_id: str = Query(...), _: str = Depends(require_auth)) -> StreamingResponse:
    job  = _job_getir(job_id)
    data = _pdf_uret(job)
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="jussi_kontrol_{job_id[:8]}.pdf"'},
    )


# ---------------------------------------------------------------------------
# Endpoint: GET /kontrol/rapor/word
# ---------------------------------------------------------------------------

@app.get("/kontrol/rapor/word")
def rapor_word(job_id: str = Query(...), _: str = Depends(require_auth)) -> StreamingResponse:
    job  = _job_getir(job_id)
    data = _word_uret(job)
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="jussi_kontrol_{job_id[:8]}.docx"'},
    )
