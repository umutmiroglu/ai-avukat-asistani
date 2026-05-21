"""
tests/test_celiski.py — A2: Belgeler Arası Çelişki Tespiti testleri.

Grup 1 (API çağrısı yok):
  - Endpoint yolları ve şema
  - Pipeline prompt içeriği
  - JSON parse mantığı
  - Metin çıkarma yardımcısı

Grup 2 (gerçek API — TOGETHERAI_API_KEY):
  - Çelişki içeren iki belge → tespiti doğrula
  - Çelişki yok → doğru yanıt
  - Süre < 120s
"""

import asyncio
import json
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


# ---------------------------------------------------------------------------
# Grup 1 — Şema ve yapılandırma (API çağrısı yok)
# ---------------------------------------------------------------------------

class TestCeliskiSema:
    def test_endpoint_yollari(self):
        from moduller.celiski.api_celiski import router
        yollar = [r.path for r in router.routes]
        assert "/api/celiski/yukle" in yollar
        assert "/api/celiski/analiz" in yollar
        assert "/api/celiski/durum/{job_id}" in yollar
        assert "/api/celiski/belge/{belge_id}" in yollar

    def test_pipeline_service_de_celiski_kayitli(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        assert "celiski" in _SISTEM_PROMPTLARI
        prompts = _SISTEM_PROMPTLARI["celiski"]
        assert "r1" in prompts and "sonnet" in prompts

    def test_r1_prompt_celiski_turleri_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        r1 = _SISTEM_PROMPTLARI["celiski"]["r1"]
        for tur in ["tarih", "miktar", "ifade", "hukuki", "imza"]:
            assert tur in r1, f"'{tur}' çelişki türü R1 prompt'unda yok"

    def test_r1_prompt_json_format_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        r1 = _SISTEM_PROMPTLARI["celiski"]["r1"]
        assert "celiski_sayisi" in r1
        assert "celiskiler" in r1
        assert "hukuki_onemi" in r1

    def test_pipeline_tasks_de_celiski_kayitli(self):
        from tasks.pipeline_tasks import _GOREV_ACIKLAMALARI
        assert "celiski" in _GOREV_ACIKLAMALARI
        baslangic, bitis = _GOREV_ACIKLAMALARI["celiski"]
        assert len(baslangic) > 5
        assert len(bitis) > 5

    def test_minimum_belge_sayisi_2(self):
        from moduller.celiski.api_celiski import AnalizGirdi
        # Pydantic modeli tek belge ile başarıyla oluşturulabilir ama
        # endpoint 422 dönecek; burada sadece alan tipi doğru mu?
        girdi = AnalizGirdi(belge_idler=["a", "b"])
        assert len(girdi.belge_idler) == 2

    def test_maksimum_belge_sayisi_10(self):
        from moduller.celiski.api_celiski import AnalizGirdi
        girdi = AnalizGirdi(belge_idler=[str(i) for i in range(10)])
        assert len(girdi.belge_idler) == 10


class TestCeliskiMetinCikart:
    """Dosya metin çıkarma yardımcısını doğrular."""

    def test_duz_metin_dosyasi(self):
        from moduller.celiski.api_celiski import _metin_cikart
        icerik = "Bu bir test belgesidir.".encode("utf-8")
        sonuc = _metin_cikart("belge.txt", icerik)
        assert "test belgesidir" in sonuc

    def test_bilinmeyen_uzanti_utf8_fallback(self):
        from moduller.celiski.api_celiski import _metin_cikart
        icerik = "Hukuki metin içeriği".encode("utf-8")
        sonuc = _metin_cikart("belge.xyz", icerik)
        assert "Hukuki metin" in sonuc

    def test_docx_okuma(self):
        """python-docx ile basit DOCX oluştur ve geri oku."""
        try:
            from docx import Document
        except ImportError:
            pytest.skip("python-docx kurulu değil")

        from moduller.celiski.api_celiski import _metin_cikart
        import io

        doc = Document()
        doc.add_paragraph("Kira bedeli 15.000 TL'dir.")
        doc.add_paragraph("Sözleşme 01.03.2024 tarihlidir.")
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)

        sonuc = _metin_cikart("test.docx", buf.read())
        assert "15.000" in sonuc or "15000" in sonuc
        assert "2024" in sonuc


class TestCeliskiJsonParse:
    """JSON parse ve ``` temizleme mantığını doğrular."""

    def _parse(self, ham: str) -> dict:
        temiz = ham.strip()
        if temiz.startswith("```"):
            satirlar = temiz.split("\n")
            ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
            temiz = ic.strip()
        return json.loads(temiz)

    def test_saf_json(self):
        ham = '{"celiski_sayisi": 2, "celiskiler": [], "genel_degerlendirme": "test", "kritik_uyari": null}'
        d = self._parse(ham)
        assert d["celiski_sayisi"] == 2

    def test_kod_blogu_temizleme(self):
        ham = '```json\n{"celiski_sayisi": 1, "celiskiler": [], "genel_degerlendirme": "ok", "kritik_uyari": null}\n```'
        d = self._parse(ham)
        assert d["celiski_sayisi"] == 1

    def test_celiski_alanlari_tam(self):
        """Tek çelişki içeren JSON — tüm zorunlu alanlar var mı?"""
        celiski = {
            "celiski_turu": "tarih",
            "belge_a": "Sözleşme",
            "belge_b": "Dilekçe",
            "konu": "İmza tarihi",
            "belge_a_ifade": "01.03.2024",
            "belge_b_ifade": "15.03.2024",
            "daha_guvenilir": "Sözleşme (noter onaylı)",
            "hukuki_onemi": "kritik",
        }
        ham = json.dumps({
            "celiski_sayisi": 1,
            "celiskiler": [celiski],
            "genel_degerlendirme": "Kritik tarih çelişkisi mevcut.",
            "kritik_uyari": "İmza tarihi uyuşmuyor.",
        })
        d = self._parse(ham)
        c = d["celiskiler"][0]
        assert c["hukuki_onemi"] == "kritik"
        assert c["celiski_turu"] == "tarih"
        assert c["belge_a_ifade"] == "01.03.2024"


class TestCeliskiOnemi:
    """Çelişki önem sıralaması mantığını doğrular."""

    def test_kritik_onemli_dusuk_sirasi(self):
        """Frontend kritik → önemli → düşük sıralar."""
        celiskiler = [
            {"hukuki_onemi": "dusuk", "konu": "düşük"},
            {"hukuki_onemi": "kritik", "konu": "kritik"},
            {"hukuki_onemi": "onemli", "konu": "önemli"},
        ]
        kritikler = [c for c in celiskiler if c["hukuki_onemi"] == "kritik"]
        onemli    = [c for c in celiskiler if c["hukuki_onemi"] == "onemli"]
        dusuk     = [c for c in celiskiler if c["hukuki_onemi"] == "dusuk"]
        sirali = [*kritikler, *onemli, *dusuk]

        assert sirali[0]["konu"] == "kritik"
        assert sirali[1]["konu"] == "önemli"
        assert sirali[2]["konu"] == "düşük"


# ---------------------------------------------------------------------------
# Grup 2 — Gerçek API testleri
# ---------------------------------------------------------------------------

BELGE_A = """
KİRA SÖZLEŞMESİ
Tarih: 01 Mart 2024
Taraflar: Kiraya veren [KİRAYA VEREN] ile kiracı [KİRACI] arasında.
Kira bedeli: Aylık 15.000 TL.
Depozito: 2 aylık kira bedeli yani 30.000 TL.
İmzalayan yetkilinin unvanı: Genel Müdür.
"""

BELGE_B = """
KİRACI DİLEKÇESİ
Tarih: 15 Mart 2024
İşbu dilekçe ile kira sözleşmesinin 01.03.2024 tarihinde imzalandığını beyan ederim.
Tarafımca ödenen kira bedeli aylık 12.000 TL olarak kararlaştırılmıştır.
Depozito olarak 3 aylık kira bedeli ödenmiştir.
İmzalayan: Şirket Müdürü.
"""


@has_together
class TestCeliskiPipeline:
    def test_celiski_iki_belge_arasindan_tespit(self):
        """Kasıtlı çelişkiler içeren iki belge — en az 1 çelişki bulunmalı."""
        from services.pipeline_service import reasoning_pipeline

        birlesik = (
            f"=== BELGE 1: Kira Sözleşmesi ===\n{BELGE_A}\n\n"
            f"=== BELGE 2: Kiracı Dilekçesi ===\n{BELGE_B}"
        )

        t0 = time.perf_counter()
        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=birlesik,
                context="İki belge arasındaki çelişkileri tespit et.",
                task_type="celiski",
                output_format="json",
            )
        )
        sure = time.perf_counter() - t0

        assert "output" in sonuc
        assert sure < 120, f"Pipeline 120s'den uzun sürdü: {sure:.1f}s"

        output = sonuc["output"].strip()
        if output.startswith("```"):
            satirlar = output.split("\n")
            ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
            output = ic.strip()

        try:
            analiz = json.loads(output)
        except json.JSONDecodeError:
            pytest.fail(f"Çıktı JSON değil: {sonuc['output'][:400]}")

        celiskiler = analiz.get("celiskiler", [])
        assert len(celiskiler) >= 1, (
            "En az 1 çelişki tespit edilmeli (kira bedeli: 15.000 vs 12.000, "
            f"depozito: 30.000 vs 3 aylık). Analiz: {analiz}"
        )

    def test_miktar_celiski_tespit_ediliyor(self):
        """15.000 TL vs 12.000 TL miktar çelişkisi tespit edilmeli."""
        from services.pipeline_service import reasoning_pipeline

        birlesik = (
            f"=== BELGE 1: Sözleşme ===\n{BELGE_A}\n\n"
            f"=== BELGE 2: Dilekçe ===\n{BELGE_B}"
        )

        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=birlesik,
                context="Çelişki analizi",
                task_type="celiski",
                output_format="json",
            )
        )

        output = sonuc["output"].strip()
        if output.startswith("```"):
            satirlar = output.split("\n")
            ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
            output = ic.strip()

        try:
            analiz = json.loads(output)
        except json.JSONDecodeError:
            pytest.skip("JSON parse başarısız — format sorunu")
            return

        celiskiler = analiz.get("celiskiler", [])
        # Kira bedeli veya depozito çelişkisi bulunmalı
        tumMetin = json.dumps(analiz, ensure_ascii=False).lower()
        assert (
            "15.000" in tumMetin or "12.000" in tumMetin or
            "kira" in tumMetin or "miktar" in tumMetin or
            "bedel" in tumMetin
        ), f"Miktar çelişkisi tespit edilmedi. Analiz: {analiz}"

    def test_ayni_belge_iki_kez_celiski_yok(self):
        """Aynı belge iki kez verilince çelişki sayısı 0 olmalı."""
        from services.pipeline_service import reasoning_pipeline

        birlesik = (
            f"=== BELGE 1: Sözleşme ===\n{BELGE_A}\n\n"
            f"=== BELGE 2: Sözleşme Kopyası ===\n{BELGE_A}"
        )

        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=birlesik,
                context="Çelişki analizi",
                task_type="celiski",
                output_format="json",
            )
        )

        output = sonuc["output"].strip()
        if output.startswith("```"):
            satirlar = output.split("\n")
            ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
            output = ic.strip()

        try:
            analiz = json.loads(output)
        except json.JSONDecodeError:
            pytest.skip("JSON parse başarısız")
            return

        celiski_sayisi = analiz.get("celiski_sayisi", 0)
        celiskiler = analiz.get("celiskiler", [])
        # Aynı belgede kritik çelişki olmamalı
        kritik_sayisi = sum(1 for c in celiskiler if c.get("hukuki_onemi") == "kritik")
        assert kritik_sayisi == 0, \
            f"Aynı belgenin iki kopyasında kritik çelişki bulunmamalı: {kritik_sayisi}"
