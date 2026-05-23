"""
tests/test_etebligat.py — A6: E-Tebligat testleri

TestEtebligatEndpointler (5) — router yapısı
TestEtebligatDb          (10) — SQLite CRUD
TestSureHesapla          (6)  — HMK/İİK süre motoru
TestEtebligatGercek      (1)  — atlanır
"""

import pathlib
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _router():
    from moduller.etebligat.api_etebligat import router
    return router


def _db(tmp: pathlib.Path):
    from moduller.etebligat import etebligat_db
    etebligat_db._DB_PATH = str(tmp / "etebligat_test.db")
    etebligat_db.init_db()
    return etebligat_db


# ---------------------------------------------------------------------------
# 1. Router ve endpoint yapısı
# ---------------------------------------------------------------------------

class TestEtebligatEndpointler(unittest.TestCase):

    def test_router_import(self):
        self.assertIsNotNone(_router())

    def test_router_prefix_yok(self):
        self.assertEqual(_router().prefix, "")

    def test_temel_endpointler_mevcut(self):
        yollar = [r.path for r in _router().routes]
        beklenen = [
            "/api/etebligat/liste",
            "/api/etebligat/ekle",
            "/api/etebligat/bekleyen-sureler",
            "/api/etebligat/gonder",
            "/api/etebligat/sure-hesapla",
        ]
        for yol in beklenen:
            self.assertIn(yol, yollar, f"Eksik endpoint: {yol}")

    def test_detay_endpointleri_mevcut(self):
        yollar = [r.path for r in _router().routes]
        for yol in ["/api/etebligat/{tid}", "/api/etebligat/{tid}/isle",
                    "/api/etebligat/{tid}/siniflandir"]:
            self.assertIn(yol, yollar, f"Eksik: {yol}")

    def test_ekle_post_201(self):
        for r in _router().routes:
            if r.path == "/api/etebligat/ekle" and "POST" in getattr(r, "methods", set()):
                self.assertEqual(r.status_code, 201)
                return
        self.fail("POST /api/etebligat/ekle 201 değil")


# ---------------------------------------------------------------------------
# 2. SQLite CRUD
# ---------------------------------------------------------------------------

class TestEtebligatDb(unittest.TestCase):

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.db = _db(self.tmp)

    def test_init_db_tablolar(self):
        import sqlite3
        conn = sqlite3.connect(self.db._DB_PATH)
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
        self.assertIn("etebligatlar", tables)
        self.assertIn("etebligat_loglar", tables)
        conn.close()

    def test_tebligat_ekle_gelen(self):
        kayit = self.db.tebligat_ekle(
            "avukat1", "gelen", konu="Kira itirazı", gonderen="Mahkeme"
        )
        self.assertIn("id", kayit)
        self.assertEqual(kayit["yon"], "gelen")

    def test_tebligat_ekle_giden(self):
        kayit = self.db.tebligat_ekle(
            "avukat1", "giden", konu="Dilekçe", alici="12345678901"
        )
        self.assertEqual(kayit["yon"], "giden")

    def test_tebligat_listele_filtre(self):
        self.db.tebligat_ekle("avukat1", "gelen", konu="A")
        self.db.tebligat_ekle("avukat1", "gelen", konu="B")
        self.db.tebligat_ekle("avukat1", "giden", konu="C")
        self.db.tebligat_ekle("avukat2", "gelen", konu="D")

        geleni = self.db.tebligat_listele("avukat1", yon="gelen")
        self.assertEqual(len(geleni), 2)

        gideni = self.db.tebligat_listele("avukat1", yon="giden")
        self.assertEqual(len(gideni), 1)

        hepsi = self.db.tebligat_listele("avukat1")
        self.assertEqual(len(hepsi), 3)

    def test_tebligat_getir(self):
        kayit = self.db.tebligat_ekle("avukat1", "gelen", konu="Test")
        tid = kayit["id"]
        detay = self.db.tebligat_getir(tid)
        self.assertIsNotNone(detay)
        self.assertEqual(detay["id"], tid)
        self.assertEqual(detay["konu"], "Test")

    def test_tebligat_getir_bulunamaz(self):
        sonuc = self.db.tebligat_getir("yok-yok-yok")
        self.assertIsNone(sonuc)

    def test_tebligat_guncelle(self):
        kayit = self.db.tebligat_ekle("avukat1", "gelen", konu="Güncellenecek")
        tid = kayit["id"]
        basari = self.db.tebligat_guncelle(
            tid, "avukat1", durum="islendi", kategori="itiraz"
        )
        self.assertTrue(basari)
        guncel = self.db.tebligat_getir(tid)
        self.assertEqual(guncel["durum"], "islendi")
        self.assertEqual(guncel["kategori"], "itiraz")

    def test_guncelle_yanlis_avukat_baskisi(self):
        kayit = self.db.tebligat_ekle("avukat1", "gelen", konu="Korumalı")
        tid = kayit["id"]
        basari = self.db.tebligat_guncelle(tid, "avukat_YANLIS", durum="islendi")
        self.assertFalse(basari)

    def test_log_ekle(self):
        kayit = self.db.tebligat_ekle("avukat1", "gelen")
        tid = kayit["id"]
        self.db.log_ekle(tid, "alindi", "detay burada")
        import sqlite3
        conn = sqlite3.connect(self.db._DB_PATH)
        rows = conn.execute(
            "SELECT * FROM etebligat_loglar WHERE tebligat_id = ?", (tid,)
        ).fetchall()
        conn.close()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2], "alindi")

    def test_bekleyen_sureler(self):
        # son_gün dolu, bekliyor, gelen
        kayit = self.db.tebligat_ekle("avukat1", "gelen", konu="Acil")
        tid = kayit["id"]
        son_gun = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
        self.db.tebligat_guncelle(tid, "avukat1", **{"son_gün": son_gun})

        bekleyenler = self.db.bekleyen_sureler("avukat1")
        self.assertEqual(len(bekleyenler), 1)
        self.assertEqual(bekleyenler[0]["id"], tid)

    def test_bekleyen_sureler_islendi_haric(self):
        kayit = self.db.tebligat_ekle("avukat1", "gelen")
        tid = kayit["id"]
        son_gun = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
        self.db.tebligat_guncelle(tid, "avukat1", durum="islendi", **{"son_gün": son_gun})

        bekleyenler = self.db.bekleyen_sureler("avukat1")
        self.assertEqual(len(bekleyenler), 0)


# ---------------------------------------------------------------------------
# 3. Süre Motoru
# ---------------------------------------------------------------------------

class TestSureHesapla(unittest.TestCase):

    def setUp(self):
        from services.etebligat_service import sure_hesapla
        self.sure_hesapla = sure_hesapla

    def test_itiraz_7_gun(self):
        tarih = datetime.now(timezone.utc).isoformat()
        sonuc = self.sure_hesapla("itiraz", tarih)
        self.assertEqual(sonuc["sure_gun"], 7)
        self.assertIn("son_gun", sonuc)

    def test_temyiz_30_gun(self):
        tarih = datetime.now(timezone.utc).isoformat()
        sonuc = self.sure_hesapla("temyiz", tarih)
        self.assertEqual(sonuc["sure_gun"], 30)

    def test_gecikti_uyarisi(self):
        gecmis = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
        sonuc = self.sure_hesapla("itiraz", gecmis)
        self.assertEqual(sonuc["uyari"], "gecikti")
        self.assertEqual(sonuc["renk"], "red")
        self.assertLess(sonuc["kalan_gun"], 0)

    def test_iki_gun_uyarisi(self):
        tarih = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
        sonuc = self.sure_hesapla("itiraz", tarih)
        # 7 gün - 5 gün = 2 gün → "2gün" uyarısı
        self.assertIn(sonuc["uyari"], ("2gün", "gecikti"))

    def test_yedi_gun_uyarisi(self):
        tarih = (datetime.now(timezone.utc) - timedelta(days=24)).isoformat()
        sonuc = self.sure_hesapla("temyiz", tarih)
        # 30 - 24 = 6 gün → "7gün" aralığında
        self.assertEqual(sonuc["uyari"], "7gün")

    def test_bilinmeyen_kategori_30_gun_fallback(self):
        tarih = datetime.now(timezone.utc).isoformat()
        sonuc = self.sure_hesapla("bilinmeyen_kategori_xyz", tarih)
        self.assertEqual(sonuc["sure_gun"], 30)


# ---------------------------------------------------------------------------
# 4. Gerçek API testi (atlanır)
# ---------------------------------------------------------------------------

class TestEtebligatGercek(unittest.TestCase):

    @unittest.skip("Gerçek PTT API ve DB gerektirir")
    def test_tam_akis(self):
        """Tebligat ekle → süre hesapla → işle tam akışı — CI'da atlanır."""
        pass


if __name__ == "__main__":
    unittest.main()
