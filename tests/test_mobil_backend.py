# tests/test_mobil_backend.py
import os
os.environ.setdefault("OPENAI_API_KEY", "NA")

import pytest

# Her testten önce geçici DB kullan
@pytest.fixture(autouse=True)
def gecici_db(tmp_path, monkeypatch):
    db_yolu = str(tmp_path / "test.db")
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", db_yolu)
    import dava_kasasi_db
    dava_kasasi_db.init_db()
    return db_yolu


def test_durusma_olustur():
    import dava_kasasi_db as db
    d = db.durusma_olustur(
        kullanici="jussi",
        dava_adi="Örnek Dava",
        mahkeme="İstanbul 3. İş Mah.",
        tarih="2026-06-15T09:00:00",
    )
    assert d["id"]
    assert d["dava_adi"] == "Örnek Dava"
    assert d["bildirim_1g"] == 0
    assert d["bildirim_1s"] == 0


def test_durusmalari_listele():
    import dava_kasasi_db as db
    db.durusma_olustur("jussi", "Dava A", "Mah A", "2026-06-15T09:00:00")
    db.durusma_olustur("jussi", "Dava B", "Mah B", "2026-06-16T10:00:00")
    db.durusma_olustur("baska", "Dava C", "Mah C", "2026-06-17T11:00:00")
    liste = db.durusmalari_listele("jussi")
    assert len(liste) == 2


def test_durusma_guncelle():
    import dava_kasasi_db as db
    d = db.durusma_olustur("jussi", "Eski Ad", "Mah", "2026-06-15T09:00:00")
    db.durusma_guncelle(d["id"], "jussi", dava_adi="Yeni Ad", mahkeme="Yeni Mah")
    guncellenen = db.durusma_getir(d["id"], "jussi")
    assert guncellenen["dava_adi"] == "Yeni Ad"
    assert guncellenen["mahkeme"] == "Yeni Mah"


def test_durusma_sil():
    import dava_kasasi_db as db
    d = db.durusma_olustur("jussi", "Silinecek", "Mah", "2026-06-15T09:00:00")
    assert db.durusma_sil(d["id"], "jussi") is True
    assert db.durusma_getir(d["id"], "jussi") is None


def test_fcm_token_kaydet_ve_getir():
    import dava_kasasi_db as db
    db.fcm_token_kaydet("jussi", "token_abc_123")
    token = db.fcm_token_getir("jussi")
    assert token == "token_abc_123"


def test_fcm_token_guncelle():
    import dava_kasasi_db as db
    db.fcm_token_kaydet("jussi", "eski_token")
    db.fcm_token_kaydet("jussi", "yeni_token")  # upsert
    assert db.fcm_token_getir("jussi") == "yeni_token"


def test_bildirim_flag_guncelle():
    import dava_kasasi_db as db
    d = db.durusma_olustur("jussi", "Dava", "Mah", "2026-06-15T09:00:00")
    db.bildirim_flag_guncelle(d["id"], alan="bildirim_1g")
    guncellenen = db.durusma_getir(d["id"], "jussi")
    assert guncellenen["bildirim_1g"] == 1
    assert guncellenen["bildirim_1s"] == 0


def test_bildirim_bekleyen_durusmalar_gecmis_atlanir():
    import dava_kasasi_db as db
    from datetime import datetime, timezone, timedelta
    # Gelecekteki duruşma
    gelecek = (datetime.now(timezone.utc) + timedelta(hours=25)).strftime("%Y-%m-%dT%H:%M:%S")
    db.durusma_olustur("jussi", "Gelecek Dava", "Mah", gelecek)
    # Geçmişteki duruşma
    gecmis = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S")
    db.durusma_olustur("jussi", "Geçmiş Dava", "Mah", gecmis)

    bekleyen = db.bildirim_bekleyen_durusmalar()
    assert len(bekleyen) == 1
    assert bekleyen[0]["dava_adi"] == "Gelecek Dava"
