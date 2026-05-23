# tests/test_dava_dna.py — B4: Dava DNA Haritası
import io
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# DB katmanı testleri
# ---------------------------------------------------------------------------

@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    db_path = str(tmp_path / "dna_test.db")
    monkeypatch.setattr("moduller.dava_dna.dava_dna_db._DB_PATH", db_path)
    from moduller.dava_dna import dava_dna_db
    dava_dna_db.init_db()
    return dava_dna_db


ORNEK_DNA = {
    "timeline": [
        {"tarih": "2024-01-15", "olay": "Sözleşme imzalandı", "taraf": "her ikisi", "onemi": "yüksek"},
    ],
    "parties": [
        {"ad": "Ali Yılmaz", "rol": "davaci", "aciklama": "Sözleşme tarafı"},
    ],
    "evidence_map": [
        {"iddia": "Sözleşme ihlali", "deliller": [{"belge": "imzalı sözleşme", "guc": "güçlü"}]},
    ],
}


def test_init_db_olusturur(tmp_db):
    import sqlite3
    conn = sqlite3.connect(tmp_db._DB_PATH)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()]
    conn.close()
    assert "dava_dna" in tables


def test_dna_kaydet_ve_getir(tmp_db):
    tmp_db.dna_kaydet(
        dava_id="dava-001",
        kullanici="avukat1",
        dava_adi="Ali Yılmaz vs ABC Ltd.",
        timeline=ORNEK_DNA["timeline"],
        parties=ORNEK_DNA["parties"],
        evidence_map=ORNEK_DNA["evidence_map"],
        kaynak_belgeler=["sözleşme.pdf"],
    )
    kayit = tmp_db.dna_getir("dava-001", "avukat1")
    assert kayit is not None
    assert kayit["dava_adi"] == "Ali Yılmaz vs ABC Ltd."
    assert len(kayit["timeline"]) == 1
    assert len(kayit["parties"]) == 1
    assert len(kayit["evidence_map"]) == 1


def test_dna_upsert(tmp_db):
    """Aynı dava_id + kullanici ile iki kez kaydet — güncelleme yapmalı."""
    for i in range(2):
        tmp_db.dna_kaydet(
            dava_id="dava-upsert",
            kullanici="avukat2",
            dava_adi=f"Dava v{i}",
            timeline=[],
            parties=[],
            evidence_map=[],
            kaynak_belgeler=[],
        )
    kayit = tmp_db.dna_getir("dava-upsert", "avukat2")
    assert kayit["dava_adi"] == "Dava v1"  # Son yazılan


def test_dna_listele(tmp_db):
    for i in range(3):
        tmp_db.dna_kaydet(
            dava_id=f"dava-list-{i}",
            kullanici="avukat3",
            dava_adi=f"Dava {i}",
            timeline=[],
            parties=[],
            evidence_map=[],
            kaynak_belgeler=[],
        )
    liste = tmp_db.dna_listele("avukat3")
    assert len(liste) == 3
    assert all(r["dava_adi"].startswith("Dava") for r in liste)


def test_dna_sil(tmp_db):
    tmp_db.dna_kaydet(
        dava_id="dava-sil",
        kullanici="avukat4",
        dava_adi="Silinecek dava",
        timeline=[],
        parties=[],
        evidence_map=[],
        kaynak_belgeler=[],
    )
    assert tmp_db.dna_getir("dava-sil", "avukat4") is not None
    tmp_db.dna_sil("dava-sil", "avukat4")
    assert tmp_db.dna_getir("dava-sil", "avukat4") is None


def test_dna_baska_kullanici_erisemez(tmp_db):
    tmp_db.dna_kaydet(
        dava_id="dava-private",
        kullanici="sahip",
        dava_adi="Gizli dava",
        timeline=[],
        parties=[],
        evidence_map=[],
        kaynak_belgeler=[],
    )
    assert tmp_db.dna_getir("dava-private", "yetkisiz") is None


# ---------------------------------------------------------------------------
# API endpoint testleri
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def client():
    from unittest.mock import AsyncMock, patch
    mock_redis = AsyncMock()
    mock_redis.incr = AsyncMock(return_value=1)
    mock_redis.expire = AsyncMock(return_value=1)
    mock_redis.hgetall = AsyncMock(return_value={})
    mock_arq = AsyncMock()
    with patch("router.Router"), \
         patch("app.aioredis.from_url", return_value=mock_redis), \
         patch("app.create_pool", new=AsyncMock(return_value=mock_arq)):
        from app import app
        with TestClient(app, raise_server_exceptions=False) as c:
            yield c


@pytest.fixture()
def auth_headers():
    from auth import create_token
    token = create_token("test_avukat", tier="solo_pro")
    return {"Authorization": f"Bearer {token}"}


def test_liste_bos_dondurmeli(client, auth_headers, tmp_path, monkeypatch):
    monkeypatch.setattr("moduller.dava_dna.dava_dna_db._DB_PATH", str(tmp_path / "dna_api.db"))
    from moduller.dava_dna import dava_dna_db
    dava_dna_db.init_db()

    res = client.get("/api/dava-dna/liste", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["davalar"] == []


def test_yukle_endpoint_401(client):
    txt_content = b"Davaci ile davali arasinda ucret anlasmazligi yasandi."
    res = client.post(
        "/api/dava-dna/yukle",
        files={"dosya": ("belge.txt", txt_content, "text/plain")},
    )
    assert res.status_code == 401


def test_yukle_txt_basarili(client, auth_headers):
    txt_content = b"Davaci Ali Yilmaz ile davali ABC A.S. arasinda is akdi feshi yasandi."
    res = client.post(
        "/api/dava-dna/yukle",
        headers=auth_headers,
        files={"dosya": ("belge.txt", txt_content, "text/plain")},
    )
    assert res.status_code == 200
    data = res.json()
    assert "belge_id" in data
    assert data["karakter_sayisi"] > 0


def test_yukle_buyuk_dosya_reddedilir(client, auth_headers):
    buyuk_icerik = b"x" * (3 * 1024 * 1024 + 1)  # 3 MB + 1 byte
    res = client.post(
        "/api/dava-dna/yukle",
        headers=auth_headers,
        files={"dosya": ("buyuk.txt", buyuk_icerik, "text/plain")},
    )
    assert res.status_code == 400


def test_olustur_endpoint_401(client):
    res = client.post("/api/dava-dna/olustur", json={
        "belge_idler": ["b1", "b2"],
        "dava_id": "test",
        "dava_adi": "Test Dava",
    })
    assert res.status_code == 401


def test_durum_olmayan_job(client, auth_headers):
    res = client.get("/api/dava-dna/durum/olmayan-job", headers=auth_headers)
    assert res.status_code in (200, 404)


def test_dna_sil_endpoint(client, auth_headers, tmp_path, monkeypatch):
    monkeypatch.setattr("moduller.dava_dna.dava_dna_db._DB_PATH", str(tmp_path / "sil_test.db"))
    from moduller.dava_dna import dava_dna_db
    dava_dna_db.init_db()
    dava_dna_db.dna_kaydet(
        dava_id="sil-test-id",
        kullanici="test_avukat",
        dava_adi="Silinecek",
        timeline=[],
        parties=[],
        evidence_map=[],
        kaynak_belgeler=[],
    )
    res = client.delete("/api/dava-dna/sil-test-id", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["silindi"] is True
