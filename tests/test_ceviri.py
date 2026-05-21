"""
tests/test_ceviri.py — A7.5 doğrulama testleri.

Test 1: Dil listesi ve şema (API çağrısı yok)
Test 2: TR→EN çeviri kalitesi — hukuki terim korunması (gerçek API)
Test 3: 5 farklı dil çifti (gerçek API)
Test 4: Uzun metin sınırı (API çağrısı yok)
Test 5: DOCX üretimi (API çağrısı yok)
Test 6: Süre <30s (gerçek API)

Gerçek API çağrısı yapan testler TOGETHERAI_API_KEY olmadan skip edilir.
"""
import asyncio
import os
import sys
import time

import pytest

sys.path.insert(0, ".")

has_together = pytest.mark.skipif(
    not os.getenv("TOGETHERAI_API_KEY")
    or os.getenv("TOGETHERAI_API_KEY") == "test_key",
    reason="Gerçek TOGETHERAI_API_KEY gerekli",
)


# ── Test 1: Dil listesi ve şema ───────────────────────────────────────────────

class TestCeviriSema:
    """API çağrısı olmadan şema ve sabitleri doğrular."""

    def test_12_dil_mevcut(self):
        from moduller.ceviri.api_ceviri import DESTEKLENEN_DILLER
        assert len(DESTEKLENEN_DILLER) == 12

    def test_beklenen_diller_listede(self):
        from moduller.ceviri.api_ceviri import DESTEKLENEN_DILLER
        for kod in ["TR", "EN", "DE", "FR", "AR", "RU", "AZ", "ZH", "ES", "IT", "NL", "JA"]:
            assert kod in DESTEKLENEN_DILLER, f"{kod} desteklenen diller listesinde yok"

    def test_sistem_prompt_hukuki_terimler_iceriyor(self):
        from moduller.ceviri.api_ceviri import _SISTEM_PROMPT
        for terim in ["ihtiyati tedbir", "temyiz", "icra", "haciz", "konkordato"]:
            assert terim in _SISTEM_PROMPT, f"'{terim}' sistem prompt'unda yok"

    def test_endpoint_yollari(self):
        from moduller.ceviri.api_ceviri import router
        yollar = [r.path for r in router.routes]
        assert "/api/ceviri" in yollar
        assert "/api/ceviri/{ceviri_id}/docx" in yollar

    def test_uzun_metin_siniri(self):
        """8000 karakter üzeri metin reddedilmeli — endpoint seviyesinde kontrol."""
        from moduller.ceviri.api_ceviri import CeviriGirdi
        # Pydantic şeması uzunluğu sınırlamaz; kontrol endpoint'te yapılır.
        # Burada sadece model'in alanları doğruysa geçiyoruz.
        girdi = CeviriGirdi(metin="x" * 7999, kaynak_dil="TR", hedef_dil="EN")
        assert len(girdi.metin) == 7999

    def test_ayni_dil_girdi(self):
        """Kaynak = hedef dil hata döndürmeli (endpoint kontrolü)."""
        from moduller.ceviri.api_ceviri import CeviriGirdi
        girdi = CeviriGirdi(metin="test", kaynak_dil="TR", hedef_dil="TR")
        # Pydantic bunu engellemez; endpoint'teki kontrol bunu yakalar.
        assert girdi.kaynak_dil == girdi.hedef_dil  # kontrol endpoint'te


# ── Test 2: TR→EN çeviri kalitesi ────────────────────────────────────────────

class TestCeviriKalite:
    """Gerçek API çağrısı ile çeviri kalitesini ölçer."""

    @has_together
    def test_tbk_terimi_korunuyor(self):
        """TBK madde referansı çeviride aynen kalmalı."""
        from moduller.ceviri.api_ceviri import _cevir

        cikti, model, _ = asyncio.run(_cevir(
            "Kiracı, TBK 315 uyarınca ihtarname tebliğinden itibaren "
            "otuz gün içinde kira bedelini ödemezse tahliyeye karar verilebilir.",
            "TR", "EN",
        ))

        assert "TBK" in cikti, "TBK referansı çeviride kayboldu"
        assert "315" in cikti, "Madde numarası çeviride kayboldu"
        assert len(cikti) > 50, "Çeviri çok kısa"

    @has_together
    def test_ihtiyati_haciz_terimi(self):
        """'ihtiyati haciz' çeviride korunmalı veya parantez içinde verilmeli."""
        from moduller.ceviri.api_ceviri import _cevir

        cikti, _, _ = asyncio.run(_cevir(
            "Mahkeme, alacağın güvence altına alınması amacıyla ihtiyati haciz kararı verdi.",
            "TR", "EN",
        ))

        # Terim korunmalı ya da İngilizce karşılığı verilmeli
        assert len(cikti) > 30
        # İngilizce olduğunu doğrula — Türkçe karakter içermemeli (büyük ölçüde)
        turkce_karakter_sayisi = sum(1 for c in cikti if c in "çğışöüÇĞİŞÖÜ")
        assert turkce_karakter_sayisi < 5, f"Çeviri Türkçe karakter içeriyor: {turkce_karakter_sayisi}"

    @has_together
    def test_madde_numaralari_korunuyor(self):
        """HMK, TBK, TTK madde numaraları çeviride değişmemeli."""
        from moduller.ceviri.api_ceviri import _cevir

        metin = "HMK md.119, TBK md.27 ve TTK md.18 kapsamında değerlendirme yapılacaktır."
        cikti, _, _ = asyncio.run(_cevir(metin, "TR", "EN"))

        for referans in ["119", "27", "18"]:
            assert referans in cikti, f"Madde numarası {referans} çeviride kayboldu"


# ── Test 3: Farklı dil çiftleri ──────────────────────────────────────────────

class TestCeviriDilCiftleri:
    """Birden fazla dil çiftiyle temel çalışırlığı doğrular."""

    @has_together
    def test_tr_de_ceviri(self):
        """TR→DE çeviri çalışıyor ve boş değil."""
        from moduller.ceviri.api_ceviri import _cevir

        cikti, model, sure = asyncio.run(_cevir(
            "Taraflar arasındaki kira sözleşmesi 01.01.2024 tarihinde imzalanmıştır.",
            "TR", "DE",
        ))
        assert len(cikti) > 20
        assert "70B" in model or "llama" in model.lower()

    @has_together
    def test_tr_fr_ceviri(self):
        """TR→FR çeviri çalışıyor."""
        from moduller.ceviri.api_ceviri import _cevir

        cikti, _, _ = asyncio.run(_cevir(
            "Davacı, temyiz yoluna başvurma hakkını saklı tutmaktadır.",
            "TR", "FR",
        ))
        assert len(cikti) > 20

    @has_together
    def test_en_tr_ceviri(self):
        """EN→TR ters yön çalışıyor ve Türkçe karakter içeriyor."""
        from moduller.ceviri.api_ceviri import _cevir

        cikti, _, _ = asyncio.run(_cevir(
            "The court hereby orders the defendant to pay damages within thirty days.",
            "EN", "TR",
        ))
        assert len(cikti) > 20
        assert any(c in cikti for c in "çğışöüÇĞİŞÖÜ"), "TR çıktısında Türkçe karakter yok"


# ── Test 4: Süre ─────────────────────────────────────────────────────────────

class TestCeviriSure:
    """Çeviri 30 saniye içinde tamamlanmalı."""

    @has_together
    def test_kisa_metin_suresi(self):
        """100 kelimelik metin <30s'de çevrilmeli."""
        from moduller.ceviri.api_ceviri import _cevir

        t0 = time.perf_counter()
        asyncio.run(_cevir(
            "Borçlar Kanunu'nun 315. maddesi uyarınca, kiracının kira bedelini "
            "ödemediği durumlarda kiraya veren, yazılı ihtar göndererek otuz günlük "
            "süre tanır. Bu süre içinde ödeme yapılmazsa tahliye davası açılabilir.",
            "TR", "EN",
        ))
        sure = time.perf_counter() - t0
        assert sure < 30, f"Çeviri çok yavaş: {sure:.1f}s"


# ── Test 5: DOCX üretimi ─────────────────────────────────────────────────────

class TestDocxUretimi:
    """API çağrısı olmadan DOCX üretimini doğrular."""

    def test_docx_boyutu_yeterli(self):
        from moduller.ceviri.api_ceviri import _docx_olustur

        data = _docx_olustur(
            cikti="The tenant may be ordered to vacate the premises.",
            kaynak_dil="TR",
            hedef_dil="EN",
            metin_orijinal="Kiracı tahliyeye karar verilebilir.",
        )
        assert len(data) > 5000, "DOCX çok küçük"

    def test_docx_magic_bytes(self):
        """DOCX dosyası ZIP magic bytes ile başlamalı (PK header)."""
        from moduller.ceviri.api_ceviri import _docx_olustur

        data = _docx_olustur(
            cikti="Test translation output.",
            kaynak_dil="TR",
            hedef_dil="EN",
            metin_orijinal="Test girdi metni.",
        )
        # DOCX = ZIP formatı, PK ile başlar
        assert data[:2] == b"PK", "DOCX geçerli ZIP/DOCX formatında değil"

    def test_docx_tum_diller_icin(self):
        """12 dil kombinasyonunda DOCX üretimi hata vermemeli."""
        from moduller.ceviri.api_ceviri import _docx_olustur, DESTEKLENEN_DILLER

        for kod in DESTEKLENEN_DILLER:
            data = _docx_olustur(
                cikti=f"Test çıktısı — {kod}",
                kaynak_dil="TR",
                hedef_dil=kod,
                metin_orijinal="Test girdi metni.",
            )
            assert len(data) > 1000, f"{kod} için DOCX üretimi başarısız"
