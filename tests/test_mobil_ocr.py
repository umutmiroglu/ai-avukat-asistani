# tests/test_mobil_ocr.py
import os
os.environ.setdefault("OPENAI_API_KEY", "NA")

import io
import importlib
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from auth import create_token
from dotenv import load_dotenv

load_dotenv()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("moduller.dava_kasasi.dava_kasasi_db._DB_PATH", str(tmp_path / "test.db"))
    from moduller.dava_kasasi import dava_kasasi_db
    dava_kasasi_db.init_db()
    import app as _app_module
    importlib.reload(_app_module)
    return TestClient(_app_module.app)


@pytest.fixture
def auth_headers():
    return {"Authorization": f"Bearer {create_token('jussi')}"}


def _sahte_png() -> bytes:
    """1x1 beyaz PNG baytları."""
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (1, 1), color=(255, 255, 255)).save(buf, format="PNG")
    return buf.getvalue()


def test_ocr_auth_olmadan(client):
    r = client.post("/api/mobil/ocr", files={"dosya": ("test.png", _sahte_png(), "image/png")})
    assert r.status_code == 401


def test_ocr_basarili(client, auth_headers):
    with patch("pytesseract.image_to_string", return_value="Yargıtay kararı test metni"):
        r = client.post(
            "/api/mobil/ocr",
            files={"dosya": ("test.png", _sahte_png(), "image/png")},
            headers=auth_headers,
        )
    assert r.status_code == 200
    assert r.json()["metin"] == "Yargıtay kararı test metni"


def test_ocr_desteksiz_format(client, auth_headers):
    r = client.post(
        "/api/mobil/ocr",
        files={"dosya": ("test.pdf", b"%PDF", "application/pdf")},
        headers=auth_headers,
    )
    assert r.status_code == 400
