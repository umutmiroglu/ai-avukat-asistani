# tests/test_llm_upgrade.py
"""
Llama 4 Maverick ile Türkçe structured output compliance testleri.
Bu testler gerçek API çağrısı yapar — TOGETHERAI_API_KEY gerekli.
Ortam değişkeni test_key ise skip edilir.
"""
import os
import pytest

MAVERICK_ID = "together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8"

has_api_key = pytest.mark.skipif(
    not os.getenv("TOGETHERAI_API_KEY") or os.getenv("TOGETHERAI_API_KEY") == "test_key",
    reason="Gercek TOGETHERAI_API_KEY gerekli",
)

GECERLI_DALLAR = {"tuketici", "is", "aile", "ticaret", "icra", "ceza"}


@has_api_key
def test_maverick_dal_siniflandirma():
    """Maverick, tüketici davasını 'tuketici' olarak sınıflandırmalı."""
    from crewai import LLM
    llm = LLM(model=MAVERICK_ID, temperature=0.1)

    yanit = llm.call([{
        "role": "user",
        "content": (
            "Türk hukuk dalları: tuketici, is, aile, ticaret, icra, ceza\n"
            "Sadece uygun dal adını yaz.\n"
            "Dava: Satın aldığım ürün ayıplı çıktı, para iadesi istiyorum."
        )
    }])

    # _normalize_anahtar mantığı: iki nokta varsa önce gelen kısım
    anahtar = yanit.split(":")[0].strip().lower().replace(" ", "_")
    assert anahtar in GECERLI_DALLAR, f"Bilinmeyen dal: {anahtar!r}"
    assert anahtar == "tuketici", f"Yanlis siniflandirma: {anahtar!r}"


@has_api_key
def test_maverick_is_hukuku():
    """İş davası 'is' olarak sınıflandırılmalı."""
    from crewai import LLM
    llm = LLM(model=MAVERICK_ID, temperature=0.1)

    yanit = llm.call([{
        "role": "user",
        "content": (
            "Türk hukuk dalları: tuketici, is, aile, ticaret, icra, ceza\n"
            "Sadece uygun dal adını yaz.\n"
            "Dava: İşten çıkarıldım, kıdem tazminatımı almak istiyorum."
        )
    }])

    anahtar = yanit.split(":")[0].strip().lower().replace(" ", "_")
    assert anahtar == "is", f"Yanlis siniflandirma: {anahtar!r}"


@has_api_key
def test_maverick_turkce_yasal_metin_uretir():
    """Maverick Türkçe hukuki metin üretebilmeli."""
    from crewai import LLM
    llm = LLM(model=MAVERICK_ID, temperature=0.2)

    yanit = llm.call([{
        "role": "user",
        "content": (
            "Aşağıdaki dava için kısa bir hukuki analiz yaz (3-4 cümle, Türkçe):\n"
            "Dava: Kiracı 3 aydır kira ödemiyor, tahliye istiyorum."
        )
    }])

    # Türkçe karakter var mı?
    turkce_karakterler = set("çğışöüÇĞİŞÖÜ")
    assert any(c in yanit for c in turkce_karakterler), \
        "Yanıt Türkçe karakter içermiyor"
    assert len(yanit) > 100, "Yanıt çok kısa"
