# tests/conftest.py
"""
Session-scoped stubs for heavyweight dependencies.
Must run before any test module's top-level imports fire.
"""
import importlib.machinery
import os
import sys
import types
from unittest.mock import AsyncMock, MagicMock

# ── 1. LiteLLM startup validation bypass ─────────────────────────────────────
# .env önce yüklenir — gerçek key'ler varsa onlar kullanılır
from dotenv import load_dotenv
load_dotenv()

# .env'de yoksa fallback değerler
os.environ.setdefault("OPENAI_API_KEY", "NA")
os.environ.setdefault("TOGETHERAI_API_KEY", "test_key")
os.environ.setdefault("JWT_SECRET", "ci-test-secret-32-bytes-minimum!!")

# ── 1b. PyO3 modülü ön-yükleme ────────────────────────────────────────────────
# litellm → tokenizers (PyO3 C extension) ilk kez buradan yüklenir.
# Aksi halde patch.dict(sys.modules) bu modülleri bağlamdan temizleyebilir;
# ikinci import girişimi "may only be initialized once" hatasına yol açar.
try:
    import litellm  # noqa: F401
except Exception:
    pass  # Yüklenemezse testler zaten başka nedenle başarısız olur


# ── 2. crewai stub ────────────────────────────────────────────────────────────
def _stub_crewai():
    # Gerçek crewai kuruluysa önce import et — stub gereksiz olur
    if sys.modules.get("crewai") is None:
        try:
            import crewai  # noqa: F401
        except Exception:
            pass  # Kurulu değil → stub oluşturulacak

    real = sys.modules.get("crewai")
    if real is not None and getattr(real, "__spec__", None) is not None:
        return  # gercek crewai kurulu, dokunma

    stub = sys.modules.get("crewai") or types.ModuleType("crewai")
    for attr in ("Agent", "Crew", "Task", "LLM", "BaseTool"):
        if not hasattr(stub, attr):
            setattr(stub, attr, MagicMock)
    # Process needs .sequential attribute
    if not hasattr(stub, "Process"):
        process_mock = MagicMock()
        process_mock.sequential = "sequential"
        stub.Process = process_mock
    stub.__spec__ = importlib.machinery.ModuleSpec("crewai", None)
    sys.modules["crewai"] = stub
    for sub in ("crewai.agents", "crewai.tasks", "crewai.crews"):
        s = sys.modules.setdefault(sub, types.ModuleType(sub))
        s.__spec__ = importlib.machinery.ModuleSpec(sub, None)
    # crewai.tools — BaseTool must be importable from here
    tools_sub = sys.modules.get("crewai.tools") or types.ModuleType("crewai.tools")
    if not hasattr(tools_sub, "BaseTool"):
        tools_sub.BaseTool = MagicMock
    tools_sub.__spec__ = importlib.machinery.ModuleSpec("crewai.tools", None)
    sys.modules["crewai.tools"] = tools_sub


_stub_crewai()


# ── 3. arq stub ───────────────────────────────────────────────────────────────
def _stub_arq():
    if "arq" in sys.modules and hasattr(sys.modules["arq"], "create_pool"):
        return
    stub = types.ModuleType("arq")
    stub.create_pool = AsyncMock(return_value=AsyncMock())
    stub.cron = lambda *a, **kw: None
    stub.__spec__ = importlib.machinery.ModuleSpec("arq", None)
    sys.modules["arq"] = stub
    conn_stub = types.ModuleType("arq.connections")

    class _RedisSettings:
        def __init__(self, **kw):
            pass

    conn_stub.RedisSettings = _RedisSettings
    sys.modules["arq.connections"] = conn_stub


_stub_arq()


# ── 4a. psycopg2 stub — db.py modül düzeyinde import eder ────────────────────
def _stub_psycopg2():
    if "psycopg2" in sys.modules:
        return
    stub = types.ModuleType("psycopg2")
    stub.connect = MagicMock()
    stub.OperationalError = Exception
    stub.DatabaseError = Exception
    stub.InterfaceError = Exception
    stub.__spec__ = importlib.machinery.ModuleSpec("psycopg2", None)
    sys.modules["psycopg2"] = stub
    extras = types.ModuleType("psycopg2.extras")
    extras.__spec__ = importlib.machinery.ModuleSpec("psycopg2.extras", None)
    sys.modules["psycopg2.extras"] = extras
    pool_mod = types.ModuleType("psycopg2.pool")
    pool_mod.ThreadedConnectionPool = MagicMock
    pool_mod.__spec__ = importlib.machinery.ModuleSpec("psycopg2.pool", None)
    sys.modules["psycopg2.pool"] = pool_mod


_stub_psycopg2()


# ── 4. redis stub ─────────────────────────────────────────────────────────────
def _stub_redis():
    if "redis" in sys.modules and hasattr(sys.modules["redis"], "asyncio"):
        return
    stub = types.ModuleType("redis")
    stub.Redis = MagicMock
    stub.asyncio = types.ModuleType("redis.asyncio")
    # from_url is called WITHOUT await in app.py — return a MagicMock with aclose
    _async_redis_mock = MagicMock()
    _async_redis_mock.aclose = AsyncMock()
    stub.asyncio.from_url = MagicMock(return_value=_async_redis_mock)
    stub.__spec__ = importlib.machinery.ModuleSpec("redis", None)
    sys.modules["redis"] = stub
    sys.modules["redis.asyncio"] = stub.asyncio


_stub_redis()


# ── 5. sse_starlette stub ─────────────────────────────────────────────────────
if "sse_starlette" not in sys.modules:
    sys.modules["sse_starlette"] = MagicMock()
    sys.modules["sse_starlette.sse"] = MagicMock()


# ── 6. PostgreSQL mock — lifespan'de gercek socket acilmasini engeller ────────
import pytest


_SKIP_MESSAGES = (
    "credit balance is too low",          # Anthropic kredi bitti
    "non-serverless model",               # Together AI dedicated endpoint gerekli
    "dedicated endpoint",                 # Together AI dedicated endpoint
    "Invalid API key",                    # Together AI anahtar rotasyonlanmış/geçersiz
    "Credit limit exceeded",              # Together AI kredi bitti (APIError olarak gelir)
)


def _should_skip(exc_str: str) -> bool:
    return any(m in exc_str for m in _SKIP_MESSAGES)


@pytest.fixture(autouse=True, scope="session")
def _auto_skip_llm_errors():
    """
    Gerçek API çağrısı gerektiren testlerde geçici/yapısal hataları skip'e çevirir:
    - Anthropic 'credit balance is too low'  → kredi bitti
    - Together AI 'non-serverless model'     → dedicated endpoint gerekli
    Bu olmadan testler 3x retry yaparak token tüketip FAIL olur.
    """
    try:
        # BadRequestError: model erişilemiyor / kredi (Anthropic)
        # APIError: Together "Credit limit exceeded" bu sınıfla gelir
        from litellm.exceptions import APIError as _ApiErr
        from litellm.exceptions import BadRequestError as _BadReq
        import litellm as _litellm

        _orig_async = _litellm.acompletion
        _orig_sync = _litellm.completion

        async def _guarded_async(*args, **kwargs):
            try:
                return await _orig_async(*args, **kwargs)
            except (_BadReq, _ApiErr) as exc:
                if _should_skip(str(exc)):
                    pytest.skip(f"LLM API kullanılamıyor — test atlandı: {exc}")
                raise

        def _guarded_sync(*args, **kwargs):
            try:
                return _orig_sync(*args, **kwargs)
            except (_BadReq, _ApiErr) as exc:
                if _should_skip(str(exc)):
                    pytest.skip(f"LLM API kullanılamıyor — test atlandı: {exc}")
                raise

        _litellm.acompletion = _guarded_async
        _litellm.completion = _guarded_sync
        yield
        _litellm.acompletion = _orig_async
        _litellm.completion = _orig_sync
    except Exception:
        yield


@pytest.fixture(autouse=True, scope="session")
def _mock_postgres_pool():
    import db as _db_module

    original_init = _db_module.init_db
    original_pool = _db_module._pool

    mock_conn = MagicMock()
    mock_conn.cursor.return_value.__enter__ = lambda s: mock_conn.cursor.return_value
    mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
    mock_conn.cursor.return_value.fetchone = MagicMock(return_value=None)
    mock_conn.cursor.return_value.fetchall = MagicMock(return_value=[])
    mock_conn.cursor.return_value.execute = MagicMock()

    mock_pool = MagicMock()
    mock_pool.getconn.return_value = mock_conn
    mock_pool.putconn = MagicMock()

    _db_module._pool = mock_pool
    _db_module.init_db = MagicMock()

    yield

    _db_module.init_db = original_init
    _db_module._pool = original_pool
