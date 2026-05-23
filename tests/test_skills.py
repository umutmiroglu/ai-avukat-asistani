"""
tests/test_skills.py — A3: Skills / Beceri Sistemi testleri.

Grup 1 (API çağrısı yok):
  - Endpoint yolları ve şema
  - skills_db CRUD fonksiyonları
  - Parametre ikamesi mantığı
  - Eksik parametre tespiti
  - Hazır kütüphane yükleme
  - Tip validasyonu

Grup 2 (gerçek API — TOGETHERAI_API_KEY):
  - Prompt skill'i pipeline'dan geçirip output üretiyor mu?
"""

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
# Grup 1 — Şema ve yapılandırma
# ---------------------------------------------------------------------------

class TestSkillsEndpointler:
    def test_endpoint_yollari(self):
        from moduller.skills.api_skills import router
        yollar = [r.path for r in router.routes]
        assert "/api/skills" in yollar
        assert "/api/skills/{skill_id}" in yollar
        assert "/api/skills/{skill_id}/calistir" in yollar
        assert "/api/skills/calistir/{job_id}" in yollar
        assert "/api/skills/hazir-yukle" in yollar

    def test_olustur_girdi_validasyonu(self):
        from moduller.skills.api_skills import SkillOlusturGirdi
        g = SkillOlusturGirdi(
            ad="Test Skill",
            tip="prompt",
            prompt_sablonu="Dava: {dava} için analiz yap.",
            parametreler=["dava"],
        )
        assert g.ad == "Test Skill"
        assert g.tip == "prompt"
        assert "dava" in g.parametreler

    def test_olustur_girdi_kisa_ad_gecersiz(self):
        import pydantic
        from moduller.skills.api_skills import SkillOlusturGirdi
        with pytest.raises(pydantic.ValidationError):
            SkillOlusturGirdi(ad="A", tip="prompt", prompt_sablonu="Yeterince uzun bir prompt metni.")

    def test_calistir_girdi_varsayilan_bos(self):
        from moduller.skills.api_skills import CalistirGirdi
        g = CalistirGirdi()
        assert g.parametreler == {}

    def test_calistir_girdi_parametreli(self):
        from moduller.skills.api_skills import CalistirGirdi
        g = CalistirGirdi(parametreler={"musteri_adi": "Ahmet Y.", "dava_turu": "kira"})
        assert g.parametreler["musteri_adi"] == "Ahmet Y."


class TestParametreIkamesi:
    """_parametre_doldur ve _eksik_parametreler mantığı."""

    def test_basit_ikame(self):
        from moduller.skills.api_skills import _parametre_doldur
        sablon = "Müvekkil: {musteri_adi}, Dava: {dava_turu}"
        sonuc = _parametre_doldur(sablon, {"musteri_adi": "Ali", "dava_turu": "kira"})
        assert "Ali" in sonuc
        assert "kira" in sonuc
        assert "{musteri_adi}" not in sonuc

    def test_eksik_parametre_ikame_edilmez(self):
        from moduller.skills.api_skills import _parametre_doldur
        sablon = "Müvekkil: {musteri_adi}"
        sonuc = _parametre_doldur(sablon, {})
        # Eksik parametre → yer tutucu kalır
        assert "{musteri_adi}" in sonuc

    def test_eksik_parametre_tespiti(self):
        from moduller.skills.api_skills import _eksik_parametreler
        sablon = "Müvekkil: {musteri_adi}, Talep: {talep}"
        eksik = _eksik_parametreler(sablon, {"musteri_adi": "Ali"})
        assert "talep" in eksik
        assert "musteri_adi" not in eksik

    def test_tum_parametreler_verilmis(self):
        from moduller.skills.api_skills import _eksik_parametreler
        sablon = "Müvekkil: {musteri_adi}"
        eksik = _eksik_parametreler(sablon, {"musteri_adi": "Ali"})
        assert eksik == []

    def test_parametre_yok_sablon(self):
        from moduller.skills.api_skills import _eksik_parametreler
        sablon = "Sabit metin, parametre yok."
        eksik = _eksik_parametreler(sablon, {})
        assert eksik == []


class TestSkillsDb:
    """skills_db CRUD ve iş mantığı testleri."""

    def setup_method(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        from moduller.skills import skills_db
        skills_db._DB_PATH = self._tmp.name
        os.environ["SKILLS_DB_PATH"] = self._tmp.name
        skills_db.init_db()

    def teardown_method(self):
        try:
            os.unlink(self._tmp.name)
        except Exception:
            pass

    def test_skill_olustur_ve_getir(self):
        from moduller.skills import skills_db
        s = skills_db.skill_olustur(
            kullanici="user1",
            ad="Test Skill",
            aciklama="Test açıklaması",
            tip="prompt",
            prompt_sablonu="Müvekkil: {musteri_adi}",
            parametreler=["musteri_adi"],
        )
        assert s["id"] >= 1
        assert s["ad"] == "Test Skill"
        assert s["tip"] == "prompt"
        assert "musteri_adi" in s["parametreler"]

    def test_skill_listele_bos(self):
        from moduller.skills import skills_db
        liste = skills_db.skill_listele("bos_kullanici")
        assert liste == []

    def test_skill_listele_dolu(self):
        from moduller.skills import skills_db
        skills_db.skill_olustur("u1", "A", tip="prompt", prompt_sablonu="Prompt metni yeterince uzun")
        skills_db.skill_olustur("u1", "B", tip="template", prompt_sablonu="Şablon metni uzun olmalı")
        skills_db.skill_olustur("u2", "C", tip="kural", prompt_sablonu="Kural metni farklı kullanıcı")
        liste = skills_db.skill_listele("u1")
        assert len(liste) == 2
        assert all(s["kullanici"] == "u1" for s in liste)

    def test_skill_guncelle(self):
        from moduller.skills import skills_db
        s = skills_db.skill_olustur("u1", "Eski Ad", tip="prompt", prompt_sablonu="Eski şablon metni uzunca")
        guncel = skills_db.skill_guncelle(s["id"], "u1", ad="Yeni Ad")
        assert guncel["ad"] == "Yeni Ad"

    def test_skill_sil_soft_delete(self):
        from moduller.skills import skills_db
        s = skills_db.skill_olustur("u1", "Silinecek", tip="kural", prompt_sablonu="Kural metni buraya yaz")
        assert skills_db.skill_sil(s["id"], "u1") is True
        assert skills_db.skill_getir(s["id"], "u1") is None
        assert len(skills_db.skill_listele("u1")) == 0

    def test_kullanim_sayaci(self):
        from moduller.skills import skills_db
        s = skills_db.skill_olustur("u1", "Sayaç Test", tip="template", prompt_sablonu="Şablon metni burada")
        assert s["kullanim_sayisi"] == 0
        skills_db.kullanim_guncelle(s["id"])
        skills_db.kullanim_guncelle(s["id"])
        guncel = skills_db.skill_getir(s["id"], "u1")
        assert guncel["kullanim_sayisi"] == 2

    def test_hazir_skilllar_yukle_ilk_kez(self):
        from moduller.skills import skills_db
        yuklendi = skills_db.hazir_skilllar_yukle("yeni_kullanici")
        assert yuklendi == 4  # 4 hazır skill var
        liste = skills_db.skill_listele("yeni_kullanici")
        assert len(liste) == 4

    def test_hazir_skilllar_yukle_tekrar_etki_yok(self):
        from moduller.skills import skills_db
        skills_db.hazir_skilllar_yukle("test_user")
        tekrar = skills_db.hazir_skilllar_yukle("test_user")
        assert tekrar == 0  # Zaten yüklü

    def test_farkli_kullanicilar_izole(self):
        from moduller.skills import skills_db
        skills_db.hazir_skilllar_yukle("userA")
        skills_db.hazir_skilllar_yukle("userB")
        a = skills_db.skill_listele("userA")
        b = skills_db.skill_listele("userB")
        assert len(a) == 4 and len(b) == 4
        # Aralarında karışıklık yok
        assert all(s["kullanici"] == "userA" for s in a)

    def test_tip_tur_leri(self):
        from moduller.skills import skills_db
        for tip in ("prompt", "template", "kural"):
            s = skills_db.skill_olustur("u1", f"Skill {tip}", tip=tip, prompt_sablonu="Şablon metni yeterince uzun")
            assert s["tip"] == tip

    def test_kullanim_sirasina_gore_sirali(self):
        from moduller.skills import skills_db
        a = skills_db.skill_olustur("u1", "A", tip="prompt", prompt_sablonu="A prompt şablonu uzun")
        b = skills_db.skill_olustur("u1", "B", tip="prompt", prompt_sablonu="B prompt şablonu uzun")
        skills_db.kullanim_guncelle(b["id"])
        skills_db.kullanim_guncelle(b["id"])
        skills_db.kullanim_guncelle(b["id"])
        skills_db.kullanim_guncelle(a["id"])
        # B daha çok kullanıldı → önce gelmeli
        liste = skills_db.skill_listele("u1")
        assert liste[0]["ad"] == "B"


class TestPipelineKayitli:
    def test_skill_task_type_kayitli(self):
        from services.pipeline_service import _SISTEM_PROMPTLARI
        assert "skill" in _SISTEM_PROMPTLARI
        prompts = _SISTEM_PROMPTLARI["skill"]
        assert "r1" in prompts and "sonnet" in prompts

    def test_skill_gorev_aciklama_kayitli(self):
        from tasks.pipeline_tasks import _GOREV_ACIKLAMALARI
        assert "skill" in _GOREV_ACIKLAMALARI


# ---------------------------------------------------------------------------
# Grup 2 — Gerçek API testleri
# ---------------------------------------------------------------------------

@has_together
class TestSkillPipelineGercek:
    def test_prompt_skill_output_uretir(self):
        """Prompt tipi skill pipeline'dan geçirip çıktı üretiyor mu?"""
        import asyncio
        import time
        from services.pipeline_service import reasoning_pipeline

        prompt = (
            "Müvekkil: Ahmet Yılmaz\n"
            "Dava konusu: Kira ödenmedi, tahliye talep ediliyor.\n"
            "Kira miktarı: 12.000 TL\n\n"
            "TBK kapsamında bu kira uyuşmazlığını kısaca analiz et."
        )

        t0 = time.perf_counter()
        sonuc = asyncio.run(
            reasoning_pipeline(
                prompt=prompt,
                context="",
                task_type="skill",
                output_format="markdown",
            )
        )
        sure = time.perf_counter() - t0

        assert "output" in sonuc
        assert len(sonuc["output"]) > 50
        assert sure < 120, f"Pipeline 120s'den uzun sürdü: {sure:.1f}s"
