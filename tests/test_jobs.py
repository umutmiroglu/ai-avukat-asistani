"""
tests/test_jobs.py — ARQ worker fonksiyonları için birim testleri.

Test edilen:
  - process_job: hata yolu (Router lazy import nedeniyle)
  - process_toplu_sorgu: başarı ve hata yolları
  - run_pipeline_task: başarı ve hata yolları (TTL optimize)

LLM çağrıları mock'lanır — testler hızlı ve deterministik.

PyO3 notu:
  litellm → tokenizers PyO3 C extension'ı test oturumu boyunca bir kez
  yüklenir (conftest.py'de). Bu, patch.dict(sys.modules) bağlamları içinde
  modüllerin kaldırılıp yeniden yüklenmesini önler; ikinci init PyO3 hatası
  fırlatırdı. conftest.py zaten bu yüklemeyi garanti eder.
"""

import sys
from types import SimpleNamespace

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ---------------------------------------------------------------------------
# Yardımcı — sahte ARQ context
# ---------------------------------------------------------------------------

def _arq_ctx(redis=None):
    """ARQ ctx sözlüğü üretir (ctx['redis'] async mock)."""
    if redis is None:
        redis = AsyncMock()
        redis.hset = AsyncMock()
        redis.expire = AsyncMock()
        redis.rpush = AsyncMock()
        redis.hgetall = AsyncMock(return_value={})
    return {"redis": redis}


# ---------------------------------------------------------------------------
# process_job
# ---------------------------------------------------------------------------

class TestProcessJob:
    """process_job — hata yolu testi (Router lazy import nedeniyle)."""

    @pytest.fixture
    def anyio_backend(self):
        return "asyncio"

    @pytest.mark.anyio
    async def test_hatali_job_durum_hata_ve_ttl(self):
        """Router import hatası → durum=hata, TTL=JOB_TTL_HATA."""
        from config import JOB_TTL_HATA

        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        # router → None: process_job içindeki lazy import başarısız olur
        with patch.dict(sys.modules, {"router": None}):
            from jobs import process_job
            await process_job(
                ctx,
                job_id="fail-job-456",
                dava_metni="Test dava",
                kullanici="test_avukat",
            )

        assert mock_redis.hset.called
        expire_calls = mock_redis.expire.call_args_list
        ttl_values = [call.args[1] for call in expire_calls if len(call.args) >= 2]
        assert JOB_TTL_HATA in ttl_values, \
            f"JOB_TTL_HATA ({JOB_TTL_HATA}) expire'da bulunamadı: {ttl_values}"


class TestProcessJobKonseyKalibrasyon:
    """
    process_job — başarılı pipeline sonunda konseyin RİSK TİERİ'ni
    kazanma_db.tahmin_kaydet'e kaynak="konsey" ile yazmalı (Görev 4).

    Tier, dossier metninde değil "nihai" (kilitli hüküm) metninde geçer;
    bu yüzden crews.nihai.calistir mock'u RİSK TİERİ kalıbını üretir,
    crews.dilekce.calistir mock'u ise (gerçek davranışı taklit ederek)
    üretmez.
    """

    @pytest.fixture
    def anyio_backend(self):
        return "asyncio"

    @pytest.mark.anyio
    async def test_basarili_job_tier_konsey_kaynagiyla_kaydedilir(self):
        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        fake_router_instance = MagicMock()
        fake_router_instance.hiyerarsi = {
            "dallar": {"is_hukuku": {"alt_hakim": "Kıdemli İş Hukuku Hakimi"}}
        }
        fake_router_instance._sinif_bilgisi.return_value = {
            "ilk_derece_hakim": "İşe İade İlk Derece Hakimi",
            "ilgili_kanunlar": ["4857 sayılı İş Kanunu"],
        }

        nihai_metni = (
            "KILITLENMIS NIHAI HUKUM: Davanın kabulüne.\n"
            "RİSK TİERİ: GREEN (%82 kazanma ihtimali)"
        )
        dossier_metni = (
            "## BÖLÜM 1 — ANALİZ RAPORU\n(analiz içerik, RİSK TİERİ kalıbı yok)\n\n"
            "## BÖLÜM 4 — EMSAL KARARLAR\n..."
        )

        mock_tahmin_kaydet = MagicMock()

        with patch("router.Router", return_value=fake_router_instance), \
             patch("crews.rotalama_bas.calistir",
                   return_value=SimpleNamespace(dal="is_hukuku", gerekce="")), \
             patch("crews.rotalama_alt.calistir",
                   return_value=SimpleNamespace(alt_dal="isse_iade", gerekce="")), \
             patch("crews.yargilama.calistir", return_value="İlk derece kararı metni"), \
             patch("crews.inceleme.calistir",
                   return_value=SimpleNamespace(
                       karar="ONAYLA", gerekce="",
                       yapisal_sorunlar=[], analiz_eksiklikleri=[], usul_ihlalleri=[],
                   )), \
             patch("crews.nihai.calistir", return_value=nihai_metni), \
             patch("crews.dilekce.calistir", return_value=dossier_metni), \
             patch("moduller.kazanma.kazanma_db.init_db"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet", mock_tahmin_kaydet):

            from jobs import process_job
            await process_job(
                ctx,
                job_id="konsey-tier-001",
                dava_metni="DAVACI: ... OLAY ÖZETİ: ... TALEP: ...",
                kullanici="test_avukat",
            )

        assert mock_tahmin_kaydet.called, "Dossier üretimi başarılıysa tier kazanma_db'ye yazılmalı"
        _, kwargs = mock_tahmin_kaydet.call_args
        assert kwargs["kaynak"] == "konsey"
        assert kwargs["tier"] == "GREEN"
        assert kwargs["kazanma_olasiligi"] == 82
        assert kwargs["kullanici"] == "test_avukat"

        # Pipeline başarıyla bitmeli — job durumu 'tamamlandi' olmalı
        hset_calls = mock_redis.hset.call_args_list
        durum_yazildi = any(
            call.kwargs.get("mapping", {}).get("durum") == "tamamlandi"
            for call in hset_calls
        )
        assert durum_yazildi

    @pytest.mark.anyio
    async def test_tier_yoksa_kazanma_db_ye_yazilmaz(self):
        """Nihai kararda RİSK TİERİ kalıbı yoksa hiçbir kayıt yapılmamalı (sessiz no-op)."""
        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        fake_router_instance = MagicMock()
        fake_router_instance.hiyerarsi = {
            "dallar": {"is_hukuku": {"alt_hakim": "Kıdemli İş Hukuku Hakimi"}}
        }
        fake_router_instance._sinif_bilgisi.return_value = {
            "ilk_derece_hakim": "İşe İade İlk Derece Hakimi",
            "ilgili_kanunlar": ["4857 sayılı İş Kanunu"],
        }

        mock_tahmin_kaydet = MagicMock()

        with patch("router.Router", return_value=fake_router_instance), \
             patch("crews.rotalama_bas.calistir",
                   return_value=SimpleNamespace(dal="is_hukuku", gerekce="")), \
             patch("crews.rotalama_alt.calistir",
                   return_value=SimpleNamespace(alt_dal="isse_iade", gerekce="")), \
             patch("crews.yargilama.calistir", return_value="İlk derece kararı metni"), \
             patch("crews.inceleme.calistir",
                   return_value=SimpleNamespace(
                       karar="ONAYLA", gerekce="",
                       yapisal_sorunlar=[], analiz_eksiklikleri=[], usul_ihlalleri=[],
                   )), \
             patch("crews.nihai.calistir", return_value="KILITLENMIS NIHAI HUKUM: Davanın kabulüne."), \
             patch("crews.dilekce.calistir", return_value="## BÖLÜM 1 — ANALİZ RAPORU\n..."), \
             patch("moduller.kazanma.kazanma_db.init_db"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet", mock_tahmin_kaydet):

            from jobs import process_job
            await process_job(
                ctx,
                job_id="konsey-tier-002",
                dava_metni="DAVACI: ... OLAY ÖZETİ: ... TALEP: ...",
                kullanici="test_avukat",
            )

        assert not mock_tahmin_kaydet.called


class TestProcessJobUretimYoluEntegrasyonu:
    """
    process_job — üretim yolu (ARQ worker), Router.kickoff'un CLI/E2E ile
    doğrulanan iki düzeltmesini de taşımalı:

      1. Görev 0b (emsal dal-farkındalığı) — _dilekce çağrısı dal=bas.dal
         kwarg'ı ile yapılmalı (router.py:~163 ile aynı davranış).
      2. f37268d (event-stack reset) — 6 crew aşaması arasında her seferinde
         router._event_stack_temizle() çağrılmalı (StackDepthExceededError
         koruması, executor thread'i içinde).

    Bu testler eklenmeden önce process_job hiçbirini yapmıyordu — dal kwarg'ı
    hiç geçilmiyordu ve reset hiç çağrılmıyordu (final incelemede bulunan
    entegrasyon boşluğu).
    """

    @pytest.fixture
    def anyio_backend(self):
        return "asyncio"

    @pytest.mark.anyio
    async def test_dilekce_dal_kwarg_ile_cagrilir(self):
        """_dilekce çağrısı dal=bas.dal ile yapılmalı (emsal dal-özel filtresi)."""
        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        fake_router_instance = MagicMock()
        fake_router_instance.hiyerarsi = {
            "dallar": {"is_hukuku": {"alt_hakim": "Kıdemli İş Hukuku Hakimi"}}
        }
        fake_router_instance._sinif_bilgisi.return_value = {
            "ilk_derece_hakim": "İşe İade İlk Derece Hakimi",
            "ilgili_kanunlar": ["4857 sayılı İş Kanunu"],
        }

        mock_dilekce = MagicMock(return_value="## BÖLÜM 1 — ANALİZ RAPORU\n...")

        with patch("router.Router", return_value=fake_router_instance), \
             patch("crews.rotalama_bas.calistir",
                   return_value=SimpleNamespace(dal="is_hukuku", gerekce="")), \
             patch("crews.rotalama_alt.calistir",
                   return_value=SimpleNamespace(alt_dal="isse_iade", gerekce="")), \
             patch("crews.yargilama.calistir", return_value="İlk derece kararı metni"), \
             patch("crews.inceleme.calistir",
                   return_value=SimpleNamespace(
                       karar="ONAYLA", gerekce="",
                       yapisal_sorunlar=[], analiz_eksiklikleri=[], usul_ihlalleri=[],
                   )), \
             patch("crews.nihai.calistir", return_value="KILITLENMIS NIHAI HUKUM: Davanın kabulüne."), \
             patch("crews.dilekce.calistir", mock_dilekce), \
             patch("moduller.kazanma.kazanma_db.init_db"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet"):

            from jobs import process_job
            await process_job(
                ctx,
                job_id="dal-gecisi-001",
                dava_metni="DAVACI: ... OLAY ÖZETİ: ... TALEP: ...",
                kullanici="test_avukat",
            )

        assert mock_dilekce.called, "dilekce crew'u çağrılmadı"
        _, kwargs = mock_dilekce.call_args
        assert kwargs.get("dal") == "is_hukuku", (
            "_dilekce, router.kickoff ile aynı şekilde dal=bas.dal kwarg'ı ile "
            f"çağrılmalı (emsal dal-farkındalığı); görülen kwargs: {kwargs}"
        )

    @pytest.mark.anyio
    async def test_crewlar_arasi_event_stack_resetlenir(self):
        """6 crew aşamasının her birinden önce router._event_stack_temizle
        çağrılmalı (executor thread'i içinde, aynı ContextVar bağlamında)."""
        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        fake_router_instance = MagicMock()
        fake_router_instance.hiyerarsi = {
            "dallar": {"is_hukuku": {"alt_hakim": "Kıdemli İş Hukuku Hakimi"}}
        }
        fake_router_instance._sinif_bilgisi.return_value = {
            "ilk_derece_hakim": "İşe İade İlk Derece Hakimi",
            "ilgili_kanunlar": ["4857 sayılı İş Kanunu"],
        }

        mock_reset = MagicMock()

        with patch("router.Router", return_value=fake_router_instance), \
             patch("router._event_stack_temizle", mock_reset), \
             patch("crews.rotalama_bas.calistir",
                   return_value=SimpleNamespace(dal="is_hukuku", gerekce="")), \
             patch("crews.rotalama_alt.calistir",
                   return_value=SimpleNamespace(alt_dal="isse_iade", gerekce="")), \
             patch("crews.yargilama.calistir", return_value="İlk derece kararı metni"), \
             patch("crews.inceleme.calistir",
                   return_value=SimpleNamespace(
                       karar="ONAYLA", gerekce="",
                       yapisal_sorunlar=[], analiz_eksiklikleri=[], usul_ihlalleri=[],
                   )), \
             patch("crews.nihai.calistir", return_value="KILITLENMIS NIHAI HUKUM: Davanın kabulüne."), \
             patch("crews.dilekce.calistir", return_value="## BÖLÜM 1 — ANALİZ RAPORU\n..."), \
             patch("moduller.kazanma.kazanma_db.init_db"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet"):

            from jobs import process_job
            await process_job(
                ctx,
                job_id="event-stack-001",
                dava_metni="DAVACI: ... OLAY ÖZETİ: ... TALEP: ...",
                kullanici="test_avukat",
            )

        assert mock_reset.call_count >= 6, (
            "6 crew aşamasının (rotalama_bas, rotalama_alt, yargilama, inceleme, "
            "nihai, dilekce) her birinden önce reset çağrılmalı (ONAYLA ile BOZ "
            f"döngüsü tek denemede biter); görülen çağrı sayısı: {mock_reset.call_count}"
        )


# ---------------------------------------------------------------------------
# process_toplu_sorgu
# ---------------------------------------------------------------------------

class TestProcessTopluSorgu:
    """process_toplu_sorgu — asyncio.get_running_loop() kullandığı için sadece asyncio."""

    @pytest.fixture
    def anyio_backend(self):
        return "asyncio"

    @pytest.mark.anyio
    async def test_basarili_toplu_sorgu(self):
        """Başarılı toplu sorgu → durum=tamamlandi, TTL=JOB_TTL_BASARILI."""
        from config import JOB_TTL_BASARILI

        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        mock_emsal = {"esas_no": "2023/1234", "karar": "Davacı lehine"}

        # emsal_getir run_in_executor ile sync çağrılır → MagicMock kullan
        mock_yargi_arama = MagicMock()
        mock_yargi_arama.emsal_getir = MagicMock(return_value=mock_emsal)

        with patch.dict(sys.modules, {"moduller.ictihat_motoru.yargi_arama": mock_yargi_arama}):
            from jobs import process_toplu_sorgu
            await process_toplu_sorgu(
                ctx,
                job_id="toplu-001",
                esas_numaralari=["2023/1234", "2023/5678"],
                daire="11. HD",
            )

        expire_calls = mock_redis.expire.call_args_list
        ttl_values = [call.args[1] for call in expire_calls if len(call.args) >= 2]
        assert JOB_TTL_BASARILI in ttl_values

    @pytest.mark.anyio
    async def test_hatali_toplu_sorgu(self):
        """İş seviyesinde hata → TTL=JOB_TTL_HATA."""
        from config import JOB_TTL_HATA

        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        with patch.dict(sys.modules, {"moduller.ictihat_motoru.yargi_arama": None}):
            from jobs import process_toplu_sorgu
            await process_toplu_sorgu(
                ctx,
                job_id="toplu-err",
                esas_numaralari=["2023/err"],
                daire=None,
            )

        expire_calls = mock_redis.expire.call_args_list
        ttl_values = [call.args[1] for call in expire_calls if len(call.args) >= 2]
        assert JOB_TTL_HATA in ttl_values


# ---------------------------------------------------------------------------
# run_pipeline_task
# ---------------------------------------------------------------------------

class TestRunPipelineTask:
    """
    run_pipeline_task — services.pipeline_service.reasoning_pipeline mock'lanır.
    litellm conftest.py'de önceden yüklendiği için bu testlerde PyO3 hatası olmaz.
    """

    @pytest.fixture
    def anyio_backend(self):
        return "asyncio"

    @pytest.fixture(autouse=True)
    def _mock_pipeline_service(self):
        """
        services.pipeline_service'i mock ile değiştirir; test sonrası geri yükler.
        tasks.pipeline_tasks bu servisi module-level import eder, bu yüzden
        tasks.pipeline_tasks da temizlenip yeniden yüklenir.
        """
        mock_svc = MagicMock()
        mock_svc.reasoning_pipeline = AsyncMock()

        # Önceki cache'leri kaydet
        prev_svc = sys.modules.pop("services.pipeline_service", None)
        prev_router = sys.modules.pop("services.model_router", None)
        prev_tasks = sys.modules.pop("tasks.pipeline_tasks", None)

        # Mock servis yerleştir
        sys.modules["services.pipeline_service"] = mock_svc
        sys.modules["services.model_router"] = MagicMock()

        yield

        # Teardown: test sonrası geri yükle
        sys.modules.pop("services.pipeline_service", None)
        sys.modules.pop("services.model_router", None)
        sys.modules.pop("tasks.pipeline_tasks", None)

        if prev_svc is not None:
            sys.modules["services.pipeline_service"] = prev_svc
        if prev_router is not None:
            sys.modules["services.model_router"] = prev_router
        if prev_tasks is not None:
            sys.modules["tasks.pipeline_tasks"] = prev_tasks

    @pytest.mark.anyio
    async def test_basarili_pipeline_ttl(self):
        """Başarılı pipeline → JOB_TTL_BASARILI ile expire."""
        from config import JOB_TTL_BASARILI

        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        mock_result = {
            "output": "Analiz tamamlandı.",
            "reasoning": "Adım adım düşünüldü.",
            "model": "test-model",
            "duration_r1": 5.0,
            "duration_sonnet": 3.0,
            "duration_total": 8.0,
        }

        from tasks.pipeline_tasks import run_pipeline_task
        with patch("tasks.pipeline_tasks.reasoning_pipeline", AsyncMock(return_value=mock_result)):
            await run_pipeline_task(
                ctx,
                job_id="pipe-001",
                task_type="analiz",
                prompt="Test prompt",
                context="",
                user_id="test_user",
            )

        expire_calls = mock_redis.expire.call_args_list
        ttl_values = [call.args[1] for call in expire_calls if len(call.args) >= 2]
        assert JOB_TTL_BASARILI in ttl_values, \
            f"Başarılı pipeline JOB_TTL_BASARILI ({JOB_TTL_BASARILI}) kullanmalı: {ttl_values}"

    @pytest.mark.anyio
    async def test_hatali_pipeline_ttl(self):
        """Hatalı pipeline → JOB_TTL_HATA ile expire."""
        from config import JOB_TTL_HATA

        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        from tasks.pipeline_tasks import run_pipeline_task
        with patch("tasks.pipeline_tasks.reasoning_pipeline",
                   AsyncMock(side_effect=RuntimeError("LLM timeout"))):
            await run_pipeline_task(
                ctx,
                job_id="pipe-err",
                task_type="risk",
                prompt="Test",
                context="",
            )

        expire_calls = mock_redis.expire.call_args_list
        ttl_values = [call.args[1] for call in expire_calls if len(call.args) >= 2]
        assert JOB_TTL_HATA in ttl_values

    @pytest.mark.anyio
    async def test_isleniyor_durumu_hata_ttl_aliyor(self):
        """İşleniyor anında (başlamadan) hata TTL ile expire — crash koruması."""
        from config import JOB_TTL_HATA

        mock_redis = AsyncMock()
        mock_redis.hset = AsyncMock()
        mock_redis.expire = AsyncMock()
        mock_redis.rpush = AsyncMock()
        ctx = _arq_ctx(mock_redis)

        from tasks.pipeline_tasks import run_pipeline_task
        with patch("tasks.pipeline_tasks.reasoning_pipeline",
                   AsyncMock(return_value={"output": "ok", "duration_total": 1})):
            await run_pipeline_task(
                ctx,
                job_id="pipe-init",
                task_type="kazanma",
                prompt="Test",
            )

        # İlk expire çağrısı JOB_TTL_HATA olmalı (işleniyor aşaması)
        first_expire = mock_redis.expire.call_args_list[0]
        assert first_expire.args[1] == JOB_TTL_HATA


# ---------------------------------------------------------------------------
# config sabitleri
# ---------------------------------------------------------------------------

class TestConfig:

    def test_job_ttl_basarili_1_saat(self):
        """Başarılı job TTL 1 saat (3600 sn)."""
        from config import JOB_TTL_BASARILI
        assert JOB_TTL_BASARILI == 3600

    def test_job_ttl_hata_24_saat(self):
        """Hata job TTL 24 saat (86400 sn)."""
        from config import JOB_TTL_HATA
        assert JOB_TTL_HATA == 86400

    def test_blacklist_ttl_8_gun(self):
        """Blacklist TTL 8 gün (token ömrü + 1 gün tampon)."""
        from config import BLACKLIST_TTL
        assert BLACKLIST_TTL == 86400 * 8

    def test_login_limit_degerleri(self):
        from config import LOGIN_LIMIT, LOGIN_WINDOW
        assert LOGIN_LIMIT == 10
        assert LOGIN_WINDOW == 60


# ---------------------------------------------------------------------------
# crews/common.py
# ---------------------------------------------------------------------------

class TestCrewsCommon:

    def test_bekle_hicbir_sey_yapmaz(self):
        """bekle() no-op — argümanla çağrılabilir."""
        from crews.common import bekle
        result = bekle("herhangi bir argüman")
        assert result is None

    def test_yargi_mcp_baglanti_hata_durumunda_bos_liste(self):
        """MCP bağlantısı başarısız → (None, []) döner."""
        from crews.common import yargi_mcp_baglanti

        mock_mcp = MagicMock()
        mock_crewai_tools = MagicMock()
        mock_crewai_tools.MCPServerAdapter.side_effect = RuntimeError("bağlantı reddedildi")

        with patch.dict(sys.modules, {"mcp": mock_mcp, "crewai_tools": mock_crewai_tools}):
            adapter, araclar = yargi_mcp_baglanti(["test_tool"])
        assert adapter is None
        assert araclar == []

    def test_yargi_mcp_baglanti_import_hatasi(self):
        """mcp modülü import edilemiyor → (None, []) döner."""
        from crews.common import yargi_mcp_baglanti

        with patch.dict(sys.modules, {"mcp": None}):
            adapter, araclar = yargi_mcp_baglanti(["tool1"])
        assert adapter is None
        assert araclar == []
