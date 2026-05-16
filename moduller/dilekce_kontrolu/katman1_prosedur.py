"""
Jussi — Dilekçe Kontrolü Katman 1: HMK Prosedürel Kontrol

HMK md.119 kapsamında dava dilekçesinin 6 zorunlu unsurunu kontrol eder.
ChromaDB'den ilgili madde metni çekilir, Llama 3.3 70B ile değerlendirilir.

Kullanım:
    from moduller.dilekce_kontrolu.katman1_prosedur import prosedur_kontrol
    rapor = prosedur_kontrol(dilekce_metni)
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import chromadb
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# ---------------------------------------------------------------------------
# Sabitler
# ---------------------------------------------------------------------------

KOLEKSIYON_ADI = "hmk_koleksiyonu"
CHROMA_DIZIN   = Path(__file__).resolve().parents[2] / ".chromadb"
MODEL          = "together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo"

UNSURLAR = [
    {
        "id":      "taraf_bilgileri",
        "unsur":   "Taraf bilgileri (davacı/davalı ad, adres)",
        "hmk_ref": "HMK md. 119/1-b,ç",
        "arama":   "davacı davalı adı soyadı adresi taraf bilgileri",
    },
    {
        "id":      "mahkeme_dava_turu",
        "unsur":   "Mahkeme adı ve dava türü",
        "hmk_ref": "HMK md. 119/1-a",
        "arama":   "mahkemenin adı dava türü",
    },
    {
        "id":      "net_talep_deger",
        "unsur":   "Net talep ve dava değeri",
        "hmk_ref": "HMK md. 119/1-d",
        "arama":   "dava konusu değer talep sonuç",
    },
    {
        "id":      "delil_listesi",
        "unsur":   "Delil listesi",
        "hmk_ref": "HMK md. 119/1-f",
        "arama":   "deliller ispat araçları belge tanık",
    },
    {
        "id":      "imza",
        "unsur":   "İmza",
        "hmk_ref": "HMK md. 119/2",
        "arama":   "dilekçe imza vekil avukat",
    },
    {
        "id":      "tarih",
        "unsur":   "Tarih",
        "hmk_ref": "HMK md. 119/1",
        "arama":   "tarih dava dilekçesi",
    },
]

# ---------------------------------------------------------------------------
# ChromaDB
# ---------------------------------------------------------------------------

def _hmk_maddesi_cek(arama: str, n: int = 2) -> str:
    """ChromaDB'den ilgili HMK madde metnini çeker."""
    try:
        istemci = chromadb.PersistentClient(path=str(CHROMA_DIZIN))
        kol = istemci.get_collection(KOLEKSIYON_ADI)
        sonuc = kol.query(query_texts=[arama], n_results=n)
        parcalar = sonuc["documents"][0] if sonuc["documents"] else []
        return "\n\n".join(parcalar)[:1200]
    except Exception as e:
        return f"[ChromaDB erişim hatası: {e}]"


# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------

_SISTEM_PROMPT = """\
Sen Türk hukukunda uzman bir prosedür kontrolcüsüsün.
Avukatın hazırladığı dava dilekçesini 6 zorunlu unsur bakımından inceleyeceksin.
Yanıtını SADECE geçerli bir JSON dizisi olarak döndür, başka açıklama ekleme."""

_KULLANICI_PROMPT_SABLON = """\
Aşağıdaki dava dilekçesini HMK md.119 kapsamında analiz et.

## İlgili HMK Metni
{hmk_metni}

## Dilekçe
{dilekce}

## Görev
Her unsur için şu formatı kullan:
{{
  "unsur": "<unsur adı>",
  "durum": "YEŞİL" | "SARI" | "KIRMIZI",
  "aciklama": "<maksimum 100 karakter>",
  "hmk_maddesi": "<madde referansı>"
}}

Durum kuralları:
- YEŞİL: mevcut ve yeterli
- SARI: var ama eksik veya belirsiz
- KIRMIZI: yok veya ciddi sorun

Kontrol edilecek 6 unsur:
{unsur_listesi}

Sadece JSON dizisi döndür, başka hiçbir metin ekleme."""


def _llm_ile_kontrol(dilekce: str, hmk_metni: str) -> list[dict[str, Any]]:
    """Llama 3.3 70B ile 6 unsuru tek seferde değerlendirir."""
    try:
        from litellm import completion  # type: ignore
    except ImportError:
        raise RuntimeError("litellm kurulu değil: pip install litellm")

    api_key = os.getenv("TOGETHER_API_KEY")
    if not api_key:
        raise RuntimeError("TOGETHER_API_KEY .env'de bulunamadı")

    unsur_listesi = "\n".join(
        f'{i+1}. {u["unsur"]} ({u["hmk_ref"]})'
        for i, u in enumerate(UNSURLAR)
    )

    kullanici_mesaj = _KULLANICI_PROMPT_SABLON.format(
        hmk_metni=hmk_metni,
        dilekce=dilekce[:3000],
        unsur_listesi=unsur_listesi,
    )

    yanit = completion(
        model=MODEL,
        messages=[
            {"role": "system", "content": _SISTEM_PROMPT},
            {"role": "user",   "content": kullanici_mesaj},
        ],
        api_key=api_key,
        temperature=0.1,
        max_tokens=1024,
    )

    icerik = yanit.choices[0].message.content.strip()

    # JSON array'i çıkart — LLM bazen ```json ... ``` içine sarıyor
    eslesme = re.search(r"\[.*\]", icerik, re.DOTALL)
    if not eslesme:
        raise ValueError(f"LLM yanıtında JSON dizisi bulunamadı:\n{icerik[:300]}")

    return json.loads(eslesme.group(0))


# ---------------------------------------------------------------------------
# Fallback — LLM erişilemezse regex tabanlı basit kontrol
# ---------------------------------------------------------------------------

def _regex_kontrol(dilekce: str) -> list[dict[str, Any]]:
    """LLM yokken basit regex ile kaba kontrol."""
    d = dilekce.lower()
    sonuclar = []

    kontroller = [
        ("Taraf bilgileri (davacı/davalı ad, adres)", "HMK md. 119/1-b,ç",
         bool(re.search(r"davac[ıi]|daval[ıi]", d))),
        ("Mahkeme adı ve dava türü", "HMK md. 119/1-a",
         bool(re.search(r"mahkeme(si)?|hukuk mahkemesi|iş mahkemesi", d))),
        ("Net talep ve dava değeri", "HMK md. 119/1-d",
         bool(re.search(r"talep|sonuç|istem|tl\b|türk liras", d))),
        ("Delil listesi", "HMK md. 119/1-f",
         bool(re.search(r"delil|belge|tanık|bilirkişi", d))),
        ("İmza", "HMK md. 119/2",
         bool(re.search(r"imza|vekil|avukat", d))),
        ("Tarih", "HMK md. 119/1",
         bool(re.search(r"\d{1,2}[./]\d{1,2}[./]\d{2,4}", d))),
    ]

    for unsur_adi, madde, bulundu in kontroller:
        sonuclar.append({
            "unsur": unsur_adi,
            "durum": "YEŞİL" if bulundu else "KIRMIZI",
            "aciklama": ("Regex ile tespit edildi (LLM mevcut değil)"
                         if bulundu else "Tespit edilemedi (LLM mevcut değil)"),
            "hmk_maddesi": madde,
        })
    return sonuclar


# ---------------------------------------------------------------------------
# Ana fonksiyon
# ---------------------------------------------------------------------------

def prosedur_kontrol(dilekce_metni: str) -> dict[str, Any]:
    """HMK md.119 kapsamında dilekçenin 6 zorunlu unsurunu kontrol eder.

    Parameters
    ----------
    dilekce_metni:
        Ham dava dilekçesi metni.

    Returns
    -------
    dict
        {
            "ok": bool,
            "unsurlar": [ {unsur, durum, aciklama, hmk_maddesi}, ... ],
            "ozet": { "yesil": int, "sari": int, "kirmizi": int },
            "hata": str | None,
        }
    """
    if not dilekce_metni or not dilekce_metni.strip():
        return {"ok": False, "unsurlar": [], "ozet": {}, "hata": "Dilekçe metni boş."}

    # ChromaDB'den md.119 metnini çek (tüm unsurlar için ortak)
    hmk_metni = _hmk_maddesi_cek("dava dilekçesinin zorunlu unsurları içeriği")

    try:
        unsurlar = _llm_ile_kontrol(dilekce_metni, hmk_metni)
    except Exception as llm_hata:
        # LLM erişilemezse regex fallback
        unsurlar = _regex_kontrol(dilekce_metni)
        hata_notu = f"LLM hatası (regex fallback kullanıldı): {llm_hata}"
    else:
        hata_notu = None

    # Özet say
    ozet = {"YEŞİL": 0, "SARI": 0, "KIRMIZI": 0}
    for u in unsurlar:
        durum = u.get("durum", "SARI").upper()
        if durum in ozet:
            ozet[durum] += 1
        u["aciklama"] = (u.get("aciklama") or "")[:100]

    return {
        "ok": True,
        "unsurlar": unsurlar,
        "ozet": {"yesil": ozet["YEŞİL"], "sari": ozet["SARI"], "kirmizi": ozet["KIRMIZI"]},
        "hata": hata_notu,
    }


# ---------------------------------------------------------------------------
# CLI testi
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ORNEK_DILEKCE = """
    BAKIRKÖY ASLİYE HUKUK MAHKEMESİ'NE

    DAVACI    : [GİZLENDİ] — Adres: İstanbul
    DAVALI    : [GİZLENDİ] — Adres: İstanbul
    KONU      : Alacak davası — 50.000 TL
    DAVA DEĞERİ: 50.000 TL

    AÇIKLAMALAR:
    Davalı, davacıya olan 50.000 TL borcunu ödememektedir.

    DELİLLER: Sözleşme, banka kayıtları, tanık beyanı.

    SONUÇ: 50.000 TL alacağın dava tarihinden itibaren faiziyle tahsiline karar verilmesini
    saygıyla arz ve talep ederim.  15.05.2026

    Davacı Vekili
    Av. [GİZLENDİ]
    """

    import json as _json
    rapor = prosedur_kontrol(ORNEK_DILEKCE)
    ozet  = rapor["ozet"]
    print(f"\n{'='*55}")
    print(f"  KATMAN 1 — HMK PROSEDÜREL KONTROL")
    print(f"{'='*55}")
    print(f"  YEŞİL: {ozet['yesil']}  SARI: {ozet['sari']}  KIRMIZI: {ozet['kirmizi']}")
    if rapor.get("hata"):
        print(f"  ⚠ {rapor['hata']}")
    print()
    for u in rapor["unsurlar"]:
        sembol = {"YEŞİL": "✅", "SARI": "⚠️ ", "KIRMIZI": "❌"}.get(u["durum"], "?")
        print(f"  {sembol} {u['unsur']}")
        print(f"      {u['aciklama']}")
        print(f"      [{u['hmk_maddesi']}]")
