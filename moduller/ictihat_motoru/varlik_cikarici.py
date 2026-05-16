"""
Jussi — İçtihat Motoru: Türk Hukuku Varlık Çıkarıcı

LexNLP'nin dil-bağımsız regex yaklaşımını Türk hukuku için uygular.
Python 3.12 ile uyumlu; isteğe bağlı spaCy entegrasyonu mevcuttur.

Çıkardığı varlıklar
-------------------
- tarihler        : DD.MM.YYYY ve YYYY-MM-DD biçimleri
- esas_karar_no   : 2024/1234 E. / K. formatı
- para_miktarlari : TL cinsinden tutarlar
- mahkemeler      : Yargıtay + BAM + ilk derece mahkeme adları
- yasal_ref       : Kanun numaraları ve madde atıfları
- sure_ifadeleri  : "5 yıllık", "30 günlük" vb.
- taraf_rolleri   : davacı / davalı bağlamı
"""

from __future__ import annotations

import re
from typing import Any

try:
    import spacy  # type: ignore
    _SPACY_MEVCUT = True
except ImportError:
    _SPACY_MEVCUT = False

# ---------------------------------------------------------------------------
# Derlenmis desenler
# ---------------------------------------------------------------------------

_TARIH = re.compile(
    r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b"   # DD.MM.YYYY
    r"|\b(\d{4})-(\d{2})-(\d{2})\b"             # YYYY-MM-DD
)

_ESAS_KARAR = re.compile(
    r"\b(\d{4})/(\d+)\s*(E\.|K\.)"
)

_PARA = re.compile(
    r"\b\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{2})?\s*TL\b"
)

_MAHKEME = re.compile(
    r"(?:"
    r"Yargıtay\s+(?:Hukuk\s+Genel\s+Kurulu|Ceza\s+Genel\s+Kurulu|\d+\.\s+(?:Hukuk|Ceza)\s+Dairesi)"
    r"|(?:İstanbul|Ankara|İzmir|Konya|Antalya|Bursa|Adana|Gaziantep|Sakarya|Kocaeli|Bakırköy)"
    r"\s+(?:"
    r"Bölge\s+Adliye\s+Mahkemesi\s+\d+\.\s+Hukuk\s+Dairesi"
    r"|\d+\.\s+(?:İş|Asliye\s+(?:Hukuk|Ticaret)|Ticaret|Aile|İdare)\s+Mahkemesi"
    r")"
    r")"
)

_KANUN = re.compile(
    r"\b(?:"
    r"\d+\s+sayılı\s+[A-ZÇĞİÖŞÜ][A-Za-zÇĞİÖŞÜçğışöü\s]{2,40}(?=\s|$|[,;.(])"
    r"|(?:HMK|TMK|TBK|İşK|BK|CMK|İYUK|VUK|KVK|KVKK)"
    r"(?:\s+(?:m\.|md\.|madde)\s*\d+(?:/\d+)?)?"
    r"|(?:4857|6100|6098|1475|4721|5237|2577|6698|2942|6356|5510|7036)"
    r"(?:\s+sayılı)?"
    r"(?:\s+(?:Kanun(?:un)?|Kanun\s+Hükmünde\s+Kararname))?"
    r"(?:\s+(?:m\.|md\.|madde)\s*\d+(?:/\d+)?)?"
    r")"
)

_SURE = re.compile(
    r"\b\d+\s*(?:yıl(?:lık)?|ay(?:lık)?|gün(?:lük)?|hafta(?:lık)?)\b",
    re.IGNORECASE,
)

_TARAF = re.compile(
    r"\b(davacı|davalı|temyiz\s+eden|temyiz\s+edilen|istinaf\s+eden|"
    r"vekili|müvekkil(?:i)?|işveren|işçi|borçlu|alacaklı)\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Çıkarma fonksiyonları
# ---------------------------------------------------------------------------

def _tarihleri_cikart(metin: str) -> list[str]:
    sonuclar: list[str] = []
    for m in _TARIH.finditer(metin):
        g = m.groups()
        if g[0]:
            sonuclar.append(f"{g[0].zfill(2)}.{g[1].zfill(2)}.{g[2]}")
        else:
            sonuclar.append(f"{g[5]}.{g[4]}.{g[3]}")
    return sorted(set(sonuclar))


def _dosya_numaralarini_cikart(metin: str) -> list[str]:
    return sorted({
        f"{m.group(1)}/{m.group(2)} {m.group(3).rstrip('.')}"
        for m in _ESAS_KARAR.finditer(metin)
    })


def _para_miktarlarini_cikart(metin: str) -> list[str]:
    return sorted(set(_PARA.findall(metin)))


def _mahkemeleri_cikart(metin: str) -> list[str]:
    return sorted(set(_MAHKEME.findall(metin)))


def _yasal_referanslari_cikart(metin: str) -> list[str]:
    ham = [m.group(0).strip() for m in _KANUN.finditer(metin)]
    return sorted({r for r in ham if len(r) > 2})


def _sure_ifadelerini_cikart(metin: str) -> list[str]:
    return sorted(set(_SURE.findall(metin)))


def _taraf_rollerini_cikart(metin: str) -> dict[str, int]:
    sayac: dict[str, int] = {}
    for m in _TARAF.finditer(metin):
    	rol = m.group(0).lower().strip()
    	sayac[rol] = sayac.get(rol, 0) + 1
    return dict(sorted(sayac.items(), key=lambda x: -x[1]))


def _spacy_ner(metin: str, model: str = "xx_ent_wiki_sm") -> list[dict[str, str]]:
    if not _SPACY_MEVCUT:
        return []
    try:
        nlp = spacy.load(model)
        doc = nlp(metin[:100_000])
        return [
            {"metin": ent.text, "etiket": ent.label_, "baslangic": ent.start_char, "bitis": ent.end_char}
            for ent in doc.ents
        ]
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Ana fonksiyon
# ---------------------------------------------------------------------------

def varlik_cikart(
    metin: str,
    *,
    spacy_model: str | None = None,
) -> dict[str, Any]:
    """Karar metninden yapılandırılmış varlıkları çıkarır.

    Parameters
    ----------
    metin:
        Ham veya KVKK-maskeli karar metni.
    spacy_model:
        Yüklü bir spaCy model adı (örn. ``"xx_ent_wiki_sm"``).
        ``None`` ise spaCy atlanır.

    Returns
    -------
    dict
        ``ok``, ``varlik_sayisi`` ve kategori bazında listeleri içerir.
    """
    tarihler       = _tarihleri_cikart(metin)
    dosya_no       = _dosya_numaralarini_cikart(metin)
    para           = _para_miktarlarini_cikart(metin)
    mahkemeler     = _mahkemeleri_cikart(metin)
    yasal_ref      = _yasal_referanslari_cikart(metin)
    sure           = _sure_ifadelerini_cikart(metin)
    taraf_rolleri  = _taraf_rollerini_cikart(metin)
    spacy_ner      = _spacy_ner(metin, spacy_model) if spacy_model else []

    toplam = (
        len(tarihler) + len(dosya_no) + len(para)
        + len(mahkemeler) + len(yasal_ref) + len(sure)
        + len(taraf_rolleri) + len(spacy_ner)
    )

    return {
        "ok": True,
        "varlik_sayisi": toplam,
        "tarihler": tarihler,
        "esas_karar_no": dosya_no,
        "para_miktarlari": para,
        "mahkemeler": mahkemeler,
        "yasal_referanslar": yasal_ref,
        "sure_ifadeleri": sure,
        "taraf_rolleri": taraf_rolleri,
        "spacy_ner": spacy_ner,
    }


# ---------------------------------------------------------------------------
# CLI testi
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ORNEK = """
    9. Hukuk Dairesi  2025/9932 E., 2026/991 K.  |  09.02.2026

    MAHKEME: İzmir Bölge Adliye Mahkemesi 15. Hukuk Dairesi (2025/1364 E., 2025/1753 K.)
    İLK DERECE: İzmir 18. İş Mahkemesi (2024/383 E., 2025/215 K.)

    Davacı, 18.09.2009-30.06.2022 tarihleri arasında davalı [GİZLENDİ] bünyesinde
    kesintisiz çalışmıştır. 4857 sayılı İş Kanunu m.120 ve 1475 sayılı Kanun m.14
    uyarınca 5 yıllık zamanaşımı uygulanır. TBK m.147/1 gereği fesih tarihinden
    itibaren süre başlar. 6100 sayılı HMK 370/1 hükmü uyarınca karar ONANMIŞTIR.

    Kıdem tazminatı: 245.800,50 TL | İhbar tazminatı: 38.200,00 TL
    Yıllık izin: 12.450,00 TL | Ödenen: 167.500,00 TL

    Davalı vekili 30 günlük sürede temyize başvurmuş, Yargıtay temyiz talebini
    reddetmiştir. İşe iade başvurusu 17.07.2024, fesih 22.07.2024 tarihlidir.
    """

    import json
    sonuc = varlik_cikart(ORNEK)
    print(f"[Jussi] Varlık çıkarıcı — toplam: {sonuc['varlik_sayisi']}\n")
    for kategori, degerler in sonuc.items():
        if kategori in ("ok", "varlik_sayisi", "spacy_ner"):
            continue
        if degerler:
            print(f"[{kategori.upper()}]")
            if isinstance(degerler, dict):
                for k, v in degerler.items():
                    print(f"  {k}: {v}x")
            else:
                for d in degerler:
                    print(f"  • {d}")
