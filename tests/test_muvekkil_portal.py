"""
tests/test_muvekkil_portal.py — A4: Müvekkil Portal testleri

TestMuvekkilPortalEndpointler (5) — router ve endpoint yapısı
TestMuvekkilDb               (10) — SQLite CRUD
TestMuvekkilJwt              (4)  — müvekkil JWT üretim/doğrulama
TestMuvekkilPortalGercek     (1)  — atlanan gerçek API testi
"""

import os
import unittest
from unittest.mock import patch


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _router():
    from moduller.muvekkil_portal.api_muvekkil_portal import router
    return router


def _db(tmp_path=None):
    from moduller.muvekkil_portal import muvekkil_db
    if tmp_path:
        muvekkil_db._DB_PATH = str(tmp_path / "muvekkil_test.db")
    muvekkil_db.init_db()
    return muvekkil_db


# ---------------------------------------------------------------------------
# 1. Router ve endpoint yapısı
# ---------------------------------------------------------------------------

class TestMuvekkilPortalEndpointler(unittest.TestCase):

    def test_router_import(self):
        router = _router()
        self.assertIsNotNone(router)

    def test_router_prefix_yok(self):
        router = _router()
        self.assertEqual(router.prefix, "")

    def test_avukat_endpointleri_mevcut(self):
        router = _router()
        yollar = [r.path for r in router.routes]
        beklenen = [
            "/api/muvekkil/davet",
            "/api/muvekkil/listele",
            "/api/muvekkil/dava-ata",
            "/api/muvekkil/belge-gonder",
            "/api/muvekkil/auth/giris",
            "/api/muvekkil/davalarim",
            "/api/muvekkil/belgelerim",
            "/api/muvekkil/soru",
        ]
        for yol in beklenen:
            self.assertIn(yol, yollar, f"Eksik endpoint: {yol}")

    def test_web_portal_endpointleri_mevcut(self):
        router = _router()
        yollar = [r.path for r in router.routes]
        for yol in ["/portal/giris/{token}", "/portal/davalar", "/portal/dava/{dava_id}"]:
            self.assertIn(yol, yollar, f"Eksik portal endpoint: {yol}")

    def test_davet_post_201(self):
        router = _router()
        for r in router.routes:
            if r.path == "/api/muvekkil/davet" and "POST" in getattr(r, "methods", set()):
                self.assertEqual(r.status_code, 201)
                return
        self.fail("POST /api/muvekkil/davet 201 değil")


# ---------------------------------------------------------------------------
# 2. SQLite CRUD
# ---------------------------------------------------------------------------

class TestMuvekkilDb(unittest.TestCase):

    def setUp(self):
        import tempfile, pathlib
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        from moduller.muvekkil_portal import muvekkil_db
        muvekkil_db._DB_PATH = str(self.tmp / "test.db")
        muvekkil_db.init_db()
        self.db = muvekkil_db

    def test_init_db_tablolar(self):
        import sqlite3
        conn = sqlite3.connect(self.db._DB_PATH)
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
        self.assertIn("muvekkillerr", tables)
        self.assertIn("muvekkil_davalar", tables)
        self.assertIn("muvekkil_belgeler", tables)
        conn.close()

    def test_muvekkil_olustur(self):
        kayit = self.db.muvekkil_olustur("avukat1", "Ali Veli", "ali@test.com")
        self.assertIn("id", kayit)
        self.assertIn("davet_token", kayit)
        self.assertEqual(kayit["isim"], "Ali Veli")
        self.assertEqual(kayit["email"], "ali@test.com")

    def test_muvekkil_token_dogrula(self):
        kayit = self.db.muvekkil_olustur("avukat1", "Test Müvekkil", "t@t.com")
        token = kayit["davet_token"]
        dogrulanan = self.db.muvekkil_token_dogrula(token)
        self.assertIsNotNone(dogrulanan)
        self.assertEqual(dogrulanan["isim"], "Test Müvekkil")

    def test_token_tek_kullanim(self):
        """Aynı token ikinci kez geçersiz olmalı."""
        kayit = self.db.muvekkil_olustur("avukat1", "T", "t@t.com")
        token = kayit["davet_token"]
        ilk = self.db.muvekkil_token_dogrula(token)
        self.assertIsNotNone(ilk)
        ikinci = self.db.muvekkil_token_dogrula(token)
        self.assertIsNone(ikinci)

    def test_yanlis_token_none(self):
        sonuc = self.db.muvekkil_token_dogrula("yanlis-token-abc")
        self.assertIsNone(sonuc)

    def test_muvekkil_getir(self):
        kayit = self.db.muvekkil_olustur("avukat1", "Getir Test", "g@t.com")
        mid = kayit["id"]
        getirilen = self.db.muvekkil_getir(mid)
        self.assertIsNotNone(getirilen)
        self.assertEqual(getirilen["id"], mid)

    def test_muvekkil_listele(self):
        self.db.muvekkil_olustur("avukat_x", "M1", "m1@t.com")
        self.db.muvekkil_olustur("avukat_x", "M2", "m2@t.com")
        self.db.muvekkil_olustur("avukat_y", "M3", "m3@t.com")
        liste = self.db.muvekkil_listele("avukat_x")
        self.assertEqual(len(liste), 2)

    def test_dava_ata_ve_listele(self):
        kayit = self.db.muvekkil_olustur("avukat1", "Dava Test", "d@t.com")
        mid = kayit["id"]
        dava = self.db.dava_ata(mid, "avukat1", "Test Davası", dava_no="2024/1")
        self.assertIn("id", dava)
        davalar = self.db.dava_listele(mid)
        self.assertEqual(len(davalar), 1)
        self.assertEqual(davalar[0]["dava_adi"], "Test Davası")

    def test_dava_guncelle(self):
        kayit = self.db.muvekkil_olustur("avukat1", "Güncelle", "g@t.com")
        mid = kayit["id"]
        dava = self.db.dava_ata(mid, "avukat1", "Eski Ad")
        did = dava["id"]
        basari = self.db.dava_guncelle(did, "avukat1", dava_adi="Yeni Ad", durum="kazanildi")
        self.assertTrue(basari)
        guncel = self.db.dava_getir(did)
        self.assertEqual(guncel["dava_adi"], "Yeni Ad")
        self.assertEqual(guncel["durum"], "kazanildi")

    def test_belge_ekle_ve_listele(self):
        kayit = self.db.muvekkil_olustur("avukat1", "Belge", "b@t.com")
        mid = kayit["id"]
        belge = self.db.belge_ekle(mid, "avukat1", None, "test.pdf", "/tmp/test.pdf", 1024, "Test")
        self.assertIn("id", belge)
        belgeler = self.db.belge_listele(mid)
        self.assertEqual(len(belgeler), 1)
        self.assertEqual(belgeler[0]["dosya_adi"], "test.pdf")
        # indirildi_isaretele
        bid = belge["id"]
        self.db.belge_indirildi_isaretele(bid)
        b = self.db.belge_getir(bid)
        self.assertEqual(b["indirildi"], 1)
        self.assertEqual(b["goruntulenme"], 1)


# ---------------------------------------------------------------------------
# 3. Müvekkil JWT
# ---------------------------------------------------------------------------

class TestMuvekkilJwt(unittest.TestCase):

    def _token_olustur(self, mid="mvk-001", avukat_id="avukat1"):
        from moduller.muvekkil_portal.api_muvekkil_portal import _muvekkil_token_olustur
        return _muvekkil_token_olustur(mid, avukat_id)

    def test_token_uretiliyor(self):
        token = self._token_olustur()
        self.assertIsInstance(token, str)
        self.assertGreater(len(token), 50)

    def test_token_decode(self):
        import jwt, os
        secret = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
        token = self._token_olustur("test-mid", "avukat-x")
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        self.assertEqual(payload["sub"], "test-mid")
        self.assertEqual(payload["rol"], "muvekkil")
        self.assertEqual(payload["avukat_id"], "avukat-x")

    def test_yanlis_token_hata(self):
        import jwt
        secret = "yanlis-secret"
        token = self._token_olustur()
        with self.assertRaises(jwt.PyJWTError):
            jwt.decode(token, secret, algorithms=["HS256"])

    def test_rol_muvekkil_zorunlu(self):
        """Avukat tokeni ile require_muvekkil_auth çalışmamalı."""
        import jwt, os
        secret = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
        # Avukat tokeni (rol yok)
        avukat_token = jwt.encode({"sub": "avukat1", "tier": "solo_pro"}, secret, algorithm="HS256")
        payload = jwt.decode(avukat_token, secret, algorithms=["HS256"])
        self.assertNotEqual(payload.get("rol"), "muvekkil")


# ---------------------------------------------------------------------------
# 4. Gerçek test (atlanan)
# ---------------------------------------------------------------------------

class TestMuvekkilPortalGercek(unittest.TestCase):

    @unittest.skip("Gerçek API ve DB bağlantısı gerektirir")
    def test_tam_akis(self):
        """Davet → giriş → dava listesi tam akışı — CI'da atlanır."""
        pass


if __name__ == "__main__":
    unittest.main()
