"""
moduller/ceviri/api_ceviri.py — A7: Hukuki Çeviri (12 Dil)

Endpoints:
    POST /api/ceviri              → Çeviri yap, ceviri_id döner
    GET  /api/ceviri/{id}/docx    → Word dosyası indir
"""

import io
import uuid
from datetime import datetime, timezone
from typing import Literal

import kvkk as _kvkk
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

router = APIRouter()

# Desteklenen diller
DESTEKLENEN_DILLER = {
    "TR": "Türkçe",
    "EN": "İngilizce",
    "DE": "Almanca",
    "FR": "Fransızca",
    "AR": "Arapça",
    "RU": "Rusça",
    "AZ": "Azerbaycanca",
    "ZH": "Çince",
    "ES": "İspanyolca",
    "IT": "İtalyanca",
    "NL": "Hollandaca",
    "JA": "Japonca",
}

DilKodu = Literal["TR", "EN", "DE", "FR", "AR", "RU", "AZ", "ZH", "ES", "IT", "NL", "JA"]

TTL = 86400  # 24 saat

# Hukuki terimler — hedef dilde korunacak / parantez içinde verilecek
_HUKUKI_TERIMLER = (
    "ihtiyati tedbir, ihtiyati haciz, temyiz, istinaf, icra, haciz, "
    "konkordato, iflas, tasfiye, tescil, ipotek, rehin, kefalet, "
    "vekalet, veraset, vasiyetname, itiraz, itirazın iptali, "
    "menfi tespit, alacak davası, tazminat, cezai şart"
)

_SISTEM_PROMPT = f"""Sen uzman bir hukuki çeviri asistanısın.
Türk hukuk belgelerini ve hukuki metinleri profesyonel biçimde çeviriyorsun.

Kesin kurallar:
1. Teknik hukuki terimleri ({_HUKUKI_TERIMLER}) çevirmeden bırak, gerekirse parantez içinde hedef dil karşılığını ver.
2. Madde numaralarını koru (TBK md.27, HMK md.119 gibi).
3. Belge yapısını ve biçimlendirmesini (başlıklar, maddeler, paragraflar) koru.
4. Mahkeme adlarını ve kurumsal isimleri orijinal haliyle bırak.
5. Tarihleri ve sayıları değiştirme.
6. Sadece çeviriyi yaz — açıklama veya yorum ekleme."""


# ---------------------------------------------------------------------------
# Pydantic şemaları
# ---------------------------------------------------------------------------

class CeviriGirdi(BaseModel):
    metin: str
    kaynak_dil: DilKodu = "TR"
    hedef_dil: DilKodu = "EN"


class CeviriSonuc(BaseModel):
    ceviri_id: str
    cikti: str
    kaynak_dil: str
    hedef_dil: str
    model: str
    sure: float
    bitis: str


# ---------------------------------------------------------------------------
# Yardımcı fonksiyonlar
# ---------------------------------------------------------------------------

def _dil_etiketi(kod: str) -> str:
    return DESTEKLENEN_DILLER.get(kod, kod)


async def _cevir(metin: str, kaynak_dil: str, hedef_dil: str) -> tuple[str, str, float]:
    """Llama 3.3 70B ile çeviri yap. (cikti, model, sure) döner."""
    import time
    from services.model_router import route

    kaynak_adi = _dil_etiketi(kaynak_dil)
    hedef_adi = _dil_etiketi(hedef_dil)

    prompt = (
        f"Aşağıdaki {kaynak_adi} hukuki metni {hedef_adi} diline çevir.\n\n"
        f"METİN:\n{metin}"
    )

    t0 = time.perf_counter()
    result = await route(
        task_type="ceviri",
        prompt=prompt,
        system=_SISTEM_PROMPT,
        temperature=0.1,
    )
    sure = time.perf_counter() - t0

    return result["output"], result["model"], sure


def _docx_olustur(cikti: str, kaynak_dil: str, hedef_dil: str, metin_orijinal: str) -> bytes:
    """Çeviri çıktısını Word (.docx) dosyasına dönüştür."""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # Başlık
    baslik = doc.add_heading("", level=0)
    run = baslik.add_run("Jussi — Hukuki Çeviri")
    run.font.color.rgb = RGBColor(0x1A, 0x23, 0x3A)  # lacivert

    # Meta bilgi
    meta = doc.add_paragraph()
    meta.add_run(
        f"{_dil_etiketi(kaynak_dil)} → {_dil_etiketi(hedef_dil)}  |  "
        f"{datetime.now(timezone.utc).strftime('%d.%m.%Y %H:%M')} UTC"
    ).italic = True
    meta.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    doc.add_paragraph()

    # Çeviri
    doc.add_heading("Çeviri", level=1)
    for satir in cikti.split("\n"):
        doc.add_paragraph(satir)

    doc.add_paragraph()
    doc.add_paragraph("─" * 60)

    # Orijinal metin
    doc.add_heading("Orijinal Metin", level=1)
    for satir in metin_orijinal.split("\n"):
        doc.add_paragraph(satir)

    # Footer notu
    doc.add_paragraph()
    not_p = doc.add_paragraph()
    not_p.add_run(
        "Bu çeviri Jussi AI Hukuk Asistanı tarafından üretilmiştir. "
        "Resmi işlemlerde kullanmadan önce uzman görüşü alınız."
    ).italic = True
    not_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


# ---------------------------------------------------------------------------
# Endpoint 1 — Çeviri yap
# ---------------------------------------------------------------------------

@router.post("/api/ceviri", response_model=CeviriSonuc)
async def ceviri_yap(girdi: CeviriGirdi, request: Request):
    """
    Hukuki metni 12 desteklenen dil arasında çevirir.
    Llama 3.3 70B kullanır (~10-30s).
    """
    if girdi.kaynak_dil == girdi.hedef_dil:
        raise HTTPException(status_code=400, detail="Kaynak ve hedef dil aynı olamaz.")

    if len(girdi.metin.strip()) < 5:
        raise HTTPException(status_code=400, detail="Metin çok kısa.")

    if len(girdi.metin) > 8000:
        raise HTTPException(
            status_code=400,
            detail="Metin 8000 karakteri aşıyor. Lütfen parçalara bölün.",
        )

    metin_anon = _kvkk.anonimize(girdi.metin)
    cikti, model, sure = await _cevir(metin_anon, girdi.kaynak_dil, girdi.hedef_dil)

    ceviri_id = str(uuid.uuid4())
    bitis = datetime.now(timezone.utc).isoformat()

    # Redis'e kaydet (24 saat — DOCX indirme için)
    try:
        r = request.app.state.redis
        import json as _json
        await r.setex(
            f"ceviri:{ceviri_id}",
            TTL,
            _json.dumps({
                "cikti": cikti,
                "metin_orijinal": girdi.metin,
                "kaynak_dil": girdi.kaynak_dil,
                "hedef_dil": girdi.hedef_dil,
            }),
        )
    except Exception:
        pass  # Redis yoksa DOCX endpoint çalışmaz ama çeviri döner

    return CeviriSonuc(
        ceviri_id=ceviri_id,
        cikti=cikti,
        kaynak_dil=girdi.kaynak_dil,
        hedef_dil=girdi.hedef_dil,
        model=model,
        sure=round(sure, 2),
        bitis=bitis,
    )


# ---------------------------------------------------------------------------
# Endpoint 2 — DOCX indir
# ---------------------------------------------------------------------------

@router.get("/api/ceviri/{ceviri_id}/docx")
async def ceviri_docx(ceviri_id: str, request: Request):
    """Daha önce yapılmış çeviriyi Word (.docx) olarak indirir."""
    import json as _json

    try:
        r = request.app.state.redis
        veri_ham = await r.get(f"ceviri:{ceviri_id}")
    except Exception:
        raise HTTPException(status_code=503, detail="İş kuyruğu bağlantısı kurulamadı.")

    if not veri_ham:
        raise HTTPException(status_code=404, detail="Çeviri bulunamadı veya süresi doldu.")

    veri = _json.loads(veri_ham)
    docx_bytes = _docx_olustur(
        cikti=veri["cikti"],
        kaynak_dil=veri["kaynak_dil"],
        hedef_dil=veri["hedef_dil"],
        metin_orijinal=veri["metin_orijinal"],
    )

    hedef = _dil_etiketi(veri["hedef_dil"])
    tarih = datetime.now(timezone.utc).strftime("%Y%m%d")
    dosya_adi = f"Ceviri_{hedef}_{tarih}.docx"

    return StreamingResponse(
        io.BytesIO(docx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{dosya_adi}"'},
    )
