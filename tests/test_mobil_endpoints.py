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
