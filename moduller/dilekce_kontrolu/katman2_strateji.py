"""
Jussi — Dilekçe Kontrolü Katman 2: Stratejik Analiz

Üç stratejik boyutu değerlendirir:
  1. Zamanaşımı riski   — tarih + dava konusu → TBK/HMK lookup
  2. Aleyhe emsal       — yargi-mcp araması → davacı aleyhine kararlar
  3. Karşı argümanlar   — Llama 3.3 70B karşı taraf simülasyonu

KVKK: ham dilekçe metni Together.ai'ye gönderilmeden önce maskelenir;
log'a, hata mesajına veya döndürülen dict'e ham metin asla yazılmaz.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from moduller.ictihat_motoru.varlik_cikarici import _tarihleri_cikart
from moduller.ictihat_motoru.yargi_arama import emsal_getir, _kvkk_anonimlestir

# ---------------------------------------------------------------------------
# Zamanaşımı lookup tablosu (TBK + İş K. + HMK temel süreler)
# ---------------------------------------------------------------------------

_ZAMANASIMI_TABLOSU: list[dict[str, Any]] = [
    {"anahtar": ["kıdem tazminatı", "ihbar tazminatı"],        "sure_yil": 5,  "kaynak": "İş K. + TBK md.147"},
    {"anahtar": ["fazla mesai", "fazla çalışma", "ücret"],     "sure_yil": 5,  "kaynak": "TBK md.147"},
    {"anahtar": ["kira", "kira alacağı"],                      "sure_yil": 5,  "kaynak": "TBK md.147"},
    {"anahtar": ["tazminat", "haksız fiil", "zarar"],          "sure_yil": 2,  "kaynak": "TBK md.72 (öğrenmeden 2, fiilin üzerinden 10 yıl)"},
    {"anahtar": ["alacak", "borç", "senet", "çek"],            "sure_yil": 10, "kaynak": "TBK md.146"},
    {"anahtar": ["miras", "veraset"],                          "sure_yil": 10, "kaynak": "TMK md.639"},
    {"anahtar": ["boşanma", "nafaka", "velayet"],              "sure_yil": 10, "kaynak": "TMK / HMK"},
    {"anahtar": ["itiraz", "iptal", "idare"],                  "sure_yil": 1,  "kaynak": "İYUK md.7 (60 gün dava açma)"},
    {"anahtar": ["ceza", "şikayet"],                           "sure_yil": 8,  "kaynak": "TCK md.66 (genel)"},
]

_VARSAYILAN_SURE = {"sure_yil": 10, "kaynak": "TBK md.146 (genel zamanaşımı)"}


def _zamanasimi_bul(dava_konusu: str) -> dict[str, Any]:
    konu = dava_konusu.lower()
    for kural in _ZAMANASIMI_TABLOSU:
        if any(a in konu for a in kural["anahtar"]):
            return kural
    return _VARSAYILAN_SURE


def _zamanasimi_hesapla(dilekce_metni: str, dava_konusu: str) -> dict[str, Any]:
    """Dilekçedeki en eski tarihi bul, zamanaşımı riskini hesapla."""
    tarihler = _tarihleri_cikart(dilekce_metni)
    kural = _zamanasimi_bul(dava_konusu)
    sure_yil: int = kural["sure_yil"]
    kaynak: str = kural["kaynak"]

    if not tarihler:
        return {
            "risk": True,
            "aciklama": (
                f"Dilekçede tarih bulunamadı — zamanaşımı hesaplanamıyor. "
                f"Dava konusu için {sure_yil} yıllık süre geçerli ({kaynak})."
            ),
            "sure": f"{sure_yil} yıl",
        }

    # En eski tarihi bul
    en_eski: date | None = None
    for t in tarihler:
        try:
            parcalar = re.split(r"[./]", t)
            gun, ay, yil = int(parcalar[0]), int(parcalar[1]), int(parcalar[2])
            d = date(yil, ay, gun)
            if en_eski is None or d < en_eski:
                en_eski = d
        except Exception:
            continue

    bugun = date.today()
    if en_eski is None:
        return {
            "risk": False,
            "aciklama": f"Tarih parse edilemedi. {sure_yil} yıllık süre geçerli ({kaynak}).",
            "sure": f"{sure_yil} yıl",
        }

    gecen_yil = (bugun - en_eski).days / 365.25
    kalan_yil = sure_yil - gecen_yil
    risk = kalan_yil < 0.5  # 6 aydan az kalmışsa risk

    if kalan_yil < 0:
        aciklama = (
            f"UYARI: Zamanaşımı süresi dolmuş olabilir! "
            f"En eski tarih {en_eski}, {sure_yil} yıllık süre {kaynak}. "
            f"Geçen süre: {gecen_yil:.1f} yıl."
        )
    elif risk:
        aciklama = (
            f"Dikkat: Zamanaşımına {kalan_yil:.1f} yıl kalmış ({kaynak}). "
            f"Acele edilmeli."
        )
    else:
        aciklama = (
            f"Zamanaşımı riski düşük. Kalan süre: {kalan_yil:.1f} yıl ({kaynak})."
        )

    return {
        "risk": risk or kalan_yil < 0,
        "aciklama": aciklama[:300],
        "sure": f"{sure_yil} yıl",
    }


# ---------------------------------------------------------------------------
# Aleyhe emsal taraması
# ---------------------------------------------------------------------------

_ALEYHE_KELIMELER = [
    "reddedildi", "reddine", "kabul edilmedi", "bozuldu", "davacı aleyhine",
    "hükmün bozulmasına", "davanın reddine", "kaldırılmasına", "aleyhinde",
    "ispat edemedi", "ispatlayamadı", "yerinde görülmedi",
]


def _aleyhe_mi(ozet: str) -> bool:
    ozet_lower = ozet.lower()
    return any(k in ozet_lower for k in _ALEYHE_KELIMELER)


def _aleyhe_emsal_ara(dava_konusu: str) -> list[dict[str, str]]:
    """yargi-mcp ile arama yap, aleyhe kararları filtrele."""
    try:
        rapor = emsal_getir(
            sorgu=dava_konusu,
            sayfa_boyutu=10,
            sikilastirma=True,
        )
    except Exception as e:
        return [{"baslik": "Arama hatası", "ozet": str(e)[:100], "tarih": ""}]

    if not rapor.get("ok") or not rapor.get("kararlar"):
        return []

    aleyhe: list[dict[str, str]] = []
    for k in rapor["kararlar"]:
        ozet = k.get("ozet", "")
        if _aleyhe_mi(ozet):
            aleyhe.append({
                "baslik": (
                    f"{k.get('daire', '?')} — "
                    f"E. {k.get('esas_no', '?')} / K. {k.get('karar_no', '?')}"
                ),
                "ozet": ozet[:200],
                "tarih": k.get("karar_tarihi", ""),
            })
        if len(aleyhe) >= 3:
            break

    return aleyhe


# ---------------------------------------------------------------------------
# Karşı taraf argümanları (Llama 3.3 70B)
# ---------------------------------------------------------------------------

_KARSIT_SISTEM = (
    "Sen deneyimli bir Türk hukuk avukatısın. "
    "Karşı tarafın avukatı olarak düşün ve dilekçenin zayıf noktalarını tespit et. "
    "Yanıtını SADECE geçerli JSON dizisi olarak döndür."
)

_KARSIT_SABLON = """\
Aşağıdaki dava dilekçesi (kişisel veriler maskelenmiştir) için karşı taraf avukatı olarak \
en güçlü 3 savunma argümanını belirle.

Dava konusu: {dava_konusu}

Dilekçe özeti (KVKK maskeli):
{maskeli_ozet}

Yanıt formatı — SADECE JSON dizisi, başka hiçbir metin ekleme:
["<argüman 1>", "<argüman 2>", "<argüman 3>"]

Her argüman maksimum 150 karakter olsun. Türkçe yaz."""


def _karsi_arguman_uret(dilekce_metni: str, dava_konusu: str) -> list[str]:
    """Maskelenmiş dilekçeyi LLM'e gönderir, karşı argümanları alır."""
    try:
        from litellm import completion  # type: ignore
    except ImportError:
        return ["litellm kurulu değil."]

    api_key = os.getenv("TOGETHER_API_KEY")
    if not api_key:
        return ["TOGETHER_API_KEY bulunamadı."]

    # KVKK: ham metin yerine maskeli + kısaltılmış özet gönder
    maskeli = _kvkk_anonimlestir(dilekce_metni, sikilastirma=True)
    maskeli_ozet = maskeli[:1500]  # token tasarrufu

    kullanici = _KARSIT_SABLON.format(
        dava_konusu=dava_konusu,
        maskeli_ozet=maskeli_ozet,
    )

    try:
        yanit = completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system",  "content": _KARSIT_SISTEM},
                {"role": "user",    "content": kullanici},
            ],
            api_key=api_key,
            temperature=0.2,
            max_tokens=512,
        )
        icerik = yanit.choices[0].message.content.strip()
        eslesme = re.search(r"\[.*?\]", icerik, re.DOTALL)
        if not eslesme:
            return [f"LLM yanıtı parse edilemedi: {icerik[:120]}"]
        argümanlar = json.loads(eslesme.group(0))
        return [str(a)[:150] for a in argümanlar[:3]]
    except Exception as e:
        return [f"LLM hatası: {str(e)[:120]}"]


# ---------------------------------------------------------------------------
# Ana fonksiyon
# ---------------------------------------------------------------------------

def strateji_analiz(dilekce_metni: str, dava_konusu: str) -> dict[str, Any]:
    """Dilekçenin stratejik risklerini analiz eder.

    Parameters
    ----------
    dilekce_metni:
        Ham dava dilekçesi. Together.ai'ye gönderilmeden KVKK maskelenir.
    dava_konusu:
        Kısa dava konusu açıklaması (ör. "kıdem tazminatı", "kira alacağı").

    Returns
    -------
    dict
        {
            "zamanasimi":     { risk, aciklama, sure },
            "aleyhe_emsaller": [ { baslik, ozet, tarih }, ... ],
            "karsi_argumanlar": [ str, str, str ],
            "hata": str | None,
        }
    """
    if not dilekce_metni or not dilekce_metni.strip():
        return {
            "zamanasimi": {"risk": False, "aciklama": "Dilekçe boş.", "sure": None},
            "aleyhe_emsaller": [],
            "karsi_argumanlar": [],
            "hata": "Dilekçe metni boş.",
        }

    zamanasimi   = _zamanasimi_hesapla(dilekce_metni, dava_konusu)
    aleyhe       = _aleyhe_emsal_ara(dava_konusu)
    karsi_arg    = _karsi_arguman_uret(dilekce_metni, dava_konusu)

    return {
        "zamanasimi":       zamanasimi,
        "aleyhe_emsaller":  aleyhe,
        "karsi_argumanlar": karsi_arg,
        "hata": None,
    }


# ---------------------------------------------------------------------------
# CLI testi
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ORNEK = """
    BAKIRKÖY ASLİYE İŞ MAHKEMESİ'NE

    DAVACI  : [GİZLENDİ] — İstanbul
    DAVALI  : [GİZLENDİ] — İstanbul
    KONU    : Kıdem tazminatı ve ihbar tazminatı alacağı

    Müvekkilim 15.03.2019 tarihinde işe başlamış, 10.01.2024 tarihinde
    işten çıkarılmıştır. Kıdem tazminatı ödenmemiştir.

    Sonuç: 85.000 TL kıdem tazminatının tahsiline karar verilmesini talep ederim.
    15.05.2026  — Av. [GİZLENDİ]
    """

    rapor = strateji_analiz(ORNEK, "kıdem tazminatı")

    print(f"\n{'='*55}")
    print("  KATMAN 2 — STRATEJİK ANALİZ")
    print(f"{'='*55}")

    z = rapor["zamanasimi"]
    print(f"\n⏱  ZAMANAŞIMI  (Risk: {'VAR ⚠️' if z['risk'] else 'YOK ✅'})")
    print(f"   {z['aciklama']}")
    print(f"   Yasal süre: {z['sure']}")

    print(f"\n⚖️  ALEYHE EMSAL ({len(rapor['aleyhe_emsaller'])} adet)")
    for e in rapor["aleyhe_emsaller"]:
        print(f"   • {e['baslik']} ({e['tarih']})")
        print(f"     {e['ozet'][:100]}")

    print(f"\n🛡️  KARŞI TARAF ARGÜMANLARI")
    for i, a in enumerate(rapor["karsi_argumanlar"], 1):
        print(f"   {i}. {a}")

    if rapor.get("hata"):
        print(f"\n⚠ {rapor['hata']}")
