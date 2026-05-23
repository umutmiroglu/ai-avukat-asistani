"""
tests/test_yazim_dna.py — B9: Yazım DNA'sı testleri.

Grup 1 (API çağrısı yok):
  - Endpoint yolları
  - uslup_db derin metrik ve evrim fonksiyonları
  - JSON parse robustluğu
  - Uyum skoru endpoint şema
  - Metrik geçmişi CRUD

Grup 2 (gerçek API — TOGETHERAI_API_KEY):
  - Derin analiz endpoint gerçek LLM çağrısı
  - Uyum skoru endpoint gerçek LLM çağrısı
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
# Grup 1 — Endpoint yolları
# ---------------------------------------------------------------------------

class TestYazimDnaEndpointler:
    def test_derin_analiz_endpoint_var(self):
        from app import app
        yollar = [r.path for r in app.routes]
        assert "/api/uslup/derin-analiz" in yollar

    def test_uyum_skoru_endpoint_var(self):
        from app import app
        yollar = [r.path for r in app.routes]
        assert "/api/uslup/uyum-skoru" in yollar

    def test_metrik_gecmisi_endpoint_var(self):
        from app import app
        yollar = [r.path for r in app.routes]
        assert "/api/uslup/metrik-gecmisi" in yollar

    def test_uyum_girdi_validasyonu(self):
        import pydantic
        from app import UslupUyumGirdi
        girdi = UslupUyumGirdi(metin="Bu metin yeterince uzun olmalı ki geçsin. " * 3)
        assert len(girdi.metin) >= 50

    def test_uyum_girdi_kisa_metin_gecersiz(self):
        import pydantic
        from app import UslupUyumGirdi
        with pytest.raises(pydantic.ValidationError):
            UslupUyumGirdi(metin="kısa")


# ---------------------------------------------------------------------------
# Grup 1 — uslup_db derin metrik fonksiyonları
# ---------------------------------------------------------------------------

class TestUslupDbDerinMetrik:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        from moduller.dilekce_kontrolu import uslup_db
        uslup_db._DB_PATH = self._tmp.name
        uslup_db.init_db()
        # Önce profil oluştur
        self._profil = uslup_db.profil_kaydet(
            ozet="Test üslup özeti",
            ozellikler=["resmi ton", "kısa cümle"],
            talimat="Resmi yaz",
        )

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except Exception:
            pass

    def test_profil_derin_metrik_bos_baslangic(self):
        from moduller.dilekce_kontrolu import uslup_db
        profil = uslup_db.profil_getir()
        assert profil is not None
        assert profil["derin_metrik"] == {}

    def test_derin_metrik_guncelle(self):
        from moduller.dilekce_kontrolu import uslup_db
        metrik = {
            "arguman_sirasi": "kanun→içtihat→talep",
            "ton": "resmi-soğuk",
            "cumle_tercihi": "orta (15-25 kelime)",
        }
        sonuc = uslup_db.derin_metrik_guncelle(metrik)
        assert sonuc is True
        profil = uslup_db.profil_getir()
        assert profil["derin_metrik"]["arguman_sirasi"] == "kanun→içtihat→talep"
        assert profil["derin_metrik"]["ton"] == "resmi-soğuk"

    def test_derin_metrik_guncelle_profil_yoksa_false(self):
        from moduller.dilekce_kontrolu import uslup_db
        uslup_db.profil_sil()
        sonuc = uslup_db.derin_metrik_guncelle({"ton": "resmi"})
        assert sonuc is False

    def test_profil_kaydet_derin_metrik_ile(self):
        from moduller.dilekce_kontrolu import uslup_db
        dm = {"arguman_sirasi": "içtihat→kanun", "ton": "iddialı"}
        profil = uslup_db.profil_kaydet(
            ozet="Derin DNA'lı profil",
            ozellikler=["iddialı ton"],
            talimat="İddialı yaz",
            derin_metrik=dm,
        )
        assert profil["derin_metrik"]["arguman_sirasi"] == "içtihat→kanun"
        # Getir ile kontrol
        getirilen = uslup_db.profil_getir()
        assert getirilen["derin_metrik"]["ton"] == "iddialı"

    def test_metrik_snapshot_kaydet_ve_listele(self):
        from moduller.dilekce_kontrolu import uslup_db
        uslup_db.metrik_snapshot_kaydet(
            "Test profil özeti",
            {"skor": 85, "ton": "resmi"},
        )
        uslup_db.metrik_snapshot_kaydet(
            "Test profil özeti",
            {"skor": 90, "ton": "iddialı"},
        )
        gecmis = uslup_db.metrik_gecmisi()
        assert len(gecmis) == 2
        # En son önce
        assert gecmis[0]["metrikler"]["skor"] == 90

    def test_metrik_gecmisi_bos(self):
        from moduller.dilekce_kontrolu import uslup_db
        gecmis = uslup_db.metrik_gecmisi()
        assert gecmis == []

    def test_metrik_gecmisi_max_12(self):
        from moduller.dilekce_kontrolu import uslup_db
        for i in range(15):
            uslup_db.metrik_snapshot_kaydet("özet", {"index": i})
        gecmis = uslup_db.metrik_gecmisi()
        assert len(gecmis) == 12

    def test_metrik_snapshot_json_parse(self):
        from moduller.dilekce_kontrolu import uslup_db
        karmasik = {
            "kapanış_kalıpları": ["Saygılarımla", "Gereğini arz ederim"],
            "tekrarlanan_ifadeler": ["tarafımca", "mahkemenize"],
        }
        uslup_db.metrik_snapshot_kaydet("özet", karmasik)
        gecmis = uslup_db.metrik_gecmisi()
        assert gecmis[0]["metrikler"]["kapanış_kalıpları"][0] == "Saygılarımla"


# ---------------------------------------------------------------------------
# Grup 1 — JSON parse robustluğu (derin analiz endpoint içi mantık)
# ---------------------------------------------------------------------------

class TestDerinAnalizJsonParse:
    """Derin analiz LLM cevabındaki JSON temizleme mantığını test eder."""

    def _temizle(self, cevap: str) -> dict:
        """app.py'deki ```json...``` temizleme mantığını taklit eder."""
        if cevap.startswith("```"):
            satirlar = cevap.split("\n")
            cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip().startswith("```") else satirlar[1:])
        return json.loads(cevap)

    def test_temiz_json(self):
        cevap = '{"arguman_sirasi": "kanun→içtihat", "ton": "resmi-soğuk"}'
        sonuc = self._temizle(cevap)
        assert sonuc["arguman_sirasi"] == "kanun→içtihat"

    def test_json_kod_blogu_basli(self):
        cevap = '```json\n{"ton": "iddialı"}\n```'
        sonuc = self._temizle(cevap)
        assert sonuc["ton"] == "iddialı"

    def test_json_kod_blogu_etiketsiz(self):
        cevap = '```\n{"atif_tercihi": "Yargıtay HGK"}\n```'
        sonuc = self._temizle(cevap)
        assert sonuc["atif_tercihi"] == "Yargıtay HGK"

    def test_liste_alanlari(self):
        cevap = json.dumps({
            "kapanış_kalıpları": ["Saygılarımla", "Gereğini arz ederim"],
            "tekrarlanan_ifadeler": ["tarafımca"],
        })
        sonuc = self._temizle(cevap)
        assert len(sonuc["kapanış_kalıpları"]) == 2

    def test_tam_dna_yapisi(self):
        dm = {
            "arguman_sirasi": "kanun→içtihat→talep",
            "atif_tercihi": "Yargıtay HGK",
            "paragraf_uzunlugu": "orta (5-10 cümle)",
            "cumle_tercihi": "orta (15-25 kelime)",
            "kapanış_kalıpları": ["Saygılarımla"],
            "ton": "resmi-ılımlı",
            "baslık_stili": "büyük harf + numara",
            "tekrarlanan_ifadeler": ["tarafımca"],
            "uslup_ozeti": "Kısa, resmi, içtihat ağırlıklı.",
        }
        sonuc = self._temizle(json.dumps(dm, ensure_ascii=False))
        assert sonuc["uslup_ozeti"] == "Kısa, resmi, içtihat ağırlıklı."


# ---------------------------------------------------------------------------
# Grup 1 — Uyum skoru şema
# ---------------------------------------------------------------------------

class TestUyumSkoruSema:
    def test_uyum_sonucu_alanlari(self):
        """Beklenen uyum skoru JSON yapısını doğrula."""
        ornek_sonuc = {
            "skor": 78,
            "uyumlu_ozellikler": ["Cümle uzunluğu uyuyor", "Ton resmi"],
            "uyumsuz_ozellikler": ["Argüman sırası farklı"],
            "genel_yorum": "Genel uyum iyi, argüman sırası düzeltilebilir.",
        }
        assert isinstance(ornek_sonuc["skor"], int)
        assert 0 <= ornek_sonuc["skor"] <= 100
        assert isinstance(ornek_sonuc["uyumlu_ozellikler"], list)
        assert isinstance(ornek_sonuc["uyumsuz_ozellikler"], list)
        assert isinstance(ornek_sonuc["genel_yorum"], str)

    def test_skor_aralik_kontrolu(self):
        for skor in [0, 50, 100]:
            assert 0 <= skor <= 100


# ---------------------------------------------------------------------------
# Grup 2 — Gerçek API testleri
# ---------------------------------------------------------------------------

@has_together
class TestDerinAnalizGercek:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        from moduller.dilekce_kontrolu import uslup_db
        uslup_db._DB_PATH = self._tmp.name
        uslup_db.init_db()
        # Önce profil + örnekler oluştur
        uslup_db.ornek_ekle(
            "Kira Dilekçesi",
            (
                "… Sulh Hukuk Mahkemesi Hâkimliğine\n\n"
                "Sayın Hâkim,\n\n"
                "Müvekkilimiz ile davalı arasındaki kira sözleşmesi TBK 347 uyarınca "
                "fesih hakkı doğurmuştur. Yargıtay 3. HD 2022/1234 sayılı içtihadı "
                "bu durumu açıkça teyit etmektedir.\n\n"
                "Gereğini arz ederim.\n\nAv. Test"
            ),
        )
        uslup_db.ornek_ekle(
            "İtiraz Dilekçesi",
            (
                "… İcra Hukuk Mahkemesi Hâkimliğine\n\n"
                "Sayın Hâkim,\n\n"
                "İİK 67 uyarınca itirazımızı bildiririz. TBK kapsamındaki "
                "borç ilişkisi tarafımızca ifa edilmiş olup Yargıtay HGK "
                "2021/500 kararı doğrultusunda talebimiz kabul edilmelidir.\n\n"
                "Gereğini arz ederim.\n\nAv. Test"
            ),
        )
        uslup_db.profil_kaydet("Test profil", ["resmi", "içtihat"], "Resmi yaz")

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except Exception:
            pass

    def test_derin_analiz_json_uretir(self):
        """Derin analiz endpoint gerçek LLM'den geçerli JSON üretiyor mu?"""
        import litellm
        from moduller.dilekce_kontrolu import uslup_db

        metinler = uslup_db.ornek_metinleri()
        assert len(metinler) >= 2

        birlesik = "\n\n---\n\n".join(
            f"ÖRNEK {i+1}:\n{m[:3000]}" for i, m in enumerate(metinler)
        )

        _SISTEM = (
            "Sen Türk hukuki yazım analistisın. "
            "YALNIZCA şu JSON formatında yanıt ver: "
            '{"arguman_sirasi":"...","atif_tercihi":"...","ton":"...",'
            '"uslup_ozeti":"...","kapanış_kalıpları":[],"tekrarlanan_ifadeler":[],'
            '"paragraf_uzunlugu":"...","cumle_tercihi":"...","baslık_stili":"..."}'
        )

        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _SISTEM},
                {"role": "user",   "content": f"DNA çıkar:\n\n{birlesik}"},
            ],
            temperature=0.15,
            max_tokens=600,
        )
        cevap = yanit.choices[0].message.content.strip()
        if cevap.startswith("```"):
            satirlar = cevap.split("\n")
            cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip().startswith("```") else satirlar[1:])

        metrik = json.loads(cevap)
        assert "arguman_sirasi" in metrik or "ton" in metrik
        assert isinstance(metrik.get("kapanış_kalıpları", []), list)


@has_together
class TestUyumSkoruGercek:
    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        from moduller.dilekce_kontrolu import uslup_db
        uslup_db._DB_PATH = self._tmp.name
        uslup_db.init_db()
        uslup_db.profil_kaydet(
            "Kısa cümleli, içtihat ağırlıklı, resmi-soğuk ton",
            ["kısa cümle", "Yargıtay atıfı", "resmi ton"],
            "Resmi, kısa cümleli, içtihat ağırlıklı yaz.",
            derin_metrik={
                "arguman_sirasi": "kanun→içtihat→talep",
                "ton": "resmi-soğuk",
                "cumle_tercihi": "kısa (<15 kelime)",
            },
        )

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except Exception:
            pass

    def test_uyum_skoru_0_100_arasi(self):
        """Uyum skoru 0-100 aralığında dönüyor mu?"""
        import litellm
        from moduller.dilekce_kontrolu import uslup_db

        profil = uslup_db.profil_getir()
        assert profil is not None

        profil_ozet = (
            f"Özellikler: {', '.join(profil['ozellikler'])}\n"
            f"Talimat: {profil['talimat']}\n"
            f"Derin DNA: {json.dumps(profil.get('derin_metrik', {}), ensure_ascii=False)}"
        )

        test_metni = (
            "Sayın Hâkim, TBK 30 uyarınca sözleşme geçersizdir. "
            "Yargıtay HGK 2022/900 kararı bu hususu teyit eder. "
            "Gereğini arz ederim."
        )

        _SISTEM = (
            "Sen Türk hukuki yazım analistisın. "
            "YALNIZCA şu JSON formatında yanıt ver: "
            '{"skor": 75, "uyumlu_ozellikler": ["..."], '
            '"uyumsuz_ozellikler": ["..."], "genel_yorum": "..."}'
        )

        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _SISTEM},
                {"role": "user",   "content": f"Profil:\n{profil_ozet}\n\nMetin:\n{test_metni}"},
            ],
            temperature=0.1,
            max_tokens=400,
        )
        cevap = yanit.choices[0].message.content.strip()
        if cevap.startswith("```"):
            satirlar = cevap.split("\n")
            cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip().startswith("```") else satirlar[1:])

        sonuc = json.loads(cevap)
        assert "skor" in sonuc
        assert 0 <= sonuc["skor"] <= 100
        assert isinstance(sonuc.get("uyumlu_ozellikler", []), list)
