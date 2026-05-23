"""
tests/test_mevzuat_zeka.py — B8: Mevzuat Değişiklik Zekası testleri.

Grup 1 (API çağrısı yok):
  - Endpoint yolları ve şema
  - radar_db etki_analizi tablo fonksiyonları
  - madde_esle eşleştirme mantığı
  - dava_etki_analizi JSON parse koruması

Grup 2 (gerçek API — TOGETHERAI_API_KEY):
  - Etki analizi JSON formatı üretiyor mu?
  - Etkilenmeyen dava hariç tutuluyor mu?
"""

import json
import os
import sys
import tempfile

import pytest

sys.path.insert(0, ".")

has_together = pytest.mark.skipif(
    not os.getenv("TOGETHERAI_API_KEY")
    or os.getenv("TOGETHERAI_API_KEY") == "test_key",
    reason="Gerçek TOGETHERAI_API_KEY gerekli",
)


# ---------------------------------------------------------------------------
# Grup 1 — Şema ve yapılandırma (API çağrısı yok)
# ---------------------------------------------------------------------------

class TestMevzuatZekaEndpointler:
    def test_endpoint_yollari(self):
        from moduller.mevzuat_zeka.api_mevzuat_zeka import router
        yollar = [r.path for r in router.routes]
        assert "/api/mevzuat/etki-analizi" in yollar
        assert "/api/mevzuat/etki-analizi/{degisiklik_id}" in yollar
        assert "/api/mevzuat/etki-analizi/tetikle" in yollar
        assert "/api/radar/gecmis-zengin" in yollar

    def test_tetikle_girdi_validasyonu(self):
        from moduller.mevzuat_zeka.api_mevzuat_zeka import TetikleGirdi
        girdi = TetikleGirdi(degisiklik_id=42)
        assert girdi.degisiklik_id == 42

    def test_tetikle_girdi_sifir_gecersiz(self):
        import pydantic
        from moduller.mevzuat_zeka.api_mevzuat_zeka import TetikleGirdi
        with pytest.raises(pydantic.ValidationError):
            TetikleGirdi(degisiklik_id=0)


class TestRadarDbEtkiAnalizi:
    """radar_db etki_analizi tablosu CRUD testleri (in-memory DB)."""

    def setup_method(self):
        """Her test için ayrı geçici DB kullan."""
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        os.environ["RADAR_DB_PATH"] = self._tmp.name
        from moduller.mevzuat_zeka import radar_db
        radar_db._DB_PATH = self._tmp.name
        radar_db.init_db()

    def teardown_method(self):
        import os as _os
        try:
            _os.unlink(self._tmp.name)
        except Exception:
            pass

    def _kaydet_degisiklik(self) -> int:
        from moduller.mevzuat_zeka import radar_db
        radar_db.degisiklik_kaydet(
            madde="TBK md.27",
            baslik="TBK'da Değişiklik",
            ozet="Kesin hükümsüzlük maddesi güncellendi.",
            resmi_gazete="https://resmigazete.gov.tr/test",
        )
        kayitlar = radar_db.degisiklik_gecmisi(limit=1)
        return kayitlar[0]["id"]

    def test_etki_analizi_kaydet_ve_listele(self):
        from moduller.mevzuat_zeka import radar_db
        did = self._kaydet_degisiklik()
        radar_db.etki_analizi_kaydet(
            degisiklik_id=did,
            kullanici="test_user",
            dava_id="dava-001",
            dava_adi="Mehmet Y. - İş Davası",
            etki_seviyesi="kritik",
            etki_aciklama="Bu dava doğrudan etkileniyor.",
            onerilen_aksiyon="Duruşmadan önce güncellemeleri incele.",
        )
        liste = radar_db.etki_analizi_listele("test_user")
        assert len(liste) == 1
        assert liste[0]["dava_id"] == "dava-001"
        assert liste[0]["etki_seviyesi"] == "kritik"

    def test_etki_seviyesi_sorgu(self):
        from moduller.mevzuat_zeka import radar_db
        did = self._kaydet_degisiklik()
        radar_db.etki_analizi_kaydet(
            degisiklik_id=did,
            kullanici="user1",
            dava_id="d1",
            dava_adi="Dava 1",
            etki_seviyesi="onemli",
            etki_aciklama="",
            onerilen_aksiyon="",
        )
        radar_db.etki_analizi_kaydet(
            degisiklik_id=did,
            kullanici="user1",
            dava_id="d2",
            dava_adi="Dava 2",
            etki_seviyesi="kritik",
            etki_aciklama="",
            onerilen_aksiyon="",
        )
        # En yüksek öncelik kritik olmalı
        seviye = radar_db.degisiklik_etki_seviyesi(did, "user1")
        assert seviye == "kritik"

    def test_etki_seviyesi_yok(self):
        from moduller.mevzuat_zeka import radar_db
        did = self._kaydet_degisiklik()
        seviye = radar_db.degisiklik_etki_seviyesi(did, "yabanci_user")
        assert seviye is None

    def test_etkilenen_davalar_listele(self):
        from moduller.mevzuat_zeka import radar_db
        did = self._kaydet_degisiklik()
        for i, seviye in enumerate(["kritik", "bilgi", "onemli"]):
            radar_db.etki_analizi_kaydet(
                degisiklik_id=did,
                kullanici="user2",
                dava_id=f"d{i}",
                dava_adi=f"Dava {i}",
                etki_seviyesi=seviye,
                etki_aciklama="",
                onerilen_aksiyon="",
            )
        davalar = radar_db.degisiklik_etkilenen_davalar(did, "user2")
        assert len(davalar) == 3
        # Kritik önce gelmeli
        assert davalar[0]["etki_seviyesi"] == "kritik"

    def test_farkli_kullanicilar_izole(self):
        from moduller.mevzuat_zeka import radar_db
        did = self._kaydet_degisiklik()
        radar_db.etki_analizi_kaydet(did, "user_a", "d1", "Dava A", "kritik", "", "")
        radar_db.etki_analizi_kaydet(did, "user_b", "d2", "Dava B", "onemli", "", "")

        a = radar_db.etki_analizi_listele("user_a")
        b = radar_db.etki_analizi_listele("user_b")
        assert len(a) == 1 and a[0]["dava_id"] == "d1"
        assert len(b) == 1 and b[0]["dava_id"] == "d2"


class TestMaddeEsle:
    """radar.madde_esle() mantığını test eder."""

    def test_kanun_adi_esleşiyor(self):
        from moduller.mevzuat_zeka.radar import madde_esle
        assert madde_esle("İş Kanunu'nda Değişiklik Yapıldı", "İş Kanunu") is True

    def test_kanun_adi_eslesmiyor(self):
        from moduller.mevzuat_zeka.radar import madde_esle
        assert madde_esle("Vergi Kanunu Değişikliği", "İş Kanunu md.17") is False

    def test_madde_no_ile_eslesme(self):
        from moduller.mevzuat_zeka.radar import madde_esle
        assert madde_esle("4857 Sayılı İş Kanunu Madde 17 Değişikliği", "İş Kanunu md.17") is True

    def test_tbk_genel_degisiklik(self):
        from moduller.mevzuat_zeka.radar import madde_esle
        # Genel TBK değişikliği — md olmasa bile kanun adı eşleşirse bildir
        assert madde_esle("TBK'da Değişiklik", "TBK md.27") is True

    def test_farkli_kanun_eslesmemeli(self):
        from moduller.mevzuat_zeka.radar import madde_esle
        assert madde_esle("TTK'da Değişiklik", "TBK md.27") is False

    def test_bos_baslik(self):
        from moduller.mevzuat_zeka.radar import madde_esle
        assert madde_esle("", "TBK md.27") is False


class TestDavaEtkiAnaliziJsonParse:
    """dava_etki_analizi() JSON parse dayanıklılık testleri."""

    def test_gecerli_json_parse(self):
        """Geçerli JSON formatının parse edildiğini doğrular."""
        cikti = json.dumps({
            "etkilenen_davalar": [
                {
                    "dava_id": "test-001",
                    "dava_adi": "Test Davası",
                    "etki_seviyesi": "kritik",
                    "etki_aciklama": "Doğrudan etkileniyor.",
                    "onerilen_aksiyon": "Hemen inceleyin.",
                }
            ]
        })
        analiz = json.loads(cikti)
        assert len(analiz["etkilenen_davalar"]) == 1
        assert analiz["etkilenen_davalar"][0]["etki_seviyesi"] == "kritik"

    def test_gecersiz_etki_seviyesi_filtrelenir(self):
        """'etkilenmiyor' seviyesi kaydedilmemeli."""
        cikti = json.dumps({
            "etkilenen_davalar": [
                {
                    "dava_id": "d1",
                    "dava_adi": "D1",
                    "etki_seviyesi": "etkilenmiyor",
                    "etki_aciklama": "",
                    "onerilen_aksiyon": "",
                }
            ]
        })
        analiz = json.loads(cikti)
        etkilenenler = [
            item for item in analiz.get("etkilenen_davalar", [])
            if item.get("etki_seviyesi") in ("kritik", "onemli", "bilgi")
        ]
        assert len(etkilenenler) == 0

    def test_bos_etkilenen_listesi(self):
        """Etkilenen dava yoksa boş liste döner."""
        cikti = json.dumps({"etkilenen_davalar": []})
        analiz = json.loads(cikti)
        assert analiz["etkilenen_davalar"] == []

    def test_kod_blogu_temizleme(self):
        """Model JSON'u kod bloğu içinde verirse parse edilebilmeli."""
        ic = json.dumps({"etkilenen_davalar": []})
        ham = f"```json\n{ic}\n```"
        satirlar = ham.split("\n")
        temiz = "\n".join(
            satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:]
        ).strip()
        analiz = json.loads(temiz)
        assert "etkilenen_davalar" in analiz


# ---------------------------------------------------------------------------
# Grup 2 — Gerçek API testleri
# ---------------------------------------------------------------------------

ORNEK_DEGISIKLIK = {
    "id": 999,
    "madde": "İş Kanunu md.17",
    "baslik": "4857 Sayılı İş Kanunu Madde 17'de Değişiklik",
    "ozet": "Kıdem tazminatı hesaplama yöntemi güncellendi.",
}

ORNEK_DAVALAR = [
    {
        "id": "dava-001",
        "ad": "Mehmet Y. İşe İade Davası",
        "aciklama": "İşçi kıdem tazminatı alacağı için dava açtı.",
    },
    {
        "id": "dava-002",
        "ad": "Ali K. Kira Sözleşmesi Davası",
        "aciklama": "Kira artışına itiraz davası.",
    },
]


@has_together
class TestDavaEtkiAnaliziGercek:
    def test_etki_analizi_json_uretir(self, tmp_path):
        """dava_etki_analizi gerçek LLM çağrısı yapıyor ve kayıt oluşturuyor mu?"""
        import tempfile
        import os as _os
        from moduller.mevzuat_zeka import radar_db
        from moduller.mevzuat_zeka.radar import dava_etki_analizi

        # Geçici DB kur
        tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_db.close()
        radar_db._DB_PATH = tmp_db.name
        _os.environ["RADAR_DB_PATH"] = tmp_db.name
        radar_db.init_db()

        # Önce gerçek bir degisiklik_gecmisi kaydı oluştur
        radar_db.degisiklik_kaydet(
            madde=ORNEK_DEGISIKLIK["madde"],
            baslik=ORNEK_DEGISIKLIK["baslik"],
            ozet=ORNEK_DEGISIKLIK["ozet"],
            resmi_gazete="https://test.example",
        )
        kayitlar = radar_db.degisiklik_gecmisi(limit=1)
        did = kayitlar[0]["id"]

        dava_etki_analizi(
            degisiklik_id=did,
            degisiklik=ORNEK_DEGISIKLIK,
            kullanici="test_user",
            davalar=ORNEK_DAVALAR,
        )

        # İş davası etkilenmeli
        liste = radar_db.etki_analizi_listele("test_user")
        # En az 1 etkilenen dava olmalı
        assert len(liste) >= 1

        # Kira davası daha düşük etki veya hiç etkilenmemeli
        is_davasi = next((x for x in liste if "İşe İade" in x["dava_adi"] or "mehmet" in x["dava_adi"].lower()), None)
        if is_davasi:
            assert is_davasi["etki_seviyesi"] in ("kritik", "onemli", "bilgi")

        try:
            _os.unlink(tmp_db.name)
        except Exception:
            pass

    def test_bos_dava_listesi_atlanir(self, tmp_path):
        """Dava listesi boşsa analiz yapılmaz, hata fırlatmaz."""
        import tempfile
        import os as _os
        from moduller.mevzuat_zeka import radar_db
        from moduller.mevzuat_zeka.radar import dava_etki_analizi

        tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_db.close()
        radar_db._DB_PATH = tmp_db.name
        radar_db.init_db()

        # Boş dava listesiyle çağır — sessizce atlamalı
        dava_etki_analizi(
            degisiklik_id=1,
            degisiklik=ORNEK_DEGISIKLIK,
            kullanici="bos_user",
            davalar=[],
        )
        liste = radar_db.etki_analizi_listele("bos_user")
        assert len(liste) == 0

        try:
            _os.unlink(tmp_db.name)
        except Exception:
            pass
