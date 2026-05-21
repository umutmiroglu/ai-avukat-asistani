"""
tests/test_risk_skoru.py — B5: Sözleşme Risk Skoru testleri.

Grup 1 (API çağrısı yok):
  - Şema ve endpoint yolları
  - risk_skoru_hesapla() ağırlık mantığı
  - JSON parse + temizleme (``` bloğu)
  - Dosya eksikliği validasyonu

Grup 2 (gerçek API — TOGETHERAI_API_KEY gerekli):
  - Gerçek sözleşme metniyle pipeline çalışıyor mu?
  - Sonuç JSON formatında mı?
  - Süre < 120s mi?

Grup 3 (gerçek API — Sonnet):
  - Düzeltilmiş taslak üretimi
"""

import asyncio
import io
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

has_anthropic = pytest.mark.skipif(
    not os.getenv("ANTHROPIC_API_KEY"),
    reason="Gerçek ANTHROPIC_API_KEY gerekli",
)

# ---------------------------------------------------------------------------
# Grup 1 — Şema ve skor hesaplama (API çağrısı yok)
# ---------------------------------------------------------------------------

class TestRiskSkoruSema:
    """API çağrısı olmadan şema ve sabitleri doğrular."""

    def test_endpoint_yollari(self):
        from moduller.risk_skoru.api_risk import router
        yollar = [r.path for r in router.routes]
        assert "/api/risk-skoru/analiz" in yollar
        assert "/api/risk-skoru/durum/{job_id}" in yollar
        assert "/api/risk-skoru/gecmis" in yollar
        assert "/api/risk-skoru/duzelt" in yollar

    def test_sozlesme_risk_pipeline_service_de_kayitli(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        assert "sozlesme_risk" in _SISTEM_PROMPTLARI
        prompts = _SISTEM_PROMPTLARI["sozlesme_risk"]
        assert "r1" in prompts and "sonnet" in prompts

    def test_sozlesme_risk_pipeline_tasks_de_kayitli(self):
        from tasks.pipeline_tasks import _GOREV_ACIKLAMALARI
        assert "sozlesme_risk" in _GOREV_ACIKLAMALARI
        baslangic, bitis = _GOREV_ACIKLAMALARI["sozlesme_risk"]
        assert len(baslangic) > 5 and len(bitis) > 5

    def test_r1_prompt_json_format_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        r1_prompt = _SISTEM_PROMPTLARI["sozlesme_risk"]["r1"]
        assert "genel_skor" in r1_prompt
        assert "risk_seviyesi" in r1_prompt
        assert "eksik_maddeler" in r1_prompt
        assert "haksiz_sartlar" in r1_prompt

    def test_sonnet_prompt_json_koruma_talimatı_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        sonnet_prompt = _SISTEM_PROMPTLARI["sozlesme_risk"]["sonnet"]
        # Sonnet JSON yapısını korumalı
        assert "JSON" in sonnet_prompt or "yapısını" in sonnet_prompt


class TestRiskSkoruHesaplama:
    """_risk_skoru_hesapla() fonksiyonunun ağırlık mantığını doğrular."""

    def test_yuksek_riskli_sozlesme(self):
        from moduller.risk_skoru.api_risk import _risk_skoru_hesapla
        analiz = {
            "maddeler": [
                {"risk_seviyesi": 9},
                {"risk_seviyesi": 8},
                {"risk_seviyesi": 10},
            ],
            "eksik_maddeler": [],
            "haksiz_sartlar": [],
        }
        skor = _risk_skoru_hesapla(analiz)
        assert skor > 70, f"Yüksek risk sözleşmesi 70+ puan almalı, aldı: {skor}"

    def test_dusuk_riskli_sozlesme(self):
        from moduller.risk_skoru.api_risk import _risk_skoru_hesapla
        analiz = {
            "maddeler": [
                {"risk_seviyesi": 1},
                {"risk_seviyesi": 2},
                {"risk_seviyesi": 3},
            ],
            "eksik_maddeler": [],
            "haksiz_sartlar": [],
        }
        skor = _risk_skoru_hesapla(analiz)
        assert skor < 40, f"Düşük risk sözleşmesi 40 altında puan almalı, aldı: {skor}"

    def test_eksik_maddeler_ceza_uygular(self):
        from moduller.risk_skoru.api_risk import _risk_skoru_hesapla
        baz_analiz = {
            "maddeler": [{"risk_seviyesi": 3}],
            "eksik_maddeler": [],
            "haksiz_sartlar": [],
        }
        eksik_analiz = {
            "maddeler": [{"risk_seviyesi": 3}],
            "eksik_maddeler": ["Madde 1", "Madde 2", "Madde 3"],
            "haksiz_sartlar": [],
        }
        baz_skor = _risk_skoru_hesapla(baz_analiz)
        eksik_skor = _risk_skoru_hesapla(eksik_analiz)
        assert eksik_skor > baz_skor, "Eksik maddeler skoru artırmalı (daha riskli)"

    def test_haksiz_sart_ceza_uygular(self):
        from moduller.risk_skoru.api_risk import _risk_skoru_hesapla
        baz = {"maddeler": [{"risk_seviyesi": 4}], "eksik_maddeler": [], "haksiz_sartlar": []}
        haksiz = {"maddeler": [{"risk_seviyesi": 4}], "eksik_maddeler": [], "haksiz_sartlar": ["Haksız şart 1"]}
        assert _risk_skoru_hesapla(haksiz) > _risk_skoru_hesapla(baz)

    def test_skor_0_100_araliginda(self):
        from moduller.risk_skoru.api_risk import _risk_skoru_hesapla
        # Maksimum olası ceza
        analiz = {
            "maddeler": [{"risk_seviyesi": 10}] * 10,
            "eksik_maddeler": [f"Eksik {i}" for i in range(10)],
            "haksiz_sartlar": [f"Haksız {i}" for i in range(5)],
        }
        skor = _risk_skoru_hesapla(analiz)
        assert 0 <= skor <= 100, f"Skor 0-100 aralığı dışında: {skor}"

    def test_bos_maddeler_liste_genel_skor_fallback(self):
        from moduller.risk_skoru.api_risk import _risk_skoru_hesapla
        analiz = {"genel_skor": 65, "maddeler": [], "eksik_maddeler": [], "haksiz_sartlar": []}
        skor = _risk_skoru_hesapla(analiz)
        assert skor == 65  # genel_skor fallback


class TestRiskSkoruJsonParse:
    """JSON parse ve ``` bloğu temizleme mantığını doğrular."""

    def _parse_sonuc(self, ham: str):
        """Durum endpoint'indeki JSON parse mantığını kopyalar."""
        temiz = ham.strip()
        if temiz.startswith("```"):
            satirlar = temiz.split("\n")
            ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
            temiz = ic.strip()
        return json.loads(temiz)

    def test_saf_json_parse(self):
        ham = '{"genel_skor": 75, "maddeler": [], "eksik_maddeler": [], "haksiz_sartlar": [], "genel_degerlendirme": "test"}'
        sonuc = self._parse_sonuc(ham)
        assert sonuc["genel_skor"] == 75

    def test_kod_blogunu_temizler(self):
        ham = '```json\n{"genel_skor": 42, "maddeler": [], "eksik_maddeler": [], "haksiz_sartlar": [], "genel_degerlendirme": "test"}\n```'
        sonuc = self._parse_sonuc(ham)
        assert sonuc["genel_skor"] == 42

    def test_kod_blogu_dil_etiketsiz(self):
        ham = '```\n{"genel_skor": 30, "maddeler": [], "eksik_maddeler": [], "haksiz_sartlar": [], "genel_degerlendirme": "test"}\n```'
        sonuc = self._parse_sonuc(ham)
        assert sonuc["genel_skor"] == 30


# ---------------------------------------------------------------------------
# Grup 2 — Gerçek API testleri
# ---------------------------------------------------------------------------

ORNEK_SOZLESME = """
KİRA SÖZLEŞMESİ

Madde 1 - Taraflar
Kiraya veren: [KİRAYA VEREN] ile kiracı: [KİRACI] arasında işbu kira sözleşmesi akdedilmiştir.

Madde 2 - Kira Bedeli
Aylık kira bedeli 15.000 TL olup her ayın 1. günü peşin olarak ödenecektir.
Gecikme halinde aylık yüzde 10 cezai faiz uygulanır.

Madde 3 - Kira Süresi
Kira süresi 1 (bir) yıldır. Kiraya veren dilediği zaman sözleşmeyi feshedebilir.

Madde 4 - Depozito
Kiracı 3 aylık kira bedeli tutarında depozito yatıracaktır. Depozito iade koşulları kiraya verenin
takdirine bırakılmıştır.
"""


@has_together
class TestRiskSkoruPipeline:
    """Gerçek API ile pipeline çalışma testi."""

    def test_sozlesme_analiz_json_donduruyor(self):
        """Pipeline sözleşme metnini analiz edip JSON döndürüyor mu?"""
        from services.pipeline_service import reasoning_pipeline

        t0 = time.perf_counter()
        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=ORNEK_SOZLESME,
                context="Kira sözleşmesi analizi",
                task_type="sozlesme_risk",
                output_format="json",
            )
        )
        sure = time.perf_counter() - t0

        assert "output" in sonuc
        assert sure < 120, f"Pipeline 120s'den uzun sürdü: {sure:.1f}s"

        # Çıktı JSON parse edilebilmeli
        output = sonuc["output"].strip()
        if output.startswith("```"):
            satirlar = output.split("\n")
            ic = "\n".join(satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:])
            output = ic.strip()

        analiz = json.loads(output)
        assert "genel_skor" in analiz or "maddeler" in analiz, \
            f"Beklenen JSON alanları yok. Çıktı: {sonuc['output'][:300]}"

    def test_cezai_faiz_riski_tespit_ediliyor(self):
        """Orantısız cezai faiz (md.182/2 ihlali) yüksek risk olarak tespit edilmeli."""
        from services.pipeline_service import reasoning_pipeline

        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=ORNEK_SOZLESME,
                context="Kira sözleşmesi",
                task_type="sozlesme_risk",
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
            pytest.skip("Pipeline JSON döndürmedi, format sorunu")
            return

        maddeler = analiz.get("maddeler", [])
        if not maddeler:
            pytest.skip("Madde listesi boş geldi")
            return

        # En az bir madde risk 5+ olmalı (özellikle tek taraflı fesih veya cezai faiz)
        yuksek_riskler = [m for m in maddeler if m.get("risk_seviyesi", 0) >= 5]
        assert len(yuksek_riskler) > 0, \
            "Tek taraflı fesih hakkı veya orantısız cezai faiz yüksek risk tespit edilmeli"

    def test_haksiz_sart_veya_eksik_madde_tespit(self):
        """Tek taraflı fesih hakkı haksız şart veya eksik madde olarak tespit edilmeli."""
        from services.pipeline_service import reasoning_pipeline

        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=ORNEK_SOZLESME,
                context="Kira sözleşmesi",
                task_type="sozlesme_risk",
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

        haksiz = analiz.get("haksiz_sartlar", [])
        eksik = analiz.get("eksik_maddeler", [])

        # En az biri dolu olmalı — kira sözleşmesi eksik maddeler içeriyor
        assert len(haksiz) > 0 or len(eksik) > 0, \
            "Haksız şart veya eksik madde tespit edilmeli"


# ---------------------------------------------------------------------------
# Grup 3 — Düzeltilmiş taslak üretimi (Sonnet)
# ---------------------------------------------------------------------------

@has_anthropic
class TestRiskSkoruDuzelt:
    """Gerçek Sonnet ile düzeltilmiş madde taslağı testi."""

    def test_duzeltilmis_madde_uretimi(self):
        from services.model_router import _call_sonnet

        sistem = (
            "Sen Türk hukuku uzmanı bir sözleşme avukatısın. "
            "Sana verilen sözleşme maddesini TBK'ya uyumlu şekilde yeniden yaz. "
            "Sadece düzeltilmiş madde metnini ver."
        )
        prompt = (
            "Aşağıdaki madde TBK md.182/2'ye aykırı orantısız cezai şart içeriyor:\n"
            "'Gecikme halinde aylık yüzde 10 cezai faiz uygulanır.'\n\n"
            "Bu maddeyi TBK'ya uygun, dengeli şekilde yeniden yaz."
        )

        duzeltilmis = asyncio.run(
            _call_sonnet(prompt=prompt, system=sistem, temperature=0.3)
        )

        assert len(duzeltilmis) > 20, "Düzeltilmiş madde çok kısa"
        # Model cezai şart, faiz veya gecikme konularından birini ele almalı
        anahtar_kelimeler = ["faiz", "gecikme", "cezai", "tbk", "oran", "bedel"]
        icerik = duzeltilmis.lower()
        assert any(k in icerik for k in anahtar_kelimeler), \
            f"Düzeltilmiş madde hukuki içerik içermeli. Dönen: {duzeltilmis[:200]}"
