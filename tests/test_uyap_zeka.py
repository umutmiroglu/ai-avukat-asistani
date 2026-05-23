# tests/test_uyap_zeka.py — B3: UYAP Zeka Katmanı
import json
import os
import tempfile
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# DB katmanı testleri (SQLite — gerçek dosya, tempdir)
# ---------------------------------------------------------------------------

@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    db_path = str(tmp_path / "uyap_test.db")
    monkeypatch.setattr("moduller.uyap_zeka.uyap_aktivite_db._DB_PATH", db_path)
    from moduller.uyap_zeka import uyap_aktivite_db
    uyap_aktivite_db.init_db()
    return uyap_aktivite_db


def test_init_db_olusturur(tmp_db):
    import sqlite3
    conn = sqlite3.connect(tmp_db._DB_PATH)
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()]
    conn.close()
    assert "uyap_aktiviteler" in tables


def test_aktivite_kaydet_ve_listele(tmp_db):
    aktivite_id = tmp_db.aktivite_kaydet(
        kullanici="test_user",
        olay_tipi="durusma_tarihi",
        dava_no="2025/123",
        mahkeme="Ankara 1. Asliye",
        aciklama="Duruşma 10.06.2025 tarihine ertelendi",
        ham_veri={"url": "https://avukat.uyap.gov.tr/dava/123"},
    )
    assert aktivite_id is not None

    liste = tmp_db.aktiviteleri_listele("test_user")
    assert len(liste) == 1
    assert liste[0]["dava_no"] == "2025/123"
    assert liste[0]["olay_tipi"] == "durusma_tarihi"
    assert liste[0]["durum"] == "beklemede"


def test_pipeline_job_guncelle(tmp_db):
    aid = tmp_db.aktivite_kaydet(
        kullanici="u1",
        olay_tipi="karar",
        dava_no="2025/456",
        mahkeme="İzmir BAM",
        aciklama="Karar: Davanın kabulü",
        ham_veri={},
    )
    tmp_db.pipeline_job_guncelle(aid, "job-abc-123")
    a = tmp_db.aktivite_getir(aid, "u1")
    assert a["pipeline_job"] == "job-abc-123"
    assert a["durum"] == "isleniyor"


def test_durum_guncelle(tmp_db):
    aid = tmp_db.aktivite_kaydet(
        kullanici="u2",
        olay_tipi="karar",
        dava_no="2025/789",
        mahkeme="Yargıtay 4. HD",
        aciklama="Onama kararı",
        ham_veri={},
    )
    tmp_db.durum_guncelle(aid, "tamamlandi")
    a = tmp_db.aktivite_getir(aid, "u2")
    assert a["durum"] == "tamamlandi"


def test_aktivite_getir_baska_kullanici(tmp_db):
    aid = tmp_db.aktivite_kaydet(
        kullanici="owner",
        olay_tipi="yeni_dava",
        dava_no="2025/111",
        mahkeme="Mahkeme A",
        aciklama="Yeni dava",
        ham_veri={},
    )
    result = tmp_db.aktivite_getir(aid, "hacker")
    assert result is None


def test_listele_limit(tmp_db):
    for i in range(5):
        tmp_db.aktivite_kaydet(
            kullanici="u3",
            olay_tipi="belge",
            dava_no=f"2025/{i}",
            mahkeme="M",
            aciklama="desc",
            ham_veri={},
        )
    liste = tmp_db.aktiviteleri_listele("u3", limit=3)
    assert len(liste) == 3


# ---------------------------------------------------------------------------
# API endpoint testleri (TestClient)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def client():
    from unittest.mock import AsyncMock, patch
    mock_redis = AsyncMock()
    mock_redis.incr = AsyncMock(return_value=1)
    mock_redis.expire = AsyncMock(return_value=1)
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


def test_olay_gonder_401(client):
    res = client.post("/api/uyap/olay", json={
        "olay_tipi": "karar",
        "dava_no": "2025/1",
        "mahkeme": "M",
        "aciklama": "test",
    })
    assert res.status_code == 401


def test_olay_gonder_yeni_dava(client, auth_headers, tmp_path, monkeypatch):
    monkeypatch.setattr("moduller.uyap_zeka.uyap_aktivite_db._DB_PATH", str(tmp_path / "api_test.db"))
    from moduller.uyap_zeka import uyap_aktivite_db
    uyap_aktivite_db.init_db()

    res = client.post("/api/uyap/olay", headers=auth_headers, json={
        "olay_tipi": "yeni_dava",
        "dava_no": "2025/999",
        "mahkeme": "Test Mahkeme",
        "aciklama": "Yeni iş davası",
    })
    assert res.status_code == 200
    data = res.json()
    assert "aktivite_id" in data
    assert "mesaj" in data
    # yeni_dava için pipeline başlatılmaz
    assert data.get("job_id") is None


def test_aktiviteler_listele_bos(client, auth_headers, tmp_path, monkeypatch):
    monkeypatch.setattr("moduller.uyap_zeka.uyap_aktivite_db._DB_PATH", str(tmp_path / "empty.db"))
    from moduller.uyap_zeka import uyap_aktivite_db
    uyap_aktivite_db.init_db()

    res = client.get("/api/uyap/aktiviteler", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["aktiviteler"] == []


def test_durum_endpoint_auth_gerekli(client):
    """Durum endpoint'i — auth olmadan 401 döner."""
    res = client.get("/api/uyap/durum/olmayan-job-id")
    assert res.status_code == 401
