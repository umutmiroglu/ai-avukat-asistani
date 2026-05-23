# tests/test_icra.py
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch
import pytest


def test_yasal_faiz_hesapla():
    """Yasal faiz doğru hesaplanmalı."""
    from moduller.icra.icra_hesap import yasal_faiz_hesapla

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
    from moduller.icra.icra_hesap import toplam_alacak_hesapla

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
    from moduller.icra.icra_hesap import yasal_faiz_hesapla

    yasal = yasal_faiz_hesapla(10_000, 0.09, date(2025, 1, 1), date(2026, 1, 1))
    temerrut = yasal_faiz_hesapla(10_000, 0.12, date(2025, 1, 1), date(2026, 1, 1))
    assert temerrut > yasal


def test_gun_sayisi_dogru():
    """Gün sayısı doğru hesaplanmalı."""
    from moduller.icra.icra_hesap import gun_sayisi_hesapla

    assert gun_sayisi_hesapla(date(2025, 1, 1), date(2025, 1, 31)) == 30
    assert gun_sayisi_hesapla(date(2025, 1, 1), date(2026, 1, 1)) == 365


def test_icra_modulu_yuklenebilir():
    """crews/icra.py import edilebilmeli."""
    with patch("crews.icra.Agent", MagicMock()), \
         patch("crews.icra.Task", MagicMock()), \
         patch("crews.icra.Crew", MagicMock()), \
         patch("crews.icra.llm_analiz", MagicMock()):
        import crews.icra
        assert hasattr(crews.icra, "calistir")


def test_icra_calistir_string_doner():
    """calistir() fonksiyonu string dönmeli."""
    mock_crew = MagicMock()
    mock_task1 = MagicMock()
    mock_task1.output.raw = "## İCRA TAKİP TALEBİ\nTest talep metni"
    mock_task2 = MagicMock()
    mock_task2.output.raw = "## HACİZ TALEPNAMESİ\nTest haciz metni"
    mock_crew.tasks = [mock_task1, mock_task2]

    with patch("crews.icra.Agent", MagicMock()), \
         patch("crews.icra.Task", MagicMock()), \
         patch("crews.icra.Crew", return_value=mock_crew), \
         patch("crews.icra.llm_analiz", MagicMock()):
        import crews.icra as icra_mod
        sonuc = icra_mod.calistir(
            alacakli="Ali Yılmaz",
            borçlu="Veli Demir",
            anapara=50000,
            faiz_baslangic=date(2024, 1, 1),
            takip_turu="ilamsiz",
        )
        assert isinstance(sonuc, str)
        assert len(sonuc) > 10


def test_icra_endpoint_auth_zorunlu():
    """Auth olmadan 401 döndürmeli."""
    from fastapi.testclient import TestClient
    from app import app
    client = TestClient(app)
    r = client.post("/api/icra", json={
        "alacakli": "Ali", "borclu": "Veli",
        "anapara": 50000, "faiz_baslangic": "2024-01-01",
    })
    assert r.status_code == 401


def test_icra_endpoint_job_id_doner():
    """Geçerli istek job_id döndürmeli."""
    from fastapi.testclient import TestClient
    from app import app
    from auth import require_auth
    client = TestClient(app)

    mock_arq = MagicMock()
    mock_arq.enqueue_job = AsyncMock(return_value=MagicMock())

    mock_redis = AsyncMock()
    mock_redis.hset = AsyncMock()
    mock_redis.expire = AsyncMock()

    app.dependency_overrides[require_auth] = lambda: "testuser"
    try:
        with patch("app.app.state", MagicMock(arq=mock_arq, redis=mock_redis)):
            r = client.post("/api/icra", json={
                "alacakli": "Ali Yılmaz",
                "borclu": "Veli Demir A.Ş.",
                "anapara": 50000,
                "faiz_baslangic": "2024-01-01",
                "takip_turu": "ilamsiz",
                "faiz_turu": "yasal_faiz",
            })
        assert r.status_code == 202
        assert "job_id" in r.json()
    finally:
        app.dependency_overrides.pop(require_auth, None)
