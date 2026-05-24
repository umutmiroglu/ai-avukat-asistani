"""
tests/test_toplanti.py — A8: Video Konferans testleri

Gruplar:
  TestToplantıRouter  — 4 test: router import, endpoint paths, Pydantic modeller
  TestToplantıDb      — 8 test: init_db, CRUD, gecmis_listele, sonlandir, rollback
  TestToplantıRollback — 2 test: exception → rollback, lock serbest bırakılır

Toplam: 14 test
"""

import os
import sqlite3
import tempfile
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest


# ---------------------------------------------------------------------------
# Yardımcı: izole geçici DB
# ---------------------------------------------------------------------------

@contextmanager
def _gecici_db():
    """Her test için ayrı geçici SQLite dosyası; DB_DOSYA'yı patch'ler."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        yol = Path(f.name)

    from moduller.toplanti import toplanti_db as _tdb
    original = _tdb._DB_DOSYA
    _tdb._DB_DOSYA = yol
    try:
        _tdb.init_db()
        yield _tdb, yol
    finally:
        _tdb._DB_DOSYA = original
        try:
            os.unlink(yol)
        except OSError:
            pass


def _yeni_toplanti(tdb, **overrides) -> str:
    """Varsayılan verilerle toplantı kaydeder; id'yi döner."""
    tid = str(uuid.uuid4())
    veri = dict(
        toplanti_id=tid,
        avukat_id="av1",
        muvekkil="Ahmet Yılmaz",
        baslik="Hukuki Görüşme",
        link=f"https://meet.jit.si/jussi-{tid[:8]}",
        oda_adi=f"jussi-{tid[:8]}",
        tarih="2026-06-01T10:00:00+00:00",
    )
    veri.update(overrides)
    tdb.toplanti_kaydet(**veri)
    return veri["toplanti_id"]


# ===========================================================================
# TestToplantıRouter — router yapısı ve Pydantic modeller
# ===========================================================================

class TestToplantıRouter:
    """Router yolları ve Pydantic model doğrulaması."""

    def test_router_import(self):
        from moduller.toplanti.api_toplanti import router
        assert router is not None

    def test_endpoint_paths_exist(self):
        from moduller.toplanti.api_toplanti import router
        yollar = {r.path for r in router.routes}
        assert "/api/toplanti/olustur" in yollar
        assert "/api/toplanti/gecmis" in yollar
        assert "/api/toplanti/{toplanti_id}/sonlandir" in yollar

    def test_pydantic_girdi_varsayilan(self):
        from moduller.toplanti.api_toplanti import ToplantıGirdi
        g = ToplantıGirdi()
        assert g.baslik == "Hukuki Görüşme"
        assert g.muvekkil == ""

    def test_pydantic_sonuc_varsayilan(self):
        from moduller.toplanti.api_toplanti import ToplantıSonucGirdi
        g = ToplantıSonucGirdi()
        assert g.sure_dk == 0


# ===========================================================================
# TestToplantıDb — SQLite CRUD
# ===========================================================================

class TestToplantıDb:
    """toplanti_db.py CRUD ve iş mantığı testleri."""

    def test_init_db_tablo_olusturur(self):
        with _gecici_db() as (tdb, yol):
            con = sqlite3.connect(yol)
            tablolar = {r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
            con.close()
            assert "toplanti" in tablolar

    def test_toplanti_kaydet_ve_bul(self):
        with _gecici_db() as (tdb, _):
            tid = _yeni_toplanti(tdb)
            kayit = tdb.toplanti_bul(tid)
            assert kayit is not None
            assert kayit["avukat_id"] == "av1"
            assert kayit["muvekkil"] == "Ahmet Yılmaz"
            assert kayit["aktif"] == 1

    def test_toplanti_bul_yok(self):
        with _gecici_db() as (tdb, _):
            assert tdb.toplanti_bul(str(uuid.uuid4())) is None

    def test_gecmis_listele_bos(self):
        with _gecici_db() as (tdb, _):
            assert tdb.gecmis_listele("yokkk") == []

    def test_gecmis_listele_siralama(self):
        """En yeni toplantı listenin başında olmalı."""
        with _gecici_db() as (tdb, _):
            _yeni_toplanti(tdb, avukat_id="av2", tarih="2026-05-01T10:00:00+00:00")
            _yeni_toplanti(tdb, avukat_id="av2", tarih="2026-06-01T10:00:00+00:00")
            liste = tdb.gecmis_listele("av2")
            assert len(liste) == 2
            # En yeni üstte (tarih DESC)
            assert liste[0]["tarih"] > liste[1]["tarih"]

    def test_gecmis_listele_limit(self):
        """limit=5 → 10 kayıttan 5'i döner."""
        with _gecici_db() as (tdb, _):
            for i in range(10):
                _yeni_toplanti(tdb, avukat_id="av3",
                               tarih=f"2026-0{(i % 9) + 1}-01T10:00:00+00:00")
            liste = tdb.gecmis_listele("av3", limit=5)
            assert len(liste) == 5

    def test_gecmis_kullanici_izolasyonu(self):
        """Farklı avukatların toplantıları karışmamalı."""
        with _gecici_db() as (tdb, _):
            _yeni_toplanti(tdb, avukat_id="av_a")
            _yeni_toplanti(tdb, avukat_id="av_b")
            assert len(tdb.gecmis_listele("av_a")) == 1
            assert len(tdb.gecmis_listele("av_b")) == 1

    def test_toplanti_sonlandir(self):
        with _gecici_db() as (tdb, _):
            tid = _yeni_toplanti(tdb)
            tdb.toplanti_sonlandir(tid, sure_dk=45)
            kayit = tdb.toplanti_bul(tid)
            assert kayit["aktif"] == 0
            assert kayit["sure_dk"] == 45


# ===========================================================================
# TestToplantıRollback — exception yönetimi
# ===========================================================================

class TestToplantıRollback:
    """Context manager rollback ve lock serbest bırakma testleri."""

    def test_duplicate_pk_rollback(self):
        """Aynı UUID iki kez kaydedilmeye çalışılırsa IntegrityError → rollback."""
        with _gecici_db() as (tdb, _):
            tid = _yeni_toplanti(tdb)
            # Aynı id tekrar kaydedilmeye çalışılınca exception beklenir
            with pytest.raises(Exception):
                tdb.toplanti_kaydet(
                    toplanti_id=tid,  # çakışan PK
                    avukat_id="av1",
                    muvekkil="Farklı",
                    baslik="Farklı",
                    link="https://example.com",
                    oda_adi="oda",
                    tarih="2026-06-02T10:00:00+00:00",
                )
            # Lock serbest kalmış olmalı — yeni işlem yapılabilmeli
            tid2 = _yeni_toplanti(tdb, avukat_id="av1")
            assert tdb.toplanti_bul(tid2) is not None

    def test_lock_exception_sonrasi_serbest(self):
        """Exception sonrası threading lock serbest kalmalı; yeni thread çalışabilmeli."""
        with _gecici_db() as (tdb, _):
            try:
                with tdb._db():
                    raise RuntimeError("Test exception")
            except RuntimeError:
                pass

            # Lock artık serbest olmalı; lock.acquire() hemen başarılı olmalı
            acquired = tdb._lock.acquire(blocking=False)
            assert acquired, "Lock hâlâ kilitli — exception sonrası serbest bırakılmadı"
            tdb._lock.release()
