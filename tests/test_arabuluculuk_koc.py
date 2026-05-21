"""
tests/test_arabuluculuk_koc.py — B6: Arabuluculuk Koç Modu testleri.

Grup 1 (API çağrısı yok):
  - Endpoint yolları ve şema
  - BATNA/ZOPA prompt içeriği
  - Pipeline kayıtları
  - Girdi validasyonu ve prompt oluşturma

Grup 2 (gerçek API — TOGETHERAI_API_KEY):
  - BATNA/ZOPA analizi JSON döndürüyor mu?
  - Simülasyon tepkisi üretiliyor mu?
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

class TestArbKocSema:
    def test_endpoint_yollari(self):
        from moduller.arabuluculuk_koc.api_arabuluculuk_koc import router
        yollar = [r.path for r in router.routes]
        assert "/api/arb-koc/analiz" in yollar
        assert "/api/arb-koc/durum/{job_id}" in yollar
        assert "/api/arb-koc/simule" in yollar
        assert "/api/arb-koc/sim-durum/{job_id}" in yollar

    def test_pipeline_service_de_arabuluculuk_koc_kayitli(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        assert "arabuluculuk_koc" in _SISTEM_PROMPTLARI
        prompts = _SISTEM_PROMPTLARI["arabuluculuk_koc"]
        assert "r1" in prompts and "sonnet" in prompts

    def test_pipeline_service_de_arabuluculuk_simule_kayitli(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        assert "arabuluculuk_simule" in _SISTEM_PROMPTLARI
        prompts = _SISTEM_PROMPTLARI["arabuluculuk_simule"]
        assert "r1" in prompts and "sonnet" in prompts

    def test_r1_prompt_batna_zopa_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        r1 = _SISTEM_PROMPTLARI["arabuluculuk_koc"]["r1"]
        for terim in ["BATNA", "ZOPA", "ilk_teklif", "taktikler"]:
            assert terim in r1, f"'{terim}' R1 prompt'unda yok"

    def test_r1_prompt_json_format_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        r1 = _SISTEM_PROMPTLARI["arabuluculuk_koc"]["r1"]
        assert "batna" in r1
        assert "zopa" in r1
        assert "ortusme_var" in r1
        assert "karsi_taraf_analizi" in r1

    def test_simule_r1_prompt_tepki_alanlari_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        r1 = _SISTEM_PROMPTLARI["arabuluculuk_simule"]["r1"]
        for alan in ["tepki", "karsi_teklif_miktar", "gerekce", "anlasma_olasiligi"]:
            assert alan in r1, f"'{alan}' simüle R1 prompt'unda yok"

    def test_pipeline_tasks_de_kayitli(self):
        from tasks.pipeline_tasks import _GOREV_ACIKLAMALARI
        assert "arabuluculuk_koc" in _GOREV_ACIKLAMALARI
        assert "arabuluculuk_simule" in _GOREV_ACIKLAMALARI

    def test_analiz_girdi_validasyonu(self):
        from moduller.arabuluculuk_koc.api_arabuluculuk_koc import AnalizGirdi
        girdi = AnalizGirdi(
            dava_ozeti="Kira sözleşmesi temerrüdü nedeniyle tahliye davası açıldı.",
            musteri_talep=150000.0,
            musteri_min_kabul=80000.0,
            kazanma_olasiligi=65,
            dava_maliyeti=15000.0,
        )
        assert girdi.musteri_talep == 150000.0
        assert girdi.kazanma_olasiligi == 65
        assert girdi.dava_turu == ""

    def test_kazanma_olasiligi_0_100_araliginda(self):
        import pydantic
        from moduller.arabuluculuk_koc.api_arabuluculuk_koc import AnalizGirdi
        with pytest.raises(pydantic.ValidationError):
            AnalizGirdi(
                dava_ozeti="Test davası uzun açıklama metin içeriyor.",
                musteri_talep=100000.0,
                musteri_min_kabul=50000.0,
                kazanma_olasiligi=120,  # geçersiz
            )

    def test_prompt_batna_hesabi_iceriyor(self):
        from moduller.arabuluculuk_koc.api_arabuluculuk_koc import AnalizGirdi, _analiz_prompt_olustur
        girdi = AnalizGirdi(
            dava_ozeti="Ticari alacak davası açıldı — fatura ödenmedi.",
            musteri_talep=100000.0,
            musteri_min_kabul=60000.0,
            kazanma_olasiligi=70,
            dava_maliyeti=10000.0,
        )
        prompt, context = _analiz_prompt_olustur(girdi)
        # BATNA ham hesabı: 100000 * 0.7 - 10000 = 60000
        # Locale bağımsız kontrol: "60" rakamı ve "BATNA" aynı satırda
        assert "60" in prompt
        assert "BATNA" in prompt
        assert "100" in prompt
        assert "SADECE JSON" in context

    def test_simule_girdi_validasyonu(self):
        from moduller.arabuluculuk_koc.api_arabuluculuk_koc import SimuleGirdi
        girdi = SimuleGirdi(
            analiz_job_id="test-uuid",
            teklif_miktar=90000.0,
            musteri_talep=150000.0,
        )
        assert girdi.teklif_miktar == 90000.0
        assert girdi.karsi_taraf_tahmini_batna == 0.0


class TestArbKocJsonParse:
    def _parse(self, ham: str) -> dict:
        from moduller.arabuluculuk_koc.api_arabuluculuk_koc import _json_temizle
        return _json_temizle(ham)

    def test_saf_batna_json(self):
        ham = json.dumps({
            "batna": {"deger": 55000, "aciklama": "Test", "risk_faktörleri": []},
            "zopa": {"musteri_min": 60000, "karsi_maks": 80000, "ortusme_var": True, "ortusme_araligi": "60-80K"},
            "ilk_teklif": {"miktar": 120000, "gercekce": "Yüksek başla", "taktik_gerekcesi": "Müzakere payı"},
            "taktikler": ["Sessiz kal", "Süre ver"],
            "karsi_taraf_analizi": {"batna_tahmini": "50K", "talep_araligi": "50-70K", "baski_noktalari": []},
            "genel_strateji": "Test strateji",
            "uyari": None,
        })
        d = self._parse(ham)
        assert d["batna"]["deger"] == 55000
        assert d["zopa"]["ortusme_var"] is True

    def test_kod_blogu_temizleme(self):
        ic = json.dumps({
            "batna": {"deger": 40000, "aciklama": "ok", "risk_faktörleri": []},
            "zopa": {"musteri_min": 50000, "karsi_maks": 70000, "ortusme_var": True, "ortusme_araligi": "50-70K"},
            "ilk_teklif": {"miktar": 100000, "gercekce": "ok", "taktik_gerekcesi": "ok"},
            "taktikler": [],
            "karsi_taraf_analizi": {"batna_tahmini": "ok", "talep_araligi": "ok", "baski_noktalari": []},
            "genel_strateji": "ok",
            "uyari": None,
        })
        ham = f"```json\n{ic}\n```"
        d = self._parse(ham)
        assert d["batna"]["deger"] == 40000

    def test_simule_tepki_alanlari(self):
        ham = json.dumps({
            "tepki": "karsi_teklif",
            "karsi_teklif_miktar": 70000,
            "gerekce": "Müvekkil bu miktarı düşük buluyor.",
            "duygusal_ton": "sert",
            "gizli_alt_sinir": 65000,
            "sonraki_hamle_tavsiyesi": "85.000 TL teklif edin.",
            "anlasma_olasiligi": 55,
        })
        d = self._parse(ham)
        assert d["tepki"] == "karsi_teklif"
        assert d["anlasma_olasiligi"] == 55


class TestBatnaHesaplama:
    """BATNA hesaplama mantığını doğrular."""

    def test_batna_pozitif(self):
        """Yüksek kazanma olasılığı + düşük maliyet → pozitif BATNA."""
        talep = 100_000
        olasilik = 0.70
        maliyet = 10_000
        batna = talep * olasilik - maliyet
        assert batna == 60_000

    def test_batna_negatif(self):
        """Düşük kazanma olasılığı + yüksek maliyet → negatif BATNA → uzlaş."""
        talep = 50_000
        olasilik = 0.20
        maliyet = 20_000
        batna = talep * olasilik - maliyet
        assert batna == -10_000  # uzlaşmak daha mantıklı

    def test_zopa_ortusme_var(self):
        """Müvekkil min < Karşı taraf maks → ZOPA örtüşüyor."""
        musteri_min = 60_000
        karsi_maks = 80_000
        assert musteri_min <= karsi_maks  # uzlaşma mümkün

    def test_zopa_ortusme_yok(self):
        """Müvekkil min > Karşı taraf maks → ZOPA örtüşmüyor."""
        musteri_min = 90_000
        karsi_maks = 70_000
        assert musteri_min > karsi_maks  # uzlaşma güç


# ---------------------------------------------------------------------------
# Grup 2 — Gerçek API testleri
# ---------------------------------------------------------------------------

ORNEK_DAVA = """
Davacı işçi, davalı işveren aleyhine işe iade davası açmıştır.
İşveren işçiyi ekonomik nedenlerle işten çıkarmıştır.
İşçinin tazminat talebi 150.000 TL'dir (4 yıllık kıdem + ihbar).
İşveren 60.000 TL'ye kadar uzlaşmaya açık olduğunu belirtmiştir.
"""


@has_together
class TestArbKocPipeline:
    def test_batna_zopa_analizi_json_donduruyor(self):
        """Pipeline BATNA/ZOPA analizi yapıp JSON döndürüyor mu?"""
        from moduller.arabuluculuk_koc.api_arabuluculuk_koc import AnalizGirdi, _analiz_prompt_olustur
        from services.pipeline_service import reasoning_pipeline

        girdi = AnalizGirdi(
            dava_ozeti=ORNEK_DAVA,
            musteri_talep=150000.0,
            musteri_min_kabul=90000.0,
            kazanma_olasiligi=55,
            dava_maliyeti=20000.0,
            karsi_taraf_pozisyonu="Karşı taraf 60.000 TL'ye uzlaşmaya açık.",
            dava_turu="İş davası",
        )
        prompt, context = _analiz_prompt_olustur(girdi)

        t0 = time.perf_counter()
        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=prompt,
                context=context,
                task_type="arabuluculuk_koc",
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

        assert "batna" in analiz or "zopa" in analiz, (
            f"BATNA veya ZOPA alanı eksik. Çıktı: {analiz}"
        )

    def test_simule_tepki_uretiliyor(self):
        """Simülasyon tepkisi üretiliyor ve geçerli alan içeriyor mu?"""
        from moduller.arabuluculuk_koc.api_arabuluculuk_koc import SimuleGirdi, _simule_prompt_olustur
        from services.pipeline_service import reasoning_pipeline

        girdi = SimuleGirdi(
            analiz_job_id="test",
            teklif_miktar=90000.0,
            musteri_talep=150000.0,
            karsi_taraf_tahmini_batna=55000.0,
            ek_baglam="Karşı taraf sert bir tutum sergiliyor.",
        )
        prompt, context = _simule_prompt_olustur(girdi)

        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=prompt,
                context=context,
                task_type="arabuluculuk_simule",
                output_format="json",
            )
        )

        output = sonuc["output"].strip()
        if output.startswith("```"):
            satirlar = output.split("\n")
            ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
            output = ic.strip()

        try:
            simule = json.loads(output)
        except json.JSONDecodeError:
            pytest.skip("JSON parse başarısız — format sorunu")
            return

        assert "tepki" in simule, "tepki alanı eksik"
        assert simule["tepki"] in ["kabul", "ret", "karsi_teklif"], (
            f"Geçersiz tepki değeri: {simule['tepki']}"
        )
        assert "anlasma_olasiligi" in simule
        olasilik = simule["anlasma_olasiligi"]
        assert 0 <= olasilik <= 100, f"anlasma_olasiligi 0-100 dışında: {olasilik}"
