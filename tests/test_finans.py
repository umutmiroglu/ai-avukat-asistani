# tests/test_finans.py — E39 Büro Finans & Ön Muhasebe testleri
import os
os.environ.setdefault("OPENAI_API_KEY", "NA")

import importlib
import pytest
from fastapi.testclient import TestClient
from auth import create_token
from dotenv import load_dotenv

load_dotenv()

# ── DB fixture ────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def gecici_db(tmp_path, monkeypatch):
    monkeypatch.setattr("moduller.finans.finans_db._DB_PATH", str(tmp_path / "finans_test.db"))
    from moduller.finans import finans_db
    finans_db.init_db()


# ── finans_db: Müvekkiller ────────────────────────────────────────────────────

def test_muvekkil_olustur():
    from moduller.finans import finans_db as db
    m = db.muvekkil_olustur("avukat", "Ahmet Yılmaz", "05551234567", "a@mail.com", "VIP")
    assert m["id"]
    assert m["ad_soyad"] == "Ahmet Yılmaz"


def test_muvekkilleri_listele_bos():
    from moduller.finans import finans_db as db
    assert db.muvekkilleri_listele("avukat") == []


def test_muvekkilleri_listele_filtreler_kullanici():
    from moduller.finans import finans_db as db
    db.muvekkil_olustur("avukat", "Müvekkil A")
    db.muvekkil_olustur("avukat", "Müvekkil B")
    db.muvekkil_olustur("baska", "Müvekkil C")
    liste = db.muvekkilleri_listele("avukat")
    assert len(liste) == 2
    adlar = {m["ad_soyad"] for m in liste}
    assert "Müvekkil C" not in adlar


def test_muvekkil_listele_dava_sayisi_sifir():
    from moduller.finans import finans_db as db
    db.muvekkil_olustur("avukat", "Ahmet Yılmaz")
    liste = db.muvekkilleri_listele("avukat")
    assert liste[0]["dava_sayisi"] == 0
    assert liste[0]["toplam_ucret"] == 0
    assert liste[0]["tahsil_edilen"] == 0


def test_muvekkil_guncelle():
    from moduller.finans import finans_db as db
    m = db.muvekkil_olustur("avukat", "Eski Ad")
    guncellendi = db.muvekkil_guncelle("avukat", m["id"], ad_soyad="Yeni Ad", telefon="05559999999")
    assert guncellendi is True
    liste = db.muvekkilleri_listele("avukat")
    assert liste[0]["ad_soyad"] == "Yeni Ad"


def test_muvekkil_guncelle_baska_kullanici_etkisiz():
    from moduller.finans import finans_db as db
    m = db.muvekkil_olustur("avukat", "Ahmet")
    guncellendi = db.muvekkil_guncelle("baska", m["id"], ad_soyad="Değişti")
    assert guncellendi is False


def test_muvekkil_sil():
    from moduller.finans import finans_db as db
    m = db.muvekkil_olustur("avukat", "Silinecek")
    assert db.muvekkil_sil("avukat", m["id"]) is True
    assert db.muvekkilleri_listele("avukat") == []


def test_muvekkil_sil_baska_kullanici_etkisiz():
    from moduller.finans import finans_db as db
    m = db.muvekkil_olustur("avukat", "Ahmet")
    assert db.muvekkil_sil("baska", m["id"]) is False
    assert len(db.muvekkilleri_listele("avukat")) == 1


# ── finans_db: Gelirler ───────────────────────────────────────────────────────

def test_gelir_olustur():
    from moduller.finans import finans_db as db
    g = db.gelir_olustur("avukat", "Boşanma Davası", 20000.0)
    assert g["id"]
    assert g["dava_adi"] == "Boşanma Davası"


def test_gelir_muvekkil_baglantisi():
    from moduller.finans import finans_db as db
    m = db.muvekkil_olustur("avukat", "Ahmet Yılmaz")
    db.gelir_olustur("avukat", "İş Davası", 15000.0, muvekkil_id=m["id"])
    liste = db.gelirleri_listele("avukat")
    assert liste[0]["muvekkil_adi"] == "Ahmet Yılmaz"


def test_gelir_listele_filtreler_kullanici():
    from moduller.finans import finans_db as db
    db.gelir_olustur("avukat", "Dava A", 10000)
    db.gelir_olustur("avukat", "Dava B", 20000)
    db.gelir_olustur("baska", "Dava C", 30000)
    liste = db.gelirleri_listele("avukat")
    assert len(liste) == 2


def test_gelir_varsayilan_durum_beklemede():
    from moduller.finans import finans_db as db
    db.gelir_olustur("avukat", "Test Dava", 5000)
    liste = db.gelirleri_listele("avukat")
    assert liste[0]["durum"] == "beklemede"
    assert liste[0]["tahsil_edilen"] == 0.0


def test_gelir_guncelle_tahsilat():
    from moduller.finans import finans_db as db
    g = db.gelir_olustur("avukat", "Test", 10000)
    db.gelir_guncelle("avukat", g["id"], tahsil_edilen=5000.0, durum="kismi")
    liste = db.gelirleri_listele("avukat")
    assert liste[0]["tahsil_edilen"] == 5000.0
    assert liste[0]["durum"] == "kismi"


def test_gelir_sil():
    from moduller.finans import finans_db as db
    g = db.gelir_olustur("avukat", "Silinecek", 1000)
    assert db.gelir_sil("avukat", g["id"]) is True
    assert db.gelirleri_listele("avukat") == []


def test_gelir_sil_baska_kullanici_etkisiz():
    from moduller.finans import finans_db as db
    g = db.gelir_olustur("avukat", "Korunan Dava", 1000)
    assert db.gelir_sil("baska", g["id"]) is False
    assert len(db.gelirleri_listele("avukat")) == 1


# ── finans_db: Giderler ───────────────────────────────────────────────────────

def test_gider_olustur():
    from moduller.finans import finans_db as db
    g = db.gider_olustur("avukat", "mahkeme_harci", 350.0, "2026-05-17")
    assert g["id"]
    assert g["tur"] == "mahkeme_harci"
    assert g["tutar"] == 350.0


def test_gider_fatura_var():
    from moduller.finans import finans_db as db
    db.gider_olustur("avukat", "tebligat", 120.0, "2026-05-17", fatura_var=True)
    liste = db.giderleri_listele("avukat")
    assert liste[0]["fatura_var"] == 1


def test_gider_muvekkil_baglantisi():
    from moduller.finans import finans_db as db
    m = db.muvekkil_olustur("avukat", "Zeynep Kaya")
    db.gider_olustur("avukat", "bilirkisi", 2000.0, "2026-05-17", muvekkil_id=m["id"])
    liste = db.giderleri_listele("avukat")
    assert liste[0]["muvekkil_adi"] == "Zeynep Kaya"


def test_gider_listele_filtreler_kullanici():
    from moduller.finans import finans_db as db
    db.gider_olustur("avukat", "posta", 50, "2026-05-01")
    db.gider_olustur("baska", "posta", 50, "2026-05-01")
    assert len(db.giderleri_listele("avukat")) == 1


def test_gider_guncelle():
    from moduller.finans import finans_db as db
    g = db.gider_olustur("avukat", "fotokopi", 30.0, "2026-05-01")
    db.gider_guncelle("avukat", g["id"], tutar=45.0, fatura_var=True)
    liste = db.giderleri_listele("avukat")
    assert liste[0]["tutar"] == 45.0
    assert liste[0]["fatura_var"] == 1


def test_gider_sil():
    from moduller.finans import finans_db as db
    g = db.gider_olustur("avukat", "diger", 100.0, "2026-05-17")
    assert db.gider_sil("avukat", g["id"]) is True
    assert db.giderleri_listele("avukat") == []


# ── finans_db: rapor_ozet ─────────────────────────────────────────────────────

def test_rapor_bos():
    from moduller.finans import finans_db as db
    r = db.rapor_ozet("avukat")
    assert r["muvekkil_sayisi"] == 0
    assert r["toplam_dava"] == 0
    assert r["toplam_ucret"] == 0.0
    assert r["tahsil_edilen"] == 0.0
    assert r["bekleyen_alacak"] == 0.0
    assert r["tahsilat_orani"] == 0.0
    assert r["toplam_gider"] == 0.0
    assert r["net_kar"] == 0.0


def test_rapor_dolu():
    from moduller.finans import finans_db as db
    m = db.muvekkil_olustur("avukat", "Test Müvekkil")
    db.gelir_olustur("avukat", "Dava A", 20000, m["id"], tahsil_edilen=15000, durum="kismi")
    db.gelir_olustur("avukat", "Dava B", 10000, tahsil_edilen=10000, durum="tahsil_edildi")
    db.gider_olustur("avukat", "mahkeme_harci", 500, "2026-05-17")
    db.gider_olustur("avukat", "tebligat", 200, "2026-05-17")

    r = db.rapor_ozet("avukat")
    assert r["muvekkil_sayisi"] == 1
    assert r["toplam_dava"] == 2
    assert r["toplam_ucret"] == 30000.0
    assert r["tahsil_edilen"] == 25000.0
    assert r["bekleyen_alacak"] == 5000.0
    assert r["tahsilat_orani"] == pytest.approx(83.3, abs=0.1)
    assert r["toplam_gider"] == 700.0
    assert r["net_kar"] == pytest.approx(25000.0 - 700.0)


def test_rapor_aylik_gelir():
    from moduller.finans import finans_db as db
    db.gelir_olustur("avukat", "Dava", 12000, tahsil_edilen=6000)
    r = db.rapor_ozet("avukat")
    assert len(r["aylik_gelir"]) == 1
    assert r["aylik_gelir"][0]["ucret"] == 12000.0
    assert r["aylik_gelir"][0]["tahsilat"] == 6000.0


def test_rapor_aylik_gider():
    from moduller.finans import finans_db as db
    db.gider_olustur("avukat", "posta", 100, "2026-05-17")
    db.gider_olustur("avukat", "fotokopi", 50, "2026-04-10")
    r = db.rapor_ozet("avukat")
    assert len(r["aylik_gider"]) == 2
    aylar = {row["ay"] for row in r["aylik_gider"]}
    assert "2026-05" in aylar
    assert "2026-04" in aylar


def test_rapor_baska_kullanici_izole():
    from moduller.finans import finans_db as db
    db.gelir_olustur("avukat", "Dava", 10000, tahsil_edilen=10000)
    r = db.rapor_ozet("baska")
    assert r["toplam_dava"] == 0
    assert r["tahsil_edilen"] == 0.0


# ── Endpoint testleri ─────────────────────────────────────────────────────────
# Endpoint testleri crewai + redis + arq gerektiren tam ortamda çalışır.
import importlib.util
def _check_tam_ortam():
    try:
        crewai_ok = importlib.util.find_spec("crewai") is not None
        redis_ok = importlib.util.find_spec("redis") is not None
        return crewai_ok and redis_ok
    except (ValueError, ModuleNotFoundError):
        return False

_tam_ortam = _check_tam_ortam()
tam_ortam_gerekli = pytest.mark.skipif(
    not _tam_ortam, reason="crewai/redis kurulu değil — tam ortam gerekli"
)

def _mock_external_modules():
    """Test ortamında eksik modülleri ve env değişkenlerini sahte verilerle doldurur."""
    import sys
    from unittest.mock import MagicMock, AsyncMock

    os.environ.setdefault("TOGETHERAI_API_KEY", "test_key")

    if "redis" not in sys.modules:
        fake_redis = MagicMock()
        fake_redis.asyncio = MagicMock()
        fake_redis.asyncio.from_url = AsyncMock(return_value=AsyncMock())
        fake_redis.Redis = MagicMock(return_value=MagicMock())
        sys.modules["redis"] = fake_redis
        sys.modules["redis.asyncio"] = fake_redis.asyncio

    if "arq" not in sys.modules:
        fake_arq = MagicMock()
        fake_arq.create_pool = AsyncMock(return_value=AsyncMock())
        sys.modules["arq"] = fake_arq
        sys.modules["arq.connections"] = MagicMock()

    if "sse_starlette" not in sys.modules:
        sys.modules["sse_starlette"] = MagicMock()
        sys.modules["sse_starlette.sse"] = MagicMock()


@pytest.fixture
def client(tmp_path, monkeypatch):
    _mock_external_modules()
    monkeypatch.setattr("moduller.finans.finans_db._DB_PATH", str(tmp_path / "finans_test.db"))
    from moduller.finans import finans_db
    finans_db.init_db()
    import app as _app
    importlib.reload(_app)
    return TestClient(_app.app)


@pytest.fixture
def auth_headers():
    return {"Authorization": f"Bearer {create_token('avukat')}"}


@tam_ortam_gerekli
def test_endpoint_auth_zorunlu(client):
    assert client.get("/api/finans/muvekkiller").status_code == 401
    assert client.get("/api/finans/gelirler").status_code == 401
    assert client.get("/api/finans/giderler").status_code == 401
    assert client.get("/api/finans/rapor").status_code == 401


@tam_ortam_gerekli
def test_endpoint_muvekkiller_bos(client, auth_headers):
    r = client.get("/api/finans/muvekkiller", headers=auth_headers)
    assert r.status_code == 200
    assert r.json() == []


@tam_ortam_gerekli
def test_endpoint_muvekkil_ekle(client, auth_headers):
    r = client.post(
        "/api/finans/muvekkiller",
        json={"ad_soyad": "Ahmet Yılmaz", "telefon": "05551234567", "email": "", "notlar": ""},
        headers=auth_headers,
    )
    assert r.status_code == 201
    assert r.json()["ad_soyad"] == "Ahmet Yılmaz"
    assert r.json()["id"]


@tam_ortam_gerekli
def test_endpoint_muvekkil_guncelle(client, auth_headers):
    ekle = client.post(
        "/api/finans/muvekkiller",
        json={"ad_soyad": "Eski Ad", "telefon": "", "email": "", "notlar": ""},
        headers=auth_headers,
    )
    mid = ekle.json()["id"]
    r = client.put(
        f"/api/finans/muvekkiller/{mid}",
        json={"ad_soyad": "Yeni Ad", "telefon": "055", "email": "", "notlar": ""},
        headers=auth_headers,
    )
    assert r.status_code == 200
    liste = client.get("/api/finans/muvekkiller", headers=auth_headers).json()
    assert liste[0]["ad_soyad"] == "Yeni Ad"


@tam_ortam_gerekli
def test_endpoint_muvekkil_sil(client, auth_headers):
    ekle = client.post(
        "/api/finans/muvekkiller",
        json={"ad_soyad": "Silinecek", "telefon": "", "email": "", "notlar": ""},
        headers=auth_headers,
    )
    mid = ekle.json()["id"]
    r = client.delete(f"/api/finans/muvekkiller/{mid}", headers=auth_headers)
    assert r.status_code == 204
    assert client.get("/api/finans/muvekkiller", headers=auth_headers).json() == []


@tam_ortam_gerekli
def test_endpoint_muvekkil_404(client, auth_headers):
    r = client.put(
        "/api/finans/muvekkiller/olmayan-id",
        json={"ad_soyad": "X", "telefon": "", "email": "", "notlar": ""},
        headers=auth_headers,
    )
    assert r.status_code == 404


@tam_ortam_gerekli
def test_endpoint_gelir_ekle(client, auth_headers):
    r = client.post(
        "/api/finans/gelirler",
        json={"dava_adi": "Boşanma Davası", "toplam_ucret": 15000.0},
        headers=auth_headers,
    )
    assert r.status_code == 201
    assert r.json()["dava_adi"] == "Boşanma Davası"


@tam_ortam_gerekli
def test_endpoint_gelir_guncelle(client, auth_headers):
    ekle = client.post(
        "/api/finans/gelirler",
        json={"dava_adi": "Test", "toplam_ucret": 10000.0},
        headers=auth_headers,
    )
    gid = ekle.json()["id"]
    r = client.put(
        f"/api/finans/gelirler/{gid}",
        json={"tahsil_edilen": 5000.0, "durum": "kismi"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    liste = client.get("/api/finans/gelirler", headers=auth_headers).json()
    assert liste[0]["tahsil_edilen"] == 5000.0
    assert liste[0]["durum"] == "kismi"


@tam_ortam_gerekli
def test_endpoint_gelir_sil(client, auth_headers):
    ekle = client.post(
        "/api/finans/gelirler",
        json={"dava_adi": "Silinecek", "toplam_ucret": 1000.0},
        headers=auth_headers,
    )
    gid = ekle.json()["id"]
    r = client.delete(f"/api/finans/gelirler/{gid}", headers=auth_headers)
    assert r.status_code == 204
    assert client.get("/api/finans/gelirler", headers=auth_headers).json() == []


@tam_ortam_gerekli
def test_endpoint_gider_ekle(client, auth_headers):
    r = client.post(
        "/api/finans/giderler",
        json={"tur": "mahkeme_harci", "tutar": 350.0, "tarih": "2026-05-17"},
        headers=auth_headers,
    )
    assert r.status_code == 201
    assert r.json()["tur"] == "mahkeme_harci"
    assert r.json()["tutar"] == 350.0


@tam_ortam_gerekli
def test_endpoint_gider_sil(client, auth_headers):
    ekle = client.post(
        "/api/finans/giderler",
        json={"tur": "posta", "tutar": 50.0, "tarih": "2026-05-17"},
        headers=auth_headers,
    )
    gid = ekle.json()["id"]
    r = client.delete(f"/api/finans/giderler/{gid}", headers=auth_headers)
    assert r.status_code == 204


@tam_ortam_gerekli
def test_endpoint_rapor(client, auth_headers):
    client.post("/api/finans/gelirler",
                json={"dava_adi": "Dava", "toplam_ucret": 10000.0, "tahsil_edilen": 8000.0, "durum": "kismi"},
                headers=auth_headers)
    client.post("/api/finans/giderler",
                json={"tur": "tebligat", "tutar": 200.0, "tarih": "2026-05-17"},
                headers=auth_headers)
    r = client.get("/api/finans/rapor", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["toplam_ucret"] == 10000.0
    assert data["tahsil_edilen"] == 8000.0
    assert data["bekleyen_alacak"] == 2000.0
    assert data["tahsilat_orani"] == 80.0
    assert data["toplam_gider"] == 200.0
    assert data["net_kar"] == pytest.approx(8000.0 - 200.0)


@tam_ortam_gerekli
def test_endpoint_gider_turleri(client, auth_headers):
    r = client.get("/api/finans/gider-turleri", headers=auth_headers)
    assert r.status_code == 200
    assert "mahkeme_harci" in r.json()
    assert "bilirkisi" in r.json()
