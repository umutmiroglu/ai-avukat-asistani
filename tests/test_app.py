# tests/test_app.py
"""app.py form parsing ve endpoint testleri."""
import os
os.environ["GROQ_API_KEY"] = "test"
os.environ["GEMINI_API_KEY"] = "test"
os.environ["OPENAI_API_KEY"] = "NA"

from unittest.mock import patch, MagicMock


def test_dava_girdi_alanlari():
    """DavaGirdi 6 alan icermeli."""
    with patch("router.Router"):
        from app import DavaGirdi
        girdi = DavaGirdi(
            davaci="Ali Veli, 1000 TL",
            davali="Satici A.S.",
            olay_ozeti="Telefon bozuldu",
            talep="Ucretsiz onarim",
            deliller="Goruntu kaydi",
            karsi_taraf_argumanlari="Dusturme hasari",
        )
        assert girdi.davaci == "Ali Veli, 1000 TL"
        assert girdi.karsi_taraf_argumanlari == "Dusturme hasari"


def test_dava_metni_birlestirme():
    """6 alan dava_metni stringine dogru birlestirilmeli."""
    with patch("router.Router"):
        from app import _alanlari_birlestir
        metin = _alanlari_birlestir(
            davaci="Ali Veli",
            davali="Satici",
            olay_ozeti="Telefon bozuldu",
            talep="Iade",
            deliller="Fotograf",
            karsi_taraf_argumanlari="Normal asınma",
        )
        assert "DAVACI" in metin
        assert "Ali Veli" in metin
        assert "DAVALI" in metin
        assert "Normal asınma" in metin


def test_bos_alan_400_dondurmeli():
    """Bos alan gonderilirse 400 donmeli."""
    from fastapi.testclient import TestClient
    with patch("router.Router"):
        from app import app
        client = TestClient(app)
        resp = client.post("/api/dava", json={
            "davaci": "",
            "davali": "X",
            "olay_ozeti": "Y",
            "talep": "Z",
            "deliller": "W",
            "karsi_taraf_argumanlari": "V",
        })
        assert resp.status_code == 400


def test_adim_ekle_job_gunceller():
    """_adim_ekle bir mesajı job'ın adimlar listesine ekler."""
    from app import _adim_ekle, _jobs, _jobs_lock
    job_id = "test-adim-123"
    with _jobs_lock:
        _jobs[job_id] = {"adimlar": [], "durum": "isleniyor"}
    _adim_ekle(job_id, "Test adımı")
    with _jobs_lock:
        result = _jobs[job_id]["adimlar"]
    assert result == ["Test adımı"]
    # Cleanup
    with _jobs_lock:
        del _jobs[job_id]
