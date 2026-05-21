# tests/test_uyap_aktar.py
import io
import json
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    mock_redis = AsyncMock()
    mock_redis.incr = AsyncMock(return_value=1)   # RateLimitMiddleware int karşılaştırması için
    mock_redis.expire = AsyncMock(return_value=1)
    mock_arq = AsyncMock()
    with patch("router.Router"), \
         patch("app.aioredis.from_url", return_value=mock_redis), \
         patch("app.create_pool", new=AsyncMock(return_value=mock_arq)):
        from app import app
        with TestClient(app) as c:
            yield c


@pytest.fixture
def token():
    from auth import create_token
    return create_token("jussi")


def test_uyap_aktar_meta_zorunlu(client, token):
    """meta alanı olmadan 422 döner."""
    res = client.post(
        "/api/kasam/uyap-aktar",
        headers={"Authorization": f"Bearer {token}"},
        data={},
    )
    assert res.status_code == 422


def test_uyap_aktar_kasa_olusturur(client, token):
    """Geçerli meta + PDF ile yeni kasa oluşturur."""
    meta = json.dumps({
        "esas_no": "2024/9999",
        "mahkeme": "Test Mahkemesi",
        "davaci": "[TC_KIMLIK_01]",
        "davali": "Test AŞ",
        "dava_turu": "Tüketici",
        "durusma_tar": "",
    })
    pdf_icerik = b"%PDF-1.4 test pdf content"
    res = client.post(
        "/api/kasam/uyap-aktar",
        headers={"Authorization": f"Bearer {token}"},
        data={"meta": meta},
        files=[("belgeler", ("test.pdf", io.BytesIO(pdf_icerik), "application/pdf"))],
    )
    assert res.status_code == 200
    data = res.json()
    assert "kasa_id" in data
    assert data["belgeler"] == 1
    assert data["durum"] == "isleniyor"


def test_uyap_aktar_pdf_olmadan(client, token):
    """PDF olmadan da kasa oluşturur (belgeler: 0)."""
    meta = json.dumps({
        "esas_no": "2024/8888",
        "mahkeme": "Test Mahkemesi",
        "davaci": "Test",
        "davali": "Test",
        "dava_turu": "",
        "durusma_tar": "",
    })
    res = client.post(
        "/api/kasam/uyap-aktar",
        headers={"Authorization": f"Bearer {token}"},
        data={"meta": meta},
    )
    assert res.status_code == 200
    assert res.json()["belgeler"] == 0


def test_uyap_aktar_auth_zorunlu(client):
    """JWT olmadan 401 döner."""
    res = client.post("/api/kasam/uyap-aktar", data={"meta": "{}"})
    assert res.status_code == 401
