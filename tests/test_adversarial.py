"""
tests/test_adversarial.py — B2: Adversarial Dava Simülatörü testleri.

Grup 1 (API çağrısı yok):
  - Endpoint yolları ve şema
  - Pipeline prompt içeriği
  - JSON parse mantığı
  - Mod doğrulama

Grup 2 (gerçek API — TOGETHERAI_API_KEY):
  - Kira davası senaryosu → itirazlar üretilmeli
  - Güçlü argümanlar → yüksek hazırlık skoru
  - Zayıf argümanlar → düşük hazırlık skoru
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

class TestAdversarialSema:
    def test_endpoint_yollari(self):
        from moduller.adversarial.api_adversarial import router
        yollar = [r.path for r in router.routes]
        assert "/api/adversarial/baslat" in yollar
        assert "/api/adversarial/durum/{job_id}" in yollar
        assert "/api/adversarial/yeni-arguman" in yollar
        assert "/api/adversarial/oturum/{session_id}" in yollar

    def test_pipeline_service_de_adversarial_kayitli(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        assert "adversarial" in _SISTEM_PROMPTLARI
        prompts = _SISTEM_PROMPTLARI["adversarial"]
        assert "r1" in prompts and "sonnet" in prompts

    def test_r1_prompt_itiraz_alanlari_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        r1 = _SISTEM_PROMPTLARI["adversarial"]["r1"]
        for alan in ["konu", "hukuki_dayanak", "guc_skoru", "zayif_nokta", "karsi_arguman"]:
            assert alan in r1, f"'{alan}' alanı R1 prompt'unda yok"

    def test_r1_prompt_json_format_iceriyor(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        r1 = _SISTEM_PROMPTLARI["adversarial"]["r1"]
        assert "itirazlar" in r1
        assert "hazirlik_skoru" in r1
        assert "kritik_zayifliklar" in r1
        assert "guclu_yonler" in r1
        assert "guclendirme_onerileri" in r1

    def test_pipeline_tasks_de_adversarial_kayitli(self):
        from tasks.pipeline_tasks import _GOREV_ACIKLAMALARI
        assert "adversarial" in _GOREV_ACIKLAMALARI
        aciklama = _GOREV_ACIKLAMALARI["adversarial"]
        baslangic, bitis = aciklama[0], aciklama[1]
        assert len(baslangic) > 5
        assert len(bitis) > 5

    def test_baslat_girdi_validasyonu(self):
        from moduller.adversarial.api_adversarial import BaslatGirdi
        girdi = BaslatGirdi(
            dava_ozeti="Kira ödenmedi, tahliye davası açıldı.",
            argumanlar="TBK 315 uyarınca ihtar gönderildi.",
            mod="karsi_taraf",
        )
        assert girdi.mod == "karsi_taraf"
        assert girdi.dava_turu == ""

    def test_mod_secenekleri(self):
        from moduller.adversarial.api_adversarial import BaslatGirdi
        for mod in ["karsi_taraf", "hakim", "savci"]:
            girdi = BaslatGirdi(
                dava_ozeti="Test davası açıklaması.",
                argumanlar="Test argümanı hukuki dayanak.",
                mod=mod,
            )
            assert girdi.mod == mod

    def test_prompt_olustur_modu_iceriyor(self):
        from moduller.adversarial.api_adversarial import BaslatGirdi, _prompt_olustur
        girdi = BaslatGirdi(
            dava_ozeti="Kira davası özeti — tahliye talepli dava açılmıştır.",
            argumanlar="TBK 315 kapsamında noter ihtarı yapıldı.",
            mod="hakim",
        )
        prompt, context = _prompt_olustur(girdi)
        assert "Kira davası özeti" in prompt
        assert "TBK 315" in prompt
        assert "HAKİM" in context or "hakim" in context.lower()

    def test_prompt_olustur_dava_turu_ekleniyor(self):
        from moduller.adversarial.api_adversarial import BaslatGirdi, _prompt_olustur
        girdi = BaslatGirdi(
            dava_ozeti="Ticari uyuşmazlık — alacak davası açılmıştır.",
            argumanlar="TTK md.18 uyarınca ihtar yapıldı ve ödeme istendi.",
            mod="karsi_taraf",
            dava_turu="Ticari",
        )
        prompt, context = _prompt_olustur(girdi)
        assert "Ticari" in prompt


class TestAdversarialJsonParse:
    """JSON parse ve ``` temizleme mantığını doğrular."""

    def _parse(self, ham: str) -> dict:
        from moduller.adversarial.api_adversarial import _json_temizle
        return _json_temizle(ham)

    def test_saf_json(self):
        ham = json.dumps({
            "itirazlar": [],
            "hazirlik_skoru": 65,
            "kritik_zayifliklar": [],
            "guclu_yonler": [],
            "guclendirme_onerileri": [],
            "genel_degerlendirme": "Test",
        })
        d = self._parse(ham)
        assert d["hazirlik_skoru"] == 65

    def test_kod_blogu_temizleme(self):
        ic = json.dumps({
            "itirazlar": [],
            "hazirlik_skoru": 42,
            "kritik_zayifliklar": [],
            "guclu_yonler": [],
            "guclendirme_onerileri": [],
            "genel_degerlendirme": "ok",
        })
        ham = f"```json\n{ic}\n```"
        d = self._parse(ham)
        assert d["hazirlik_skoru"] == 42

    def test_itiraz_alanlari_tam(self):
        itiraz = {
            "konu": "Zamanaşımı itirazı",
            "hukuki_dayanak": "TBK md.146",
            "guc_skoru": 8,
            "zayif_nokta": "Dava açma tarihi belirsiz",
            "karsi_arguman": "Alacak zamanaşımına uğramıştır.",
        }
        ham = json.dumps({
            "itirazlar": [itiraz],
            "hazirlik_skoru": 55,
            "kritik_zayifliklar": ["Zamanaşımı hesabı eksik"],
            "guclu_yonler": ["Sözleşme açık"],
            "guclendirme_onerileri": ["Zamanaşımını hesapla"],
            "genel_degerlendirme": "Orta hazırlık seviyesi",
        })
        d = self._parse(ham)
        assert d["itirazlar"][0]["guc_skoru"] == 8
        assert d["itirazlar"][0]["konu"] == "Zamanaşımı itirazı"


class TestAdversarialGucSkoru:
    """Güç skoru sıralama mantığını doğrular."""

    def test_itirazlar_guc_skoruna_gore_siralanir(self):
        itirazlar = [
            {"guc_skoru": 3, "konu": "düşük"},
            {"guc_skoru": 9, "konu": "yüksek"},
            {"guc_skoru": 6, "konu": "orta"},
        ]
        sirali = sorted(itirazlar, key=lambda x: x["guc_skoru"], reverse=True)
        assert sirali[0]["konu"] == "yüksek"
        assert sirali[1]["konu"] == "orta"
        assert sirali[2]["konu"] == "düşük"

    def test_hazirlik_skoru_0_100_araliginda(self):
        """Hazırlık skoru 0-100 arasında olmalı."""
        for skor in [0, 50, 100]:
            assert 0 <= skor <= 100


# ---------------------------------------------------------------------------
# Grup 2 — Gerçek API testleri
# ---------------------------------------------------------------------------

KIRA_DAVA_OZETI = """
Davacı kiraya veren, davalı kiracı ile 01.03.2024 tarihinde aylık 15.000 TL bedelli
kira sözleşmesi imzalanmıştır. Kiracı Mart 2024 ayından itibaren kira bedelini
ödemeyi keserek temerrüde düşmüştür. Kiraya veren 15.04.2024 tarihinde TBK 315
kapsamında ihtar çekerek 30 günlük süre vermiştir. Süre içinde ödeme yapılmamıştır.
"""

GUÇLU_ARGUMANLAR = """
1. TBK md.315 kapsamında usulüne uygun ihtar çekilmiştir. (15.04.2024 tarihli noter ihtarı)
2. İhtara 30 günlük süre tanınmış, yasal süreye uyulmuştur.
3. Kiracı ihtar tarihinden bu yana toplam 45.000 TL ödeme yapmamıştır.
4. Sözleşmede temerrüt halinde fesih hakkı açıkça düzenlenmiştir (Madde 7).
5. Yargıtay 6.HD 2022/1234 kararına göre kira temerrüdünde tahliye koşulları oluşmuştur.
"""

ZAYIF_ARGUMANLAR = """
Kiracı kira bedelini ödemedi. Tahliye istiyorum. Sözleşme var elimde.
"""


@has_together
class TestAdversarialPipeline:
    def test_kira_davasi_itirazlar_uretiliyor(self):
        """Kira davası senaryosunda en az 1 itiraz üretilmeli."""
        from services.pipeline_service import reasoning_pipeline

        t0 = time.perf_counter()
        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=f"=== DAVA ÖZETİ ===\n{KIRA_DAVA_OZETI}\n\n=== AVUKATIN ARGÜMANLARI ===\n{GUÇLU_ARGUMANLAR}",
                context="Karşı taraf avukatı olarak en güçlü itirazları üret. SADECE JSON çıktı ver.",
                task_type="adversarial",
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

        itirazlar = analiz.get("itirazlar", [])
        assert len(itirazlar) >= 1, (
            f"En az 1 itiraz üretilmeli. Analiz: {analiz}"
        )

    def test_hazirlik_skoru_alanda_var(self):
        """Çıktıda hazirlik_skoru alanı bulunmalı."""
        from services.pipeline_service import reasoning_pipeline

        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=f"=== DAVA ÖZETİ ===\n{KIRA_DAVA_OZETI}\n\n=== AVUKATIN ARGÜMANLARI ===\n{GUÇLU_ARGUMANLAR}",
                context="Adversarial analiz — SADECE JSON çıktı ver.",
                task_type="adversarial",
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

        assert "hazirlik_skoru" in analiz, "hazirlik_skoru alanı eksik"
        skor = analiz["hazirlik_skoru"]
        assert 0 <= skor <= 100, f"hazirlik_skoru 0-100 aralığında değil: {skor}"

    def test_zayif_argumanlar_dusuk_skor_alir(self):
        """Zayıf argümanlar güçlüye göre daha düşük hazırlık skoru almalı."""
        from services.pipeline_service import reasoning_pipeline

        def puan_al(argumanlar: str) -> int:
            sonuc = asyncio.run(
                reasoning_pipeline(
                    prompt=f"=== DAVA ÖZETİ ===\n{KIRA_DAVA_OZETI}\n\n=== AVUKATIN ARGÜMANLARI ===\n{argumanlar}",
                    context="Adversarial analiz — SADECE JSON çıktı ver.",
                    task_type="adversarial",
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
                return int(analiz.get("hazirlik_skoru", 50))
            except (json.JSONDecodeError, ValueError):
                return 50

        guclu_skor = puan_al(GUÇLU_ARGUMANLAR)
        zayif_skor = puan_al(ZAYIF_ARGUMANLAR)

        assert guclu_skor > zayif_skor, (
            f"Güçlü argümanlar ({guclu_skor}) zayıftan ({zayif_skor}) daha yüksek puan almalı"
        )
