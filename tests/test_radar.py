# tests/test_radar.py
import os
import pytest


def test_radar_db_init(tmp_path, monkeypatch):
    """radar_db.init_db() tabloları oluşturmalı."""
    monkeypatch.setenv("RADAR_DB_PATH", str(tmp_path / "radar_test.db"))
    import importlib
    from moduller.mevzuat_zeka import radar_db
    importlib.reload(radar_db)
    radar_db.init_db()

    import sqlite3
    con = sqlite3.connect(str(tmp_path / "radar_test.db"))
    tablolar = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "takip_listesi" in tablolar
    assert "degisiklik_gecmisi" in tablolar
    con.close()


def test_takip_ekle_ve_listele(tmp_path, monkeypatch):
    """Takip ekleme ve listeleme çalışmalı."""
    monkeypatch.setenv("RADAR_DB_PATH", str(tmp_path / "radar_test.db"))
    import importlib
    from moduller.mevzuat_zeka import radar_db
    importlib.reload(radar_db)
    radar_db.init_db()

    radar_db.takip_ekle("testuser", "TBK md.125", "https://mevzuat.gov.tr/...")
    liste = radar_db.takip_listele("testuser")
    assert len(liste) == 1
    assert liste[0]["madde"] == "TBK md.125"


def test_takip_sil(tmp_path, monkeypatch):
    """Takipten çıkarma çalışmalı."""
    monkeypatch.setenv("RADAR_DB_PATH", str(tmp_path / "radar_test.db"))
    import importlib
    from moduller.mevzuat_zeka import radar_db
    importlib.reload(radar_db)
    radar_db.init_db()

    radar_db.takip_ekle("testuser", "TBK md.125", "")
    radar_db.takip_sil("testuser", "TBK md.125")
    liste = radar_db.takip_listele("testuser")
    assert len(liste) == 0


def test_rss_parse_entry():
    """RSS entry'den başlık ve link çıkarılmalı."""
    from moduller.mevzuat_zeka.radar import _rss_tarama_mock

    class MockEntry:
        title = "İş Kanunu'nda Değişiklik — 7521 Sayılı Kanun"
        link = "https://resmigazete.gov.tr/eskiler/2025/05/test.htm"
        summary = "Kıdem tazminatı tavanı güncellendi"

    sonuc = _rss_tarama_mock(MockEntry())
    assert sonuc["baslik"] == MockEntry.title
    assert "resmigazete" in sonuc["link"]


def test_madde_esleme():
    """Başlık içinde madde referansı doğru eşleşmeli."""
    from moduller.mevzuat_zeka.radar import madde_esle

    assert madde_esle("İş Kanunu md.14 değişikliği", "İş Kanunu md.14")
    assert madde_esle("4857 Sayılı İş Kanunu tazminat düzenlemesi", "İş Kanunu")
    assert not madde_esle("Vergi Usul Kanunu değişikliği", "İş Kanunu md.14")


def test_radar_takip_ekle_endpoint(tmp_path, monkeypatch):
    """Takip ekleme endpoint'i 201 döndürmeli."""
    from fastapi.testclient import TestClient
    from app import app
    from auth import require_auth

    monkeypatch.setenv("RADAR_DB_PATH", str(tmp_path / "radar_test.db"))
    import importlib
    from moduller.mevzuat_zeka import radar_db
    importlib.reload(radar_db)
    radar_db.init_db()

    client = TestClient(app)
    app.dependency_overrides[require_auth] = lambda: "testuser"
    try:
        r = client.post("/api/radar/takip", json={"madde": "TBK md.125", "url": ""})
        assert r.status_code == 201
        assert "takibe alındı" in r.json()["mesaj"]
    finally:
        app.dependency_overrides.pop(require_auth, None)


def test_radar_takip_listele_auth_zorunlu():
    """Auth olmadan GET /api/radar/takip 401 döndürmeli."""
    from fastapi.testclient import TestClient
    from app import app

    client = TestClient(app)
    r = client.get("/api/radar/takip")
    assert r.status_code == 401
