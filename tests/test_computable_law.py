"""
tests/test_computable_law.py — B1: Computable Law Stüdyosu testleri

Gruplar:
  TestComputableLawEndpointler  — 5 test: router, Pydantic modeller
  TestComputableLawDb           — 8 test: CRUD, sil, listele
  TestDavaGec                   — 6 test: karar ağacından geçiş mantığı
  TestJsonHelpers               — 2 test: JSON temizle + ağaç doğrula
  TestComputableLawGercek       — 1 test: gerçek pipeline (Together AI gerektirir)

Toplam: 22 test
"""

import json
import os
import sqlite3
import tempfile
import uuid
from typing import Generator
from contextlib import contextmanager

import pytest

has_together = bool(os.getenv("TOGETHERAI_API_KEY"))
skip_no_together = pytest.mark.skipif(
    not has_together, reason="TOGETHERAI_API_KEY eksik"
)

# ===========================================================================
# TestComputableLawEndpointler
# ===========================================================================

class TestComputableLawEndpointler:

    def test_router_import(self):
        from moduller.computable_law.api_computable_law import router
        assert router is not None

    def test_endpoint_paths_exist(self):
        from moduller.computable_law.api_computable_law import router
        yollar = {r.path for r in router.routes}
        assert "/api/computable-law/madde-analiz"           in yollar
        assert "/api/computable-law/sonuc/{job_id}"         in yollar
        assert "/api/computable-law/agaclar"                in yollar
        assert "/api/computable-law/agac/{agac_id}"         in yollar
        assert "/api/computable-law/dava-degerlendir"       in yollar

    def test_delete_path_exist(self):
        from moduller.computable_law.api_computable_law import router
        yollar = {r.path for r in router.routes}
        assert "/api/computable-law/agac/{agac_id}" in yollar

    def test_export_path_exist(self):
        from moduller.computable_law.api_computable_law import router
        yollar = {r.path for r in router.routes}
        assert "/api/computable-law/agac/{agac_id}/export" in yollar

    def test_pydantic_madde_girdi_valid(self):
        from moduller.computable_law.api_computable_law import MaddeAnalizGirdi
        g = MaddeAnalizGirdi(
            madde_metni="Hukuka veya ahlaka aykırı konulu sözleşmeler kesin hükümsüzdür.",
            kanun="TBK",
            madde_no="27",
            ad="Kesin Hükümsüzlük",
        )
        assert g.kanun == "TBK"
        assert g.madde_no == "27"

    def test_pydantic_madde_min_length(self):
        from moduller.computable_law.api_computable_law import MaddeAnalizGirdi
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            MaddeAnalizGirdi(madde_metni="Kısa")  # < 20 karakter


# ===========================================================================
# TestComputableLawDb
# ===========================================================================

def _tmp_db():
    """Geçici DB döner; test sonrası temizler."""
    f = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    f.close()
    return f.name


class TestComputableLawDb:

    def _hazirla(self):
        """Geçici DB ile init_db çağrısı; orijinal path'i döner."""
        from moduller.computable_law import computable_law_db as _cldb
        db_yolu = _tmp_db()
        original = _cldb._DB_PATH
        _cldb._DB_PATH = db_yolu
        _cldb.init_db()
        return _cldb, db_yolu, original

    def _temizle(self, _cldb, db_yolu, original):
        _cldb._DB_PATH = original
        try:
            os.unlink(db_yolu)
        except Exception:
            pass

    def _kaydet(self, _cldb, kullanici="av", ad="TBK 27"):
        return _cldb.agac_kaydet(
            kullanici=kullanici,
            ad=ad,
            kanun="TBK",
            madde="27",
            madde_metni="Hukuka aykırı sözleşmeler geçersizdir.",
            dugumler=[{"id": "D1", "soru": "Hukuka aykırı mı?", "evet": "S1", "hayir": "S2"}],
            sonuclar=[
                {"id": "S1", "karar": "Geçersiz", "dayanak": "TBK 27", "tip": "gecersizlik"},
                {"id": "S2", "karar": "Geçerli",  "dayanak": "TBK 27", "tip": "hak"},
            ],
        )

    def test_init_db_tablo_olusturur(self):
        _cldb, db_yolu, original = self._hazirla()
        try:
            con = sqlite3.connect(db_yolu)
            tablolar = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            assert "computable_law_agaclar" in tablolar
            con.close()
        finally:
            self._temizle(_cldb, db_yolu, original)

    def test_agac_kaydet_ve_getir(self):
        _cldb, db_yolu, original = self._hazirla()
        try:
            kayit = self._kaydet(_cldb)
            assert "id" in kayit
            assert kayit["kanun"] == "TBK"
            assert len(kayit["dugumler"]) == 1

            mevcut = _cldb.agac_getir(kayit["id"])
            assert mevcut is not None
            assert mevcut["ad"] == "TBK 27"
        finally:
            self._temizle(_cldb, db_yolu, original)

    def test_agac_getir_yok(self):
        _cldb, db_yolu, original = self._hazirla()
        try:
            assert _cldb.agac_getir(str(uuid.uuid4())) is None
        finally:
            self._temizle(_cldb, db_yolu, original)

    def test_agac_listele_bos(self):
        _cldb, db_yolu, original = self._hazirla()
        try:
            assert _cldb.agac_listele("yok") == []
        finally:
            self._temizle(_cldb, db_yolu, original)

    def test_agac_listele_coklu(self):
        _cldb, db_yolu, original = self._hazirla()
        try:
            self._kaydet(_cldb, ad="Agac1")
            self._kaydet(_cldb, ad="Agac2")
            liste = _cldb.agac_listele("av")
            assert len(liste) == 2
            # Özet — dugumler yok
            assert "dugumler" not in liste[0]
        finally:
            self._temizle(_cldb, db_yolu, original)

    def test_agac_sil(self):
        _cldb, db_yolu, original = self._hazirla()
        try:
            kayit = self._kaydet(_cldb)
            silindi = _cldb.agac_sil(kayit["id"], "av")
            assert silindi is True
            assert _cldb.agac_getir(kayit["id"]) is None
        finally:
            self._temizle(_cldb, db_yolu, original)

    def test_agac_sil_farkli_kullanici(self):
        """Farklı kullanıcı silemez."""
        _cldb, db_yolu, original = self._hazirla()
        try:
            kayit = self._kaydet(_cldb, kullanici="av1")
            silindi = _cldb.agac_sil(kayit["id"], "av2")
            assert silindi is False
            assert _cldb.agac_getir(kayit["id"]) is not None
        finally:
            self._temizle(_cldb, db_yolu, original)

    def test_dugumler_json_parse(self):
        """Kayıt sonrası dugumler liste olarak döner."""
        _cldb, db_yolu, original = self._hazirla()
        try:
            kayit = self._kaydet(_cldb)
            assert isinstance(kayit["dugumler"], list)
            assert isinstance(kayit["sonuclar"], list)
            assert kayit["dugumler"][0]["id"] == "D1"
        finally:
            self._temizle(_cldb, db_yolu, original)


# ===========================================================================
# TestDavaGec — _dava_gec saf Python mantığı
# ===========================================================================

class TestDavaGec:
    """api_computable_law._dava_gec() fonksiyonunu test eder."""

    @staticmethod
    def _agac():
        """Basit 2-düğümlü test ağacı."""
        dugumler = [
            {"id": "D1", "soru": "Hukuka aykırı mı?", "evet": "S1", "hayir": "D2"},
            {"id": "D2", "soru": "Ahlaka aykırı mı?", "evet": "S1", "hayir": "S2"},
        ]
        sonuclar = [
            {"id": "S1", "karar": "Kesin hükümsüz",  "dayanak": "TBK 27", "tip": "gecersizlik"},
            {"id": "S2", "karar": "Geçerli sözleşme", "dayanak": "TBK 27", "tip": "hak"},
        ]
        return dugumler, sonuclar

    def test_ilk_soru_bos_cevaplar(self):
        from moduller.computable_law.api_computable_law import _dava_gec
        dugumler, sonuclar = self._agac()
        sonuc = _dava_gec(dugumler, sonuclar, {})
        assert sonuc["tamamlandi"] is False
        assert sonuc["mevcut_dugum"]["id"] == "D1"
        assert sonuc["gecilen_yol"] == []

    def test_evet_yolunu_izle(self):
        from moduller.computable_law.api_computable_law import _dava_gec
        dugumler, sonuclar = self._agac()
        # D1 evet → S1 (sonuç)
        sonuc = _dava_gec(dugumler, sonuclar, {"D1": "evet"})
        assert sonuc["tamamlandi"] is True
        assert sonuc["sonuc"]["id"] == "S1"
        assert len(sonuc["gecilen_yol"]) == 1
        assert sonuc["gecilen_yol"][0]["cevap"] == "evet"

    def test_hayir_yolunu_izle_sonuca_ulasana_dek(self):
        from moduller.computable_law.api_computable_law import _dava_gec
        dugumler, sonuclar = self._agac()
        # D1 hayir → D2; D2 hayir → S2
        sonuc = _dava_gec(dugumler, sonuclar, {"D1": "hayir", "D2": "hayir"})
        assert sonuc["tamamlandi"] is True
        assert sonuc["sonuc"]["id"] == "S2"
        assert len(sonuc["gecilen_yol"]) == 2

    def test_gecis_yolunun_ortasinda_dur(self):
        from moduller.computable_law.api_computable_law import _dava_gec
        dugumler, sonuclar = self._agac()
        # D1 hayir → D2; D2 için cevap yok → D2'de dur
        sonuc = _dava_gec(dugumler, sonuclar, {"D1": "hayir"})
        assert sonuc["tamamlandi"] is False
        assert sonuc["mevcut_dugum"]["id"] == "D2"

    def test_gecilen_yol_sirasi(self):
        from moduller.computable_law.api_computable_law import _dava_gec
        dugumler, sonuclar = self._agac()
        sonuc = _dava_gec(dugumler, sonuclar, {"D1": "hayir", "D2": "evet"})
        yol = sonuc["gecilen_yol"]
        assert yol[0]["dugum_id"] == "D1"
        assert yol[1]["dugum_id"] == "D2"

    def test_bilinmeyen_agac(self):
        """D1 olmayan ağaç — tamamlanmamış döner."""
        from moduller.computable_law.api_computable_law import _dava_gec
        sonuc = _dava_gec([], [], {})
        assert sonuc["tamamlandi"] is False
        assert sonuc["sonuc"] is None


# ===========================================================================
# TestJsonHelpers — yardımcılar
# ===========================================================================

class TestJsonHelpers:

    def test_json_temizle_ham(self):
        from moduller.computable_law.api_computable_law import _json_temizle
        ham = '{"kanun": "TBK"}'
        assert _json_temizle(ham) == '{"kanun": "TBK"}'

    def test_agac_dogrula_eksik_alanlar(self):
        from moduller.computable_law.api_computable_law import _agac_dogrula
        cikis = _agac_dogrula({"kanun": "TBK"})
        assert cikis["kanun"] == "TBK"
        assert isinstance(cikis["dugumler"], list)
        assert isinstance(cikis["sonuclar"], list)
        assert cikis["ad"] == ""


# ===========================================================================
# TestExport — JSON/YAML export
# ===========================================================================

class TestExport:

    def _kayitli_agac(self):
        from moduller.computable_law import computable_law_db as _cldb
        f = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        f.close()
        original = _cldb._DB_PATH
        _cldb._DB_PATH = f.name
        _cldb.init_db()
        kayit = _cldb.agac_kaydet(
            kullanici="av",
            ad="TBK 27",
            kanun="TBK",
            madde="27",
            madde_metni="Hukuka aykırı sözleşmeler geçersizdir.",
            dugumler=[{"id": "D1", "soru": "Hukuka aykırı mı?", "evet": "S1", "hayir": "S2"}],
            sonuclar=[
                {"id": "S1", "karar": "Geçersiz", "dayanak": "TBK 27", "tip": "gecersizlik"},
                {"id": "S2", "karar": "Geçerli",  "dayanak": "TBK 27", "tip": "hak"},
            ],
        )
        return _cldb, f.name, original, kayit

    def test_export_json_format(self):
        import yaml as _yaml
        _cldb, db_yolu, original, kayit = self._kayitli_agac()
        try:
            from moduller.computable_law.api_computable_law import agac_export
            resp = agac_export(agac_id=kayit["id"], format="json", kullanici="av")
            assert resp.media_type == "application/json"
            parsed = json.loads(resp.body)
            assert parsed["kanun"] == "TBK"
            assert isinstance(parsed["dugumler"], list)
        finally:
            _cldb._DB_PATH = original
            try: os.unlink(db_yolu)
            except Exception: pass

    def test_export_yaml_format(self):
        import yaml as _yaml
        _cldb, db_yolu, original, kayit = self._kayitli_agac()
        try:
            from moduller.computable_law.api_computable_law import agac_export
            resp = agac_export(agac_id=kayit["id"], format="yaml", kullanici="av")
            assert "yaml" in resp.media_type
            parsed = _yaml.safe_load(resp.body)
            assert parsed["kanun"] == "TBK"
        finally:
            _cldb._DB_PATH = original
            try: os.unlink(db_yolu)
            except Exception: pass


# ===========================================================================
# TestComputableLawGercek — gerçek LLM
# ===========================================================================

class TestComputableLawGercek:

    @skip_no_together
    def test_pipeline_computable_law_json(self):
        """reasoning_pipeline 'computable_law' → geçerli ağaç JSON döner."""
        import asyncio, json
        from services.pipeline_service import reasoning_pipeline
        from moduller.computable_law.api_computable_law import _json_temizle, _agac_dogrula

        prompt = (
            "Kanun Maddesi:\n"
            "Hukuka veya ahlaka aykırı konulu sözleşmeler ve hukuka aykırı amaç güden sözleşmeler kesin hükümsüzdür.\n\n"
            "Kanun: TBK\n"
            "Madde No: 27"
        )
        result = asyncio.run(reasoning_pipeline(
            prompt=prompt, context="",
            task_type="computable_law", output_format="json",
        ))
        assert "output" in result
        temiz = _json_temizle(result["output"])
        parsed = json.loads(temiz)
        agac = _agac_dogrula(parsed)

        assert isinstance(agac["dugumler"], list)
        assert len(agac["dugumler"]) >= 1
        assert isinstance(agac["sonuclar"], list)
        assert agac["dugumler"][0]["id"] == "D1"
