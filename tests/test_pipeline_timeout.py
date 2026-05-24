"""
tests/test_pipeline_timeout.py — Pipeline timeout / fallback senaryoları

Gruplar:
  TestR1FallbackLogic      — 5 test: geçici hata fallback, kalıcı hata re-raise,
                              litellm.Timeout, keyword eşleştirme
  TestGorevAciklamalari    — 2 test: tüm pipeline task_type'larının _GOREV_ACIKLAMALARI'nda
                              ve jobs.py job_timeout değeri
  TestRunPipelineTaskRedis — 3 test: ARQ task hata state'i Redis'e yazar,
                              başlangıç/bitiş adımları

Toplam: 10 test
"""

import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, ".")


# ===========================================================================
# TestR1FallbackLogic — R1 fallback kararları (LiteLLM mock)
# ===========================================================================

class TestR1FallbackLogic:
    """_pipeline() içindeki R1 fallback mantığı — gerçek API çağrısı yok."""

    def test_timeout_keyword_fallback(self):
        """'timeout' içeren exception geçici sayılır → Sonnet fallback tetiklenir."""
        from services.model_router import _pipeline
        import asyncio

        sonnet_called = []

        async def mock_call_r1(*args, **kwargs):
            raise Exception("Request timeout after 30s")

        async def mock_call_sonnet(prompt, context="", system="", temperature=0.2):
            sonnet_called.append(prompt)
            return "Sonnet fallback çıktısı"

        with patch("services.model_router._call_r1", side_effect=mock_call_r1), \
             patch("services.model_router._call_sonnet", side_effect=mock_call_sonnet):
            result = asyncio.run(
                _pipeline("test prompt", context="", system="")
            )

        assert len(sonnet_called) == 1
        assert result["output"] == "Sonnet fallback çıktısı"
        assert result["reasoning"] == ""

    def test_connection_keyword_fallback(self):
        """'connection' içeren exception geçici sayılır → Sonnet fallback tetiklenir."""
        from services.model_router import _pipeline
        import asyncio

        async def mock_call_r1(*args, **kwargs):
            raise Exception("connection refused")

        async def mock_call_sonnet(prompt, context="", system="", temperature=0.2):
            return "Sonnet bağlantı hatası fallback"

        with patch("services.model_router._call_r1", side_effect=mock_call_r1), \
             patch("services.model_router._call_sonnet", side_effect=mock_call_sonnet):
            result = asyncio.run(
                _pipeline("prompt", context="", system="")
            )

        assert result["output"] == "Sonnet bağlantı hatası fallback"

    def test_auth_error_reraises(self):
        """Auth/API key hatası geçici değil → exception re-raise edilir, Sonnet çağrılmaz."""
        from services.model_router import _pipeline
        import asyncio

        async def mock_call_r1(*args, **kwargs):
            raise Exception("AuthenticationError: Missing Anthropic API Key")

        sonnet_called = []

        async def mock_call_sonnet(*args, **kwargs):
            sonnet_called.append(True)
            return "should not be called"

        with patch("services.model_router._call_r1", side_effect=mock_call_r1), \
             patch("services.model_router._call_sonnet", side_effect=mock_call_sonnet):
            with pytest.raises(Exception, match="AuthenticationError"):
                asyncio.run(
                    _pipeline("prompt", context="", system="")
                )

        assert len(sonnet_called) == 0, "Auth hatası Sonnet fallback tetiklememeli"

    def test_litellm_timeout_exception_fallback(self):
        """litellm.exceptions.Timeout → geçici sayılır → Sonnet fallback."""
        from services.model_router import _pipeline
        import asyncio

        # litellm.exceptions.Timeout'u taklit eden class
        class FakeLiteLLMTimeout(Exception):
            pass

        async def mock_call_r1(*args, **kwargs):
            raise FakeLiteLLMTimeout("LiteLLM Timeout")

        async def mock_call_sonnet(prompt, context="", system="", temperature=0.2):
            return "litellm timeout fallback"

        # litellm.exceptions modülünü mock'la
        fake_le = MagicMock()
        fake_le.Timeout = FakeLiteLLMTimeout

        with patch("services.model_router._call_r1", side_effect=mock_call_r1), \
             patch("services.model_router._call_sonnet", side_effect=mock_call_sonnet), \
             patch.dict("sys.modules", {"litellm.exceptions": fake_le}):
            result = asyncio.run(
                _pipeline("prompt", context="", system="")
            )

        assert result["output"] == "litellm timeout fallback"

    def test_sonnet_system_override(self):
        """sonnet_system parametresi boş değilse pipeline Sonnet'e özel sistem promptu kullanır."""
        from services.model_router import _pipeline
        import asyncio

        used_systems = []

        async def mock_call_r1(*args, **kwargs):
            return '{"analiz": "R1 çıktısı"}'

        async def mock_call_sonnet(prompt, context="", system="", temperature=0.2):
            used_systems.append(system)
            return "Sonnet çıktısı"

        with patch("services.model_router._call_r1", side_effect=mock_call_r1), \
             patch("services.model_router._call_sonnet", side_effect=mock_call_sonnet):
            asyncio.run(
                _pipeline("prompt", sonnet_system="Özel sistem promptu")
            )

        assert "Özel sistem promptu" in used_systems


# ===========================================================================
# TestGorevAciklamalari — _GOREV_ACIKLAMALARI eksiksizliği + job_timeout
# ===========================================================================

class TestGorevAciklamalari:
    """pipeline_tasks._GOREV_ACIKLAMALARI tüm pipeline görevleri kapsıyor mu?"""

    def test_tum_pipeline_gorevleri_aciklamada(self):
        from services.model_router import _PIPELINE_GOREVLER
        from tasks.pipeline_tasks import _GOREV_ACIKLAMALARI

        eksik = []
        for gorev in _PIPELINE_GOREVLER:
            if gorev not in _GOREV_ACIKLAMALARI:
                eksik.append(gorev)

        assert not eksik, (
            f"Bu pipeline görevlerinde _GOREV_ACIKLAMALARI eksik: {eksik}\n"
            "tasks/pipeline_tasks.py'e ilgili satırları ekleyin."
        )

    def test_aciklama_tuple_formati(self):
        """Her açıklama (başlangıç, bitiş) tuple'ı içermeli."""
        from tasks.pipeline_tasks import _GOREV_ACIKLAMALARI

        for gorev, aciklama in _GOREV_ACIKLAMALARI.items():
            assert isinstance(aciklama, tuple) and len(aciklama) == 2, (
                f"'{gorev}' açıklaması (baslangic, bitis) 2-tuple olmalı"
            )
            assert aciklama[0] and aciklama[1], f"'{gorev}' açıklama dizesi boş olamaz"

    def test_job_timeout_1800(self):
        """WorkerSettings.job_timeout en az 1800 saniye (30 dk) olmalı."""
        import jobs
        assert jobs.WorkerSettings.job_timeout >= 1800, (
            f"job_timeout={jobs.WorkerSettings.job_timeout} — "
            "R1 (180s) × 2 aşama + Sonnet için en az 1800s gerekli"
        )


# ===========================================================================
# TestRunPipelineTaskRedis — ARQ task Redis durum yazımı
# ===========================================================================

class TestRunPipelineTaskRedis:
    """run_pipeline_task hata durumunda Redis'e doğru state yazar."""

    def _fake_redis(self):
        r = AsyncMock()
        r.hset = AsyncMock()
        r.expire = AsyncMock()
        r.rpush = AsyncMock()
        return r

    def test_hata_durumunda_redis_hata_yazilir(self):
        """Pipeline exception fırlatırsa Redis'te durum='hata' ve hata mesajı yazılır."""
        from tasks.pipeline_tasks import run_pipeline_task
        import asyncio

        r = self._fake_redis()
        ctx = {"redis": r}

        async def mock_pipeline(*args, **kwargs):
            raise RuntimeError("Simulated pipeline failure")

        with patch("tasks.pipeline_tasks.reasoning_pipeline", side_effect=mock_pipeline):
            asyncio.run(
                run_pipeline_task(
                    ctx,
                    job_id="test-job-123",
                    task_type="analiz",
                    prompt="test",
                )
            )

        # hset çağrılarını topla
        hset_calls = r.hset.call_args_list
        son_hset = hset_calls[-1]
        mapping = son_hset[1].get("mapping") or son_hset[0][1]
        assert mapping.get("durum") == "hata"
        assert "Simulated pipeline failure" in mapping.get("hata", "")

    def test_basarili_durumda_tamamlandi_yazilir(self):
        """Pipeline başarılı tamamlandığında Redis'te durum='tamamlandi' yazılır."""
        from tasks.pipeline_tasks import run_pipeline_task
        import asyncio

        r = self._fake_redis()
        ctx = {"redis": r}

        async def mock_pipeline(*args, **kwargs):
            return {
                "output": "Analiz sonucu",
                "reasoning": "R1 reasoning",
                "model": "test-model",
                "duration_r1": 1.5,
                "duration_sonnet": 2.0,
                "duration_total": 3.5,
            }

        with patch("tasks.pipeline_tasks.reasoning_pipeline", side_effect=mock_pipeline):
            asyncio.run(
                run_pipeline_task(
                    ctx,
                    job_id="test-job-456",
                    task_type="analiz",
                    prompt="test",
                )
            )

        hset_calls = r.hset.call_args_list
        son_hset = hset_calls[-1]
        mapping = son_hset[1].get("mapping") or son_hset[0][1]
        assert mapping.get("durum") == "tamamlandi"
        assert mapping.get("sonuc") == "Analiz sonucu"

    def test_baslangic_adimi_eklenir(self):
        """Pipeline başlar başlamaz adım mesajı Redis listesine eklenir."""
        from tasks.pipeline_tasks import run_pipeline_task
        import asyncio

        r = self._fake_redis()
        ctx = {"redis": r}

        async def mock_pipeline(*args, **kwargs):
            raise RuntimeError("erken hata")

        with patch("tasks.pipeline_tasks.reasoning_pipeline", side_effect=mock_pipeline):
            asyncio.run(
                run_pipeline_task(
                    ctx,
                    job_id="test-job-789",
                    task_type="risk",
                    prompt="test",
                )
            )

        rpush_calls = r.rpush.call_args_list
        assert len(rpush_calls) >= 1, "En az 1 adım mesajı bekleniyor"
        # İlk rpush çağrısı başlangıç mesajı olmalı
        ilk_anahtar = rpush_calls[0][0][0]
        assert "test-job-789" in ilk_anahtar
