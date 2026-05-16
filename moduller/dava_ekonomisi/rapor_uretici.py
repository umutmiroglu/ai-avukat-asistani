"""
Jussi — Dava Ekonomisi: Finansal Hesaplama + AI Rapor Üretici

hesapla()     → nominal/reel değer, alım gücü kaybı, yatırım alternatifleri
rapor_olustur() → Llama 3.3 70B ile profesyonel "Adalet Maliyeti Raporu"
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import litellm
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

MODEL = "together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo"
VARSAYILAN_HUKUKI_FAIZ = 9.0


def _format_para(tutar: float) -> str:
    abs_v = abs(tutar)
    if abs_v >= 1_000_000:
        return f"₺{abs_v / 1_000_000:.2f}M"
    if abs_v >= 1_000:
        return f"₺{abs_v / 1_000:.1f}B"
    return f"₺{round(abs_v):,}".replace(",", ".")


def hesapla(
    talep: float,
    sure_yil: float,
    yasal_faiz: float,
    piyasa_verileri: dict[str, Any],
) -> dict[str, Any]:
    """
    talep          : Ana para (TRY)
    sure_yil       : Dava süresi (yıl, kesirli olabilir)
    yasal_faiz     : Yıllık yasal faiz oranı (%)
    piyasa_verileri: tum_oranlari_getir()["veriler"] çıktısı

    Döner: {talep, sure_yil, yasal_faiz, nominal_deger, reel_deger,
            alim_gucu_kaybi_yuzde, avg_enflasyon, alternatifler, en_iyi_alternatif}
    """
    import math

    # Nominal değer (bileşik faiz)
    nominal_deger = talep * (1 + yasal_faiz / 100) ** sure_yil

    # TÜFE tahmini: USDTRY CAGR × 0.85 (kaba yaklaşım; EVDS yoksa)
    avg_enflasyon = 30.0
    if usdtry := piyasa_verileri.get("usdtry"):
        avg_enflasyon = round(usdtry["cagr"] * 0.85, 2)

    reel_deger = talep * (1 + avg_enflasyon / 100) ** sure_yil
    alim_gucu_kaybi = (nominal_deger / reel_deger - 1) * 100

    # Yatırım alternatifleri
    alternatifler: list[dict[str, Any]] = []
    for isim, key in [("BIST100", "bist"), ("Altın", "altin"), ("Gümüş", "gumus"), ("Bitcoin", "btc")]:
        veri = piyasa_verileri.get(key)
        if veri and "cagr" in veri:
            cagr = veri["cagr"]
            gelecek_deger = talep * (1 + cagr / 100) ** sure_yil
            alternatifler.append({"isim": isim, "cagr": cagr, "gelecek_deger": round(gelecek_deger, 2)})

    alternatifler.sort(key=lambda x: x["cagr"], reverse=True)
    en_iyi = alternatifler[0] if alternatifler else None

    return {
        "talep": talep,
        "sure_yil": sure_yil,
        "yasal_faiz": yasal_faiz,
        "nominal_deger": round(nominal_deger, 2),
        "reel_deger": round(reel_deger, 2),
        "alim_gucu_kaybi_yuzde": round(alim_gucu_kaybi, 1),
        "avg_enflasyon": avg_enflasyon,
        "alternatifler": alternatifler,
        "en_iyi_alternatif": en_iyi,
    }


def rapor_olustur(hesap: dict[str, Any]) -> dict[str, Any]:
    """Hesap verilerinden Llama ile Türkçe Adalet Maliyeti Raporu üretir."""
    api_key = os.getenv("TOGETHER_API_KEY")
    en_iyi = hesap.get("en_iyi_alternatif")

    prompt = f"""Sen Jussi platformunun yapay zeka hukuki analistsin. \
Türkçe, profesyonel "Adalet Maliyeti Raporu" yaz. Hedef kitle: avukatlar ve şirket hukuk birimleri.

VERİ:
- Ana Para: {_format_para(hesap['talep'])}
- Dava Süresi: {hesap['sure_yil']} yıl
- Yasal Faiz: %{hesap['yasal_faiz']}
- TÜFE 10Y Ortalaması: %{hesap['avg_enflasyon']:.2f}
- Nominal Değer (faizli): {_format_para(hesap['nominal_deger'])}
- Reel Değer (enflasyon düşürülmüş): {_format_para(hesap['reel_deger'])}
- Alım Gücü Kaybı: %{hesap['alim_gucu_kaybi_yuzde']:.1f}
- En İyi Yatırım Alternatifi: {en_iyi['isim'] if en_iyi else '—'} \
(%{en_iyi['cagr']:.1f} CAGR, {_format_para(en_iyi['gelecek_deger']) if en_iyi else '—'})

Her başlık için 3-4 cümle yaz:
1. YÖNETİCİ ÖZETİ
2. ENFLASYONUN GİZLİ ETKİSİ
3. YASAL FAİZ: GÖRÜNÜR KAZANÇ, GERÇEK KAYIP
4. FIRSAT MALİYETİ ANALİZİ
5. AKILLI ÇÖZÜM STRATEJİSİ
6. SONUÇ"""

    try:
        yanit = litellm.completion(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            api_key=api_key,
            temperature=0.4,
            max_tokens=1500,
        )
        rapor_metni = yanit.choices[0].message.content or "Rapor oluşturulamadı."
        return {"ok": True, "rapor": rapor_metni}
    except Exception as exc:
        return {"ok": False, "hata": str(exc)}
