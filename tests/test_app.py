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
    from unittest.mock import AsyncMock
    from fastapi.testclient import TestClient

    # Redis ve ARQ bağlantıları AsyncMock ile taklit edilir (lifespan aclose() await'e ihtiyaç duyar)
    mock_redis = AsyncMock()
    mock_redis.incr = AsyncMock(return_value=1)   # RateLimitMiddleware int karşılaştırması için
    mock_redis.expire = AsyncMock(return_value=1)
    mock_arq = AsyncMock()

    with patch("router.Router"), \
         patch("app.aioredis.from_url", return_value=mock_redis), \
         patch("app.create_pool", new=AsyncMock(return_value=mock_arq)):
        from app import app
        from auth import create_token
        token = create_token("test")
        with TestClient(app) as client:
            resp = client.post("/api/dava", json={
                "davaci": "",
                "davali": "X",
                "olay_ozeti": "Y",
                "talep": "Z",
                "deliller": "W",
                "karsi_taraf_argumanlari": "V",
            }, headers={"Authorization": f"Bearer {token}"})
            assert resp.status_code == 400


def test_jobs_modulu_importlanabilir():
    """jobs.py modülü hatasız import edilebilmeli."""
    import importlib
    mod = importlib.import_module("jobs")
    assert hasattr(mod, "WorkerSettings")
    assert hasattr(mod, "process_job")
