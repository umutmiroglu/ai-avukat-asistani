# tests/test_arabuluculuk.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


def test_arabuluculuk_modulu_yuklenebilir():
    """crews/arabuluculuk.py import edilebilmeli."""
    with patch("crews.arabuluculuk.Agent", MagicMock()), \
         patch("crews.arabuluculuk.Task", MagicMock()), \
         patch("crews.arabuluculuk.Crew", MagicMock()), \
         patch("crews.arabuluculuk.llm_analiz", MagicMock()):
        import crews.arabuluculuk
        assert hasattr(crews.arabuluculuk, "calistir")


def test_arabuluculuk_calistir_string_doner():
    """calistir() fonksiyonu string dönmeli."""
    mock_crew = MagicMock()
    mock_crew.kickoff.return_value = MagicMock()

    mock_task1 = MagicMock()
    mock_task1.output.raw = "## ARABULUCULUK BAŞVURUSU\nTest başvuru metni"
    mock_task2 = MagicMock()
    mock_task2.output.raw = "## MÜZAKERE STRATEJİSİ\nTest strateji"
    mock_task3 = MagicMock()
    mock_task3.output.raw = "## ANLAŞMA TUTANAĞI TASLAĞI\nTest tutanak"

    mock_crew.tasks = [mock_task1, mock_task2, mock_task3]

    with patch("crews.arabuluculuk.Agent", MagicMock()), \
         patch("crews.arabuluculuk.Task", MagicMock()), \
         patch("crews.arabuluculuk.Crew", return_value=mock_crew), \
         patch("crews.arabuluculuk.llm_analiz", MagicMock()):
        import crews.arabuluculuk as arb
        sonuc = arb.calistir(
            taraf1="Ali Yılmaz",
            taraf2="Veli Demir A.Ş.",
            anlasmazlik="Mal bedeli ödenmedi, 50.000 TRY alacak var",
            dal="ticaret",
        )
        assert isinstance(sonuc, str)
        assert len(sonuc) > 10


def test_arabuluculuk_endpoint_auth_zorunlu():
    """Auth olmadan 401 döndürmeli."""
    from fastapi.testclient import TestClient
    from app import app
    client = TestClient(app)
    r = client.post("/api/arabuluculuk", json={
        "taraf1": "Ali", "taraf2": "Veli", "anlasmazlik": "Alacak"
    })
    assert r.status_code == 401


def test_arabuluculuk_endpoint_bos_alan_400():
    """Boş anlasmazlik alanı 400 döndürmeli."""
    from fastapi.testclient import TestClient
    from app import app
    from auth import require_auth
    client = TestClient(app)

    app.dependency_overrides[require_auth] = lambda: "testuser"
    try:
        r = client.post("/api/arabuluculuk", json={
            "taraf1": "Ali", "taraf2": "Veli", "anlasmazlik": ""
        })
        assert r.status_code == 400
    finally:
        app.dependency_overrides.pop(require_auth, None)


def test_arabuluculuk_endpoint_job_id_doner():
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
            r = client.post("/api/arabuluculuk", json={
                "taraf1": "Ali Yılmaz",
                "taraf2": "Veli Demir A.Ş.",
                "anlasmazlik": "50.000 TRY mal bedeli alacağı",
                "dal": "ticaret",
            })
        assert r.status_code == 202
        assert "job_id" in r.json()
    finally:
        app.dependency_overrides.pop(require_auth, None)
