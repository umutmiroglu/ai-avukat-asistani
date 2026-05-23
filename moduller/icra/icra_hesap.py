"""
icra_hesap.py — İcra takip için deterministik hesaplama motoru.

LLM kullanılmaz — tüm hesaplamalar saf Python.
Kaynak: 3095 Sayılı Kanun Uygulamasına İlişkin Tebliğ (yasal faiz oranları)
"""
from datetime import date
from typing import TypedDict


def gun_sayisi_hesapla(baslangic: date, bitis: date) -> int:
    """İki tarih arasındaki gün sayısını döner."""
    return (bitis - baslangic).days


def yasal_faiz_hesapla(
    anapara: float,
    faiz_orani: float,  # Yıllık oran, örn: 0.09 = %9
    baslangic: date,
    bitis: date,
) -> float:
    """
    Basit faiz hesaplar.
    Formül: Faiz = Anapara × Oran × (Gün / 365)
    """
    gun = gun_sayisi_hesapla(baslangic, bitis)
    return round(anapara * faiz_orani * (gun / 365), 2)


class AlacakOzeti(TypedDict):
    anapara: float
    faiz: float
    toplam: float
    faiz_orani: float
    sure_gun: int


def toplam_alacak_hesapla(
    anapara: float,
    faiz_orani: float,
    baslangic: date,
    bitis: date,
) -> AlacakOzeti:
    """Anapara + faiz = toplam alacak özeti döner."""
    faiz = yasal_faiz_hesapla(anapara, faiz_orani, baslangic, bitis)
    return {
        "anapara": anapara,
        "faiz": faiz,
        "toplam": round(anapara + faiz, 2),
        "faiz_orani": faiz_orani,
        "sure_gun": gun_sayisi_hesapla(baslangic, bitis),
    }


# Türkiye yasal faiz oranları (2024-2025 itibarıyla)
# Kaynak: TCMB ve 3095 Sayılı Kanun
YASAL_FAIZ_ORANLARI = {
    "ticari_temerrut": 0.24,   # Ticari alacaklarda temerrüt faizi
    "genel_temerrut": 0.12,    # Genel temerrüt faizi
    "yasal_faiz": 0.09,        # Yasal faiz
}
