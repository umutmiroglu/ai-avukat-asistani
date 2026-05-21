"""
tests/test_model_router.py — A0.7 doğrulama testleri.

Test 1: Model router — her task_type doğru gruba gidiyor mu? (API çağrısı yok)
Test 2: Sonnet Türkçe dilekçe kalitesi (gerçek API)
Test 3: Pipeline çıktı kalitesi + süre (gerçek API)
Test 4: ARQ task fonksiyonu Redis mock'u ile

Gerçek API çağrısı yapan testler ANTHROPIC_API_KEY veya TOGETHERAI_API_KEY olmadan skip edilir.
"""
import asyncio
import os
import sys
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, ".")

# ── Marker'lar ────────────────────────────────────────────────────────────────

has_anthropic = pytest.mark.skipif(
    not os.getenv("ANTHROPIC_API_KEY"),
    reason="ANTHROPIC_API_KEY gerekli",
)

has_together = pytest.mark.skipif(
    not os.getenv("TOGETHERAI_API_KEY")
    or os.getenv("TOGETHERAI_API_KEY") == "test_key",
    reason="Gerçek TOGETHERAI_API_KEY gerekli",
)


# ── Test 1: Model Router — routing grupları (API çağrısı yok) ─────────────────

class TestModelRouterRouting:
    """Routing tablosunun doğruluğunu API çağrısı olmadan test eder."""

    def test_pipeline_gorevler(self):
        from services.model_router import _PIPELINE_GOREVLER
        assert "analiz" in _PIPELINE_GOREVLER
        assert "risk" in _PIPELINE_GOREVLER
        assert "simulasyon" in _PIPELINE_GOREVLER

    def test_sonnet_gorevler(self):
        from services.model_router import _SONNET_GOREVLER
        assert "dilekce" in _SONNET_GOREVLER

    def test_70b_gorevler(self):
        from services.model_router import _LLM70B_GOREVLER
        assert "sohbet" in _LLM70B_GOREVLER
        assert "ceviri" in _LLM70B_GOREVLER
        assert "ozet" in _LLM70B_GOREVLER

    def test_gruplar_cakismiyor(self):
        from services.model_router import (
            _PIPELINE_GOREVLER, _SONNET_GOREVLER, _LLM70B_GOREVLER,
        )
        tum = list(_PIPELINE_GOREVLER) + list(_SONNET_GOREVLER) + list(_LLM70B_GOREVLER)
        assert len(tum) == len(set(tum)), "Bir task_type birden fazla gruba atanmış"

    def test_mesaj_formati_sistem_ile(self):
        from services.model_router import _mesajlari_hazirla
        msgs = _mesajlari_hazirla("soru", "bagalm", "sistem")
        assert msgs[0] == {"role": "system", "content": "sistem"}
        assert msgs[1] == {"role": "user", "content": "bagalm"}
        assert msgs[2]["role"] == "assistant"
        assert msgs[3] == {"role": "user", "content": "soru"}

    def test_mesaj_formati_sistem_olmadan(self):
        from services.model_router import _mesajlari_hazirla
        msgs = _mesajlari_hazirla("soru")
        assert len(msgs) == 1
        assert msgs[0] == {"role": "user", "content": "soru"}

    def test_mesaj_formati_baglan_olmadan(self):
        from services.model_router import _mesajlari_hazirla
        msgs = _mesajlari_hazirla("soru", system="sistem")
        assert msgs[0]["role"] == "system"
        assert msgs[1] == {"role": "user", "content": "soru"}
        assert len(msgs) == 2

    def test_model_sabitleri_mevcut(self):
        from services.model_router import MODEL_SONNET, MODEL_70B, MODEL_R1
        assert MODEL_SONNET, "MODEL_SONNET boş"
        assert MODEL_70B, "MODEL_70B boş"
        assert MODEL_R1, "MODEL_R1 boş"
        assert "70B" in MODEL_70B or "llama" in MODEL_70B.lower()

    def test_api_key_routing_together(self):
        from services.model_router import _api_key_for
        key = _api_key_for("together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo")
        # together key varsa dön, yoksa None — her ikisi de geçerli
        assert key is None or isinstance(key, str)

    def test_api_key_routing_anthropic(self):
        from services.model_router import _api_key_for
        key = _api_key_for("claude-sonnet-4-6")
        assert key is None  # Anthropic kendi env'ini okur


# ── Test 2: Sonnet Türkçe dilekçe kalitesi (gerçek API) ──────────────────────

class TestSonnetDilekceKalitesi:
    """3 farklı dilekçe prompt'uyla Sonnet çıktı kalitesini ölçer."""

    @has_anthropic
    def test_kira_tahliye_dilekce(self):
        """Kira tahliye davası dilekçe taslağı Türkçe ve yeterince uzun olmalı."""
        from services.model_router import route

        result = asyncio.run(route(
            task_type="dilekce",
            prompt=(
                "Kiracı 3 aydır kira ödemiyor. "
                "TBK 315 uyarınca tahliye dilekçesi taslağı yaz."
            ),
        ))

        cikti = result["output"]
        assert len(cikti) > 300, "Dilekçe çok kısa"
        # Türkçe karakter kontrolü
        assert any(c in cikti for c in "çğışöüÇĞİŞÖÜ"), "Türkçe karakter yok"
        # Hukuki içerik kontrolü
        assert any(k in cikti.lower() for k in ["tbk", "tahliye", "kira", "borçlar"]), \
            "Hukuki anahtar kelime bulunamadı"
        assert result["model"] == os.getenv("MODEL_SONNET", "claude-sonnet-4-6")

    @has_anthropic
    def test_is_davasi_dilekce(self):
        """İş davası kıdem tazminatı dilekçesi."""
        from services.model_router import route

        result = asyncio.run(route(
            task_type="dilekce",
            prompt=(
                "İşçi haksız yere işten çıkarıldı. "
                "Kıdem ve ihbar tazminatı için dilekçe taslağı yaz."
            ),
        ))

        cikti = result["output"]
        assert len(cikti) > 300
        assert any(c in cikti for c in "çğışöüÇĞİŞÖÜ")
        assert any(k in cikti.lower() for k in ["kıdem", "tazminat", "iş", "işçi"])

    @has_anthropic
    def test_tuketici_sikayeti_dilekce(self):
        """Tüketici ayıplı mal şikâyet dilekçesi."""
        from services.model_router import route

        result = asyncio.run(route(
            task_type="dilekce",
            prompt=(
                "Satın alınan ürün ayıplı çıktı. "
                "TKHK kapsamında iade talebi dilekçesi yaz."
            ),
        ))

        cikti = result["output"]
        assert len(cikti) > 300
        assert any(c in cikti for c in "çğışöüÇĞİŞÖÜ")
        assert any(k in cikti.lower() for k in ["tkhk", "ayıp", "tüketici", "iade"])

    @has_anthropic
    def test_sonnet_suresi_makul(self):
        """Sonnet 60 saniyenin altında yanıt vermeli."""
        from services.model_router import route

        t0 = time.perf_counter()
        asyncio.run(route(task_type="dilekce", prompt="Kısa bir dilekçe giriş paragrafı yaz."))
        sure = time.perf_counter() - t0

        assert sure < 60, f"Sonnet çok yavaş: {sure:.1f}s"


# ── Test 3: Pipeline çıktı kalitesi + süre ───────────────────────────────────

class TestPipelineKalite:
    """Haiku → Sonnet pipeline testleri."""

    @has_anthropic
    def test_risk_analizi_yapisi(self):
        """Risk analizi markdown başlıkları ve hukuki içerik içermeli."""
        from services.pipeline_service import reasoning_pipeline

        result = asyncio.run(reasoning_pipeline(
            task_type="risk",
            prompt="Kira sözleşmesinde cezai şart aylık kiranın 6 katı olarak belirlenmiş.",
            output_format="markdown",
        ))

        cikti = result["output"]
        assert len(cikti) > 200, "Risk analizi çok kısa"
        assert any(c in cikti for c in "çğışöüÇĞİŞÖÜ"), "Türkçe karakter yok"
        assert any(k in cikti.lower() for k in ["risk", "tbk", "cezai", "şart"]), \
            "Hukuki anahtar kelime bulunamadı"
        assert result["task_type"] == "risk"

    @has_anthropic
    def test_pipeline_suresi_hedef(self):
        """Pipeline 90 saniyenin altında tamamlanmalı."""
        from services.pipeline_service import reasoning_pipeline

        result = asyncio.run(reasoning_pipeline(
            task_type="analiz",
            prompt="Kiracı 3 aydır kira ödemiyor. Tahliye davası açılabilir mi?",
            context="Kira sözleşmesi 2023 tarihli, aylık 15.000 TL.",
        ))

        sure = result["duration_total"]
        assert sure < 90, f"Pipeline 90s hedefini aştı: {sure:.1f}s"

    @has_anthropic
    def test_pipeline_reasoning_dolu(self):
        """Pipeline'da reasoning (Haiku çıktısı) boş olmamalı."""
        from services.pipeline_service import reasoning_pipeline

        result = asyncio.run(reasoning_pipeline(
            task_type="analiz",
            prompt="Sözleşmede belirsiz bir ödeme vadesi var. Hukuki riski nedir?",
        ))

        assert result.get("reasoning"), "Haiku reasoning çıktısı boş"
        assert result.get("output"), "Sonnet çıktısı boş"

    @has_anthropic
    def test_simulasyon_karsi_arguman(self):
        """Simülasyon karşı argüman üretmeli."""
        from services.pipeline_service import reasoning_pipeline

        result = asyncio.run(reasoning_pipeline(
            task_type="simulasyon",
            prompt=(
                "Müvekkil TBK 30 uyarınca esaslı hata gerekçesiyle "
                "sözleşmeyi iptal etmek istiyor."
            ),
        ))

        cikti = result["output"]
        assert len(cikti) > 200
        assert any(c in cikti for c in "çğışöüÇĞİŞÖÜ")


# ── Test 4: ARQ task — Redis mock'u ile ──────────────────────────────────────

class TestPipelineTask:
    """run_pipeline_task() ARQ entegrasyonunu Redis mock'u ile test eder."""

    @has_anthropic
    def test_basarili_gorev_redis_gunceller(self):
        """Başarılı görevde Redis'te durum 'tamamlandi' olmalı."""
        from tasks.pipeline_tasks import run_pipeline_task

        # Redis mock
        redis_mock = AsyncMock()
        redis_mock.hset = AsyncMock()
        redis_mock.expire = AsyncMock()
        redis_mock.rpush = AsyncMock()

        ctx = {"redis": redis_mock}

        asyncio.run(run_pipeline_task(
            ctx,
            job_id="test-job-001",
            task_type="analiz",
            prompt="Kiracı kira ödemiyor, ne yapabilirim?",
            context="",
            user_id="test_user",
            output_format="markdown",
        ))

        # hset en az 2 kez çağrılmalı: başta (isleniyor) + sonda (tamamlandi)
        assert redis_mock.hset.call_count >= 2

        # Son hset çağrısında durum "tamamlandi" olmalı
        son_cagri_kwargs = redis_mock.hset.call_args_list[-1]
        mapping = son_cagri_kwargs.kwargs.get("mapping") or son_cagri_kwargs.args[1] \
            if len(son_cagri_kwargs.args) > 1 else {}
        if not mapping:
            # positional: hset(key, mapping=...)
            for call in redis_mock.hset.call_args_list:
                m = call.kwargs.get("mapping", {})
                if m.get("durum") == "tamamlandi":
                    mapping = m
                    break
        assert mapping.get("durum") == "tamamlandi", \
            f"Beklenen 'tamamlandi', gelen: {mapping.get('durum')}"

    def test_hata_durumunda_redis_hata_yazar(self):
        """pipeline_service hata fırlatırsa Redis'te durum 'hata' yazılmalı."""
        from tasks.pipeline_tasks import run_pipeline_task

        redis_mock = AsyncMock()
        redis_mock.hset = AsyncMock()
        redis_mock.expire = AsyncMock()
        redis_mock.rpush = AsyncMock()

        ctx = {"redis": redis_mock}

        with patch(
            "tasks.pipeline_tasks.reasoning_pipeline",
            side_effect=RuntimeError("Test hatası"),
        ):
            asyncio.run(run_pipeline_task(
                ctx,
                job_id="test-job-002",
                task_type="analiz",
                prompt="test",
            ))

        # Hata durumunda hset "hata" ile çağrılmalı
        hata_yazildi = any(
            call.kwargs.get("mapping", {}).get("durum") == "hata"
            for call in redis_mock.hset.call_args_list
        )
        assert hata_yazildi, "Redis'e 'hata' durumu yazılmadı"

    def test_redis_key_prefix_dogru(self):
        """Redis key prefix'i 'pipe:{job_id}' formatında olmalı."""
        from tasks.pipeline_tasks import run_pipeline_task

        redis_mock = AsyncMock()
        redis_mock.hset = AsyncMock()
        redis_mock.expire = AsyncMock()
        redis_mock.rpush = AsyncMock()

        ctx = {"redis": redis_mock}

        with patch("tasks.pipeline_tasks.reasoning_pipeline", new_callable=AsyncMock,
                   return_value={"output": "test", "reasoning": "", "model": "x",
                                 "duration_r1": 0, "duration_sonnet": 0, "duration_total": 0}):
            asyncio.run(run_pipeline_task(ctx, job_id="abc-123", task_type="analiz", prompt="x"))

        # hset'in her çağrısında key "pipe:abc-123" ile başlamalı
        for call in redis_mock.hset.call_args_list:
            key = call.args[0] if call.args else ""
            assert key.startswith("pipe:abc-123"), f"Yanlış Redis key: {key}"
