# tests/test_mobil_endpoints.py — FastAPI endpoint testleri (ayrı dosya — autouse fixture çakışmaması için)
import os
os.environ.setdefault("OPENAI_API_KEY", "NA")

import importlib
import pytest
from fastapi.testclient import TestClient
from auth import create_token
from dotenv import load_dotenv

load_dotenv()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", str(tmp_path / "test.db"))
    import dava_kasasi_db
    dava_kasasi_db.init_db()
    import app as _app_module
    importlib.reload(_app_module)
    return TestClient(_app_module.app)


@pytest.fixture
def auth_headers():
    return {"Authorization": f"Bearer {create_token('jussi')}"}


def test_fcm_token_endpoint_kaydeder(client, auth_headers):
    r = client.post(
        "/api/mobil/fcm-token",
        json={"token": "fcm_test_token_xyz"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["durum"] == "kaydedildi"


def test_fcm_token_endpoint_auth_zorunlu(client):
    r = client.post("/api/mobil/fcm-token", json={"token": "xyz"})
    assert r.status_code == 401


def test_takvim_listele_bos(client, auth_headers):
    r = client.get("/api/mobil/takvim", headers=auth_headers)
    assert r.status_code == 200
    assert r.json() == []


def test_takvim_durusma_ekle(client, auth_headers):
    r = client.post(
        "/api/mobil/takvim",
        json={
            "dava_adi": "Test Dava",
            "mahkeme": "İstanbul 3. İş Mah.",
            "tarih": "2026-06-15T09:00:00",
            "aciklama": "Ön inceleme",
        },
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["dava_adi"] == "Test Dava"
    assert data["id"]


def test_takvim_guncelle(client, auth_headers):
    ekle = client.post(
        "/api/mobil/takvim",
        json={"dava_adi": "Eski", "mahkeme": "Mah", "tarih": "2026-06-15T09:00:00"},
        headers=auth_headers,
    )
    did = ekle.json()["id"]
    r = client.put(
        f"/api/mobil/takvim/{did}",
        json={"dava_adi": "Yeni Ad"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["dava_adi"] == "Yeni Ad"


def test_takvim_sil(client, auth_headers):
    ekle = client.post(
        "/api/mobil/takvim",
        json={"dava_adi": "Silinecek", "mahkeme": "Mah", "tarih": "2026-06-15T09:00:00"},
        headers=auth_headers,
    )
    did = ekle.json()["id"]
    r = client.delete(f"/api/mobil/takvim/{did}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["durum"] == "silindi"
    liste = client.get("/api/mobil/takvim", headers=auth_headers).json()
    assert all(d["id"] != did for d in liste)


def test_takvim_auth_zorunlu(client):
    r = client.get("/api/mobil/takvim")
    assert r.status_code == 401
