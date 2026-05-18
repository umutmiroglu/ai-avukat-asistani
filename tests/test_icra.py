# tests/test_icra.py
from datetime import date
import pytest


def test_yasal_faiz_hesapla():
    """Yasal faiz doğru hesaplanmalı."""
    from icra_hesap import yasal_faiz_hesapla

    # 10.000 TRY, %9 yıllık, 365 gün
    sonuc = yasal_faiz_hesapla(
        anapara=10_000,
        faiz_orani=0.09,
        baslangic=date(2025, 1, 1),
        bitis=date(2026, 1, 1),
    )
    assert abs(sonuc - 900.0) < 1.0, f"Beklenen ~900, gelen {sonuc}"


def test_toplam_alacak_hesapla():
    """Toplam alacak (anapara + faiz) doğru hesaplanmalı."""
    from icra_hesap import toplam_alacak_hesapla

    sonuc = toplam_alacak_hesapla(
        anapara=50_000,
        faiz_orani=0.09,
        baslangic=date(2025, 6, 1),
        bitis=date(2026, 6, 1),
    )
    assert sonuc["anapara"] == 50_000
    assert abs(sonuc["faiz"] - 4500.0) < 5.0
    assert abs(sonuc["toplam"] - 54_500.0) < 5.0


def test_temerrut_faizi():
    """Temerrüt faizi yasal faizden yüksek olmalı."""
    from icra_hesap import yasal_faiz_hesapla

    yasal = yasal_faiz_hesapla(10_000, 0.09, date(2025, 1, 1), date(2026, 1, 1))
    temerrut = yasal_faiz_hesapla(10_000, 0.12, date(2025, 1, 1), date(2026, 1, 1))
    assert temerrut > yasal


def test_gun_sayisi_dogru():
    """Gün sayısı doğru hesaplanmalı."""
    from icra_hesap import gun_sayisi_hesapla

    assert gun_sayisi_hesapla(date(2025, 1, 1), date(2025, 1, 31)) == 30
    assert gun_sayisi_hesapla(date(2025, 1, 1), date(2026, 1, 1)) == 365
