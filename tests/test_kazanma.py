"""
tests/test_kazanma.py — A1: Kazanma Olasılığı Analizi testleri

Gruplar:
  TestKazanmaEndpointler   — 5 test: router paths, Pydantic model
  TestKazanmaDb            — 10 test: CRUD, gercek_sonuc, dogruluk istatistigi
  TestKazanmaJsonHelpers   — 4 test: _json_temizle, _json_dogrula
  TestKazanmaGercek        — 1 test: gerçek pipeline (Together AI gerektirir)

Toplam: 20 test
"""

import json
import os
import sqlite3
import tempfile
import uuid
from contextlib import contextmanager
from typing import Generator
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Together AI kontrolü
# ---------------------------------------------------------------------------
has_together = bool(os.getenv("TOGETHERAI_API_KEY"))
skip_no_together = pytest.mark.skipif(
    not has_together, reason="TOGETHERAI_API_KEY eksik — gerçek API testi atlanıyor"
)


# ===========================================================================
# TestKazanmaEndpointler — router yapısı ve Pydantic model
# ===========================================================================

class TestKazanmaEndpointler:
    """Router yolları ve Pydantic model doğrulaması."""

    def test_router_import(self):
        from moduller.kazanma.api_kazanma import router
        assert router is not None

    def test_endpoint_paths_exist(self):
        from moduller.kazanma.api_kazanma import router
        yollar = {r.path for r in router.routes}
        assert "/api/kazanma/analiz"          in yollar
        assert "/api/kazanma/sonuc/{job_id}"  in yollar
        assert "/api/kazanma/kaydet"          in yollar
        assert "/api/kazanma/gecmis"          in yollar
        assert "/api/kazanma/dogruluk"        in yollar

    def test_gercek_sonuc_path_exists(self):
        from moduller.kazanma.api_kazanma import router
        yollar = {r.path for r in router.routes}
        assert "/api/kazanma/{tahmin_id}/gercek-sonuc" in yollar

    def test_pydantic_model_valid(self):
        from moduller.kazanma.api_kazanma import KazanmaAnalizGirdi
        girdi = KazanmaAnalizGirdi(
            dava_ozeti="Bu bir kira uyuşmazlığıdır. Kiracı kira bedelini ödememektedir ve tahliye talep edilmektedir.",
            dava_turu="Kira",
            deliller="Kira sözleşmesi, banka kayıtları",
            ek_bilgi="Ankara 5. Sulh Hukuk",
        )
        assert girdi.dava_ozeti.startswith("Bu bir kira")
        assert girdi.dava_turu == "Kira"

    def test_pydantic_model_min_length(self):
        from moduller.kazanma.api_kazanma import KazanmaAnalizGirdi
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            KazanmaAnalizGirdi(dava_ozeti="Kısa")  # < 30 karakter


# ===========================================================================
# TestKazanmaDb — SQLite CRUD + doğruluk mantığı
# ===========================================================================

@contextmanager
def _geçici_db() -> Generator:
    """Her test için izole SQLite DB."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_yolu = f.name

    original_db_path = None
    from moduller.kazanma import kazanma_db as _kdb

    original_db_path = _kdb._DB_PATH
    _kdb._DB_PATH = db_yolu
    _kdb._con.__wrapped__ = None  # önbelleği sıfırla (varsa)

    try:
        _kdb.init_db()
        yield _kdb, db_yolu
    finally:
        _kdb._DB_PATH = original_db_path
        try:
            os.unlink(db_yolu)
        except Exception:
            pass


class TestKazanmaDb:
    """kazanma_db.py CRUD ve doğruluk mantığı testleri."""

    def _kaydet(self, kdb, **overrides):
        """Varsayılan verilerle tahmin kaydeder."""
        veri = dict(
            kullanici="test_avukat",
            dava_ozeti="Kira bedelini ödemeyen kiracı hakkında tahliye davası.",
            dava_turu="Kira",
            kazanma_olasiligi=72,
            guven_araligi_alt=58,
            guven_araligi_ust=86,
            kritik_faktorler=[{"faktor": "Kira sözleşmesi", "etki": "Olumlu", "agirlik": 9}],
            risk_faktorleri=["Tanık eksikliği"],
            ictihat_referanslari=[{"karar_no": "2023/111", "mahkeme": "Yargıtay 6.HD", "benzerlik": 85, "ozet": "Benzer tahliye davası"}],
            strateji_onerisi="Delilleri güçlendirin.",
            genel_degerlendirme="Kuvvetli bir dava.",
        )
        veri.update(overrides)
        from moduller.kazanma import kazanma_db as kdb_module
        # Geçici DB'yi kullan
        return kdb_module.tahmin_kaydet(**veri)

    def test_init_db_tablo_olusturur(self):
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            con = sqlite3.connect(db_yolu)
            tablolar = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            assert "kazanma_tahminler" in tablolar
            con.close()
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_tahmin_kaydet_ve_getir(self):
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            kayit = _kdb.tahmin_kaydet(
                kullanici="avukat1",
                dava_ozeti="İş davası işçi tazminat talebi hakkında.",
                dava_turu="İş",
                kazanma_olasiligi=65,
                guven_araligi_alt=50,
                guven_araligi_ust=80,
                kritik_faktorler=[],
                risk_faktorleri=[],
                ictihat_referanslari=[],
                strateji_onerisi="",
                genel_degerlendirme="Makul şans.",
            )
            assert "id" in kayit
            assert kayit["kazanma_olasiligi"] == 65

            mevcut = _kdb.tahmin_getir(kayit["id"])
            assert mevcut is not None
            assert mevcut["kullanici"] == "avukat1"
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_tahmin_getir_yok(self):
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            sonuc = _kdb.tahmin_getir(str(uuid.uuid4()))
            assert sonuc is None
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_tahmin_listele_bos(self):
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            liste = _kdb.tahmin_listele("yok_kullanici")
            assert liste == []
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_tahmin_listele_limit(self):
        """25 kayıt ekle → listele 20 döner."""
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            for _ in range(25):
                _kdb.tahmin_kaydet(
                    kullanici="u",
                    dava_ozeti="Kira bedelini ödemeyen kiracı hakkında tahliye davası.",
                    dava_turu="",
                    kazanma_olasiligi=50,
                    guven_araligi_alt=35,
                    guven_araligi_ust=65,
                    kritik_faktorler=[],
                    risk_faktorleri=[],
                    ictihat_referanslari=[],
                    strateji_onerisi="",
                    genel_degerlendirme="",
                )
            liste = _kdb.tahmin_listele("u")
            assert len(liste) == 20
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_gercek_sonuc_kaydet(self):
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            kayit = _kdb.tahmin_kaydet(
                kullanici="av",
                dava_ozeti="Kira bedelini ödemeyen kiracı hakkında tahliye davası.",
                dava_turu="",
                kazanma_olasiligi=70,
                guven_araligi_alt=55,
                guven_araligi_ust=85,
                kritik_faktorler=[],
                risk_faktorleri=[],
                ictihat_referanslari=[],
                strateji_onerisi="",
                genel_degerlendirme="",
            )
            guncellendi = _kdb.gercek_sonuc_kaydet(kayit["id"], "av", "kazandi")
            assert guncellendi is not None
            assert guncellendi["gercek_sonuc"] == "kazandi"
            # olasilik 70 >= 50 → tahmin_dogru = 1
            assert guncellendi["tahmin_dogru"] == 1
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_gercek_sonuc_yanlis_tahmin(self):
        """Yüksek olasilik ama kaybetti → tahmin_dogru=0."""
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            kayit = _kdb.tahmin_kaydet(
                kullanici="av",
                dava_ozeti="Kira bedelini ödemeyen kiracı hakkında tahliye davası.",
                dava_turu="",
                kazanma_olasiligi=80,
                guven_araligi_alt=65,
                guven_araligi_ust=95,
                kritik_faktorler=[],
                risk_faktorleri=[],
                ictihat_referanslari=[],
                strateji_onerisi="",
                genel_degerlendirme="",
            )
            guncellendi = _kdb.gercek_sonuc_kaydet(kayit["id"], "av", "kaybetti")
            # olasilik 80 >= 50 ama kaybetti → tahmin_dogru = 0
            assert guncellendi["tahmin_dogru"] == 0
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_gercek_sonuc_dusuk_olasilik_kaybetti(self):
        """Düşük olasilik ve kaybetti → tahmin_dogru=1."""
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            kayit = _kdb.tahmin_kaydet(
                kullanici="av",
                dava_ozeti="Kira bedelini ödemeyen kiracı hakkında tahliye davası.",
                dava_turu="",
                kazanma_olasiligi=30,
                guven_araligi_alt=15,
                guven_araligi_ust=45,
                kritik_faktorler=[],
                risk_faktorleri=[],
                ictihat_referanslari=[],
                strateji_onerisi="",
                genel_degerlendirme="",
            )
            guncellendi = _kdb.gercek_sonuc_kaydet(kayit["id"], "av", "kaybetti")
            # olasilik 30 < 50 ve kaybetti → tahmin_dogru = 1
            assert guncellendi["tahmin_dogru"] == 1
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_gercek_sonuc_yok_kullanici(self):
        """Başka kullanıcı güncelleyemez."""
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            kayit = _kdb.tahmin_kaydet(
                kullanici="av1",
                dava_ozeti="Kira bedelini ödemeyen kiracı hakkında tahliye davası.",
                dava_turu="",
                kazanma_olasiligi=60,
                guven_araligi_alt=45,
                guven_araligi_ust=75,
                kritik_faktorler=[],
                risk_faktorleri=[],
                ictihat_referanslari=[],
                strateji_onerisi="",
                genel_degerlendirme="",
            )
            sonuc = _kdb.gercek_sonuc_kaydet(kayit["id"], "av2", "kazandi")
            assert sonuc is None  # farklı kullanıcı → None
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_dogruluk_istatistigi_bos(self):
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()
            istatistik = _kdb.dogruluk_istatistigi("kimse")
            assert istatistik["toplam"] == 0
            assert istatistik["dogru"] == 0
            assert istatistik["oran"] == 0.0  # boş → 0.0
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)

    def test_dogruluk_istatistigi_hesap(self):
        """3 tahmin: 2 doğru, 1 yanlış → oran 0.67."""
        from moduller.kazanma import kazanma_db as _kdb
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_yolu = f.name
        original = _kdb._DB_PATH
        _kdb._DB_PATH = db_yolu
        try:
            _kdb.init_db()

            def kaydet_ve_guncelle(olasilik, gercek):
                k = _kdb.tahmin_kaydet(
                    kullanici="av",
                    dava_ozeti="Kira bedelini ödemeyen kiracı hakkında tahliye davası.",
                    dava_turu="",
                    kazanma_olasiligi=olasilik,
                    guven_araligi_alt=0,
                    guven_araligi_ust=100,
                    kritik_faktorler=[],
                    risk_faktorleri=[],
                    ictihat_referanslari=[],
                    strateji_onerisi="",
                    genel_degerlendirme="",
                )
                _kdb.gercek_sonuc_kaydet(k["id"], "av", gercek)

            kaydet_ve_guncelle(75, "kazandi")   # dogru (75>=50, kazandi)
            kaydet_ve_guncelle(80, "kazandi")   # dogru
            kaydet_ve_guncelle(70, "kaybetti")  # yanlis (70>=50 ama kaybetti)

            ist = _kdb.dogruluk_istatistigi("av")
            assert ist["toplam"] == 3
            assert ist["dogru"] == 2
            # oran yüzde olarak — 2/3*100 ≈ 66.7
            assert abs(ist["oran"] - 66.7) < 0.5
        finally:
            _kdb._DB_PATH = original
            os.unlink(db_yolu)


# ===========================================================================
# TestKazanmaJsonHelpers — _json_temizle ve _json_dogrula
# ===========================================================================

class TestKazanmaJsonHelpers:
    """api_kazanma.py yardımcı fonksiyonları."""

    def test_json_temizle_ham(self):
        from moduller.kazanma.api_kazanma import _json_temizle
        ham = '{"kazanma_olasiligi": 70}'
        assert _json_temizle(ham) == '{"kazanma_olasiligi": 70}'

    def test_json_temizle_kod_blogu(self):
        from moduller.kazanma.api_kazanma import _json_temizle
        blok = '```json\n{"kazanma_olasiligi": 70}\n```'
        temiz = _json_temizle(blok)
        assert temiz == '{"kazanma_olasiligi": 70}'

    def test_json_dogrula_tam(self):
        from moduller.kazanma.api_kazanma import _json_dogrula
        giris = {
            "kazanma_olasiligi": 75,
            "guven_araligi": {"alt": 60, "ust": 90},
            "kritik_faktorler": [{"faktor": "Sözleşme", "etki": "Olumlu", "agirlik": 9}],
            "risk_faktorleri": ["Delil eksikliği"],
            "ictihat_referanslari": [{"karar_no": "2023/1", "mahkeme": "Y.6.HD", "benzerlik": 80, "ozet": "..."}],
            "strateji_onerisi": "Delil toplayın.",
            "genel_degerlendirme": "İyi şanslar.",
        }
        cikis = _json_dogrula(giris)
        assert cikis["kazanma_olasiligi"] == 75
        assert cikis["guven_araligi_alt"] == 60
        assert cikis["guven_araligi_ust"] == 90

    def test_json_dogrula_eksik_alanlar(self):
        """Eksik alanlar varsayılan değerlerle doldurulmalı."""
        from moduller.kazanma.api_kazanma import _json_dogrula
        cikis = _json_dogrula({"kazanma_olasiligi": 55})
        assert cikis["kazanma_olasiligi"] == 55
        assert isinstance(cikis["kritik_faktorler"], list)
        assert isinstance(cikis["risk_faktorleri"], list)
        assert isinstance(cikis["ictihat_referanslari"], list)
        assert cikis["strateji_onerisi"] == ""
        assert cikis["genel_degerlendirme"] == ""


# ===========================================================================
# TestKazanmaGercek — gerçek Together AI pipeline
# ===========================================================================

class TestKazanmaGercek:
    """Gerçek LLM pipeline testi — TOGETHERAI_API_KEY gerektirir."""

    @skip_no_together
    def test_pipeline_kazanma_json(self):
        """reasoning_pipeline 'kazanma' task_type → geçerli JSON döner."""
        import asyncio
        from services.pipeline_service import reasoning_pipeline

        prompt = (
            "Dava Özeti:\n"
            "Müvekkil, kiralayanın haksız yere tahliye talep ettiğini iddia etmektedir. "
            "Kira sözleşmesi 3 yıllık olup 2 yıl dolmadan fesih bildiriminde bulunulmuştur. "
            "TBK 347 kapsamında kira süresi dolmadan fesih hakkı tartışmalıdır.\n\n"
            "Dava Türü: Kira\n"
            "Mevcut Deliller: Kira sözleşmesi, fesih bildirimi, banka dekontları"
        )

        result = asyncio.run(
            reasoning_pipeline(
                prompt=prompt,
                context="",
                task_type="kazanma",
                output_format="json",
            )
        )

        assert "output" in result
        output_str = result["output"]

        # JSON parse edilebilmeli
        from moduller.kazanma.api_kazanma import _json_temizle, _json_dogrula
        temiz = _json_temizle(output_str)
        parsed = json.loads(temiz)
        analiz = _json_dogrula(parsed)

        assert 0 <= analiz["kazanma_olasiligi"] <= 100
        assert analiz["guven_araligi_alt"] <= analiz["guven_araligi_ust"]
