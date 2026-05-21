"""tests/test_toplu_sorgu.py — E38 Toplu UYAP Evrak Sorgulama testleri."""
import asyncio
import json
import sys
import types
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

# arq ve crewai bu ortamda kurulu olmayabilir — stub ile bypass
def _stub_mod(name: str):
    m = types.ModuleType(name)
    sys.modules[name] = m
    return m

for _name in ("arq", "arq.connections", "crewai", "crewai.agents", "crewai.tasks", "crewai.crews"):
    if _name not in sys.modules:
        _stub_mod(_name)

_arq = sys.modules["arq"]
if not hasattr(_arq, "cron"):
    _arq.cron = lambda *a, **kw: None  # type: ignore

_arq_conn = sys.modules["arq.connections"]
if not hasattr(_arq_conn, "RedisSettings"):
    class _RedisSettings:
        def __init__(self, **kw): pass
    _arq_conn.RedisSettings = _RedisSettings  # type: ignore


@pytest.fixture
def client():
    mock_redis_async = AsyncMock()
    mock_redis_async.incr = AsyncMock(return_value=1)
    mock_redis_async.expire = AsyncMock(return_value=1)
    mock_redis_sync = MagicMock()
    mock_arq = AsyncMock()
    with patch("router.Router"), \
         patch("app.aioredis.from_url", return_value=mock_redis_async), \
         patch("app.sync_redis.Redis", return_value=mock_redis_sync), \
         patch("app.create_pool", new=AsyncMock(return_value=mock_arq)):
        from app import app
        from fastapi.testclient import TestClient
        with TestClient(app) as c:
            yield c


@pytest.fixture
def token():
    from auth import create_token
    return create_token("jussi")


# ── POST /api/ictihat/toplu ────────────────────────────────────────────────────

def test_toplu_basla_bos_liste(client, token):
    """Boş esas_numaralari listesi 400 döner."""
    res = client.post(
        "/api/ictihat/toplu",
        json={"esas_numaralari": []},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 400
    assert "En az bir" in res.json()["detail"]


def test_toplu_basla_limit_asimi(client, token):
    """50'den fazla esas numarası 400 döner."""
    numaralar = [f"2024/{i}" for i in range(51)]
    res = client.post(
        "/api/ictihat/toplu",
        json={"esas_numaralari": numaralar},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 400
    assert "50" in res.json()["detail"]


def test_toplu_basla_basarili(client, token):
    """Geçerli liste ile job_id döner ve ARQ kuyruğa yazar."""
    res = client.post(
        "/api/ictihat/toplu",
        json={"esas_numaralari": ["2024/1234", "2023/5678"], "daire": "9. Hukuk Dairesi"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert "job_id" in data
    assert data["toplam"] == 2
    assert data["durum"] == "isleniyor"


def test_toplu_basla_auth_olmadan(client):
    """Auth olmadan 401 döner."""
    res = client.post(
        "/api/ictihat/toplu",
        json={"esas_numaralari": ["2024/1"]},
    )
    assert res.status_code == 401


# ── GET /api/ictihat/toplu/{job_id} ───────────────────────────────────────────

def test_toplu_durum_404(client, token):
    """Olmayan job_id 404 döner."""
    from app import app as _app
    _app.state.redis.hgetall = AsyncMock(return_value={})
    res = client.get(
        "/api/ictihat/toplu/olmayan-id",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 404


def test_toplu_durum_tamamlandi(client, token):
    """Tamamlanmış job sonuçları doğru yapıda döner."""
    sonuclar = [
        {"esas_no": "2024/1234", "karar_no": "2024/5678", "daire": "9. Hukuk Dairesi",
         "karar_tarihi": "14.05.2024", "ozet": "Kıdem tazminatı özeti", "orijinal_link": "", "hata": ""},
    ]
    from app import app as _app
    # Redis hgetall mock'unu doğrudan state üzerinden ayarla
    mock_r = _app.state.redis
    mock_r.hgetall = AsyncMock(return_value={
        "durum": "tamamlandi",
        "toplam": "1",
        "tamamlanan": "1",
        "sonuclar": json.dumps(sonuclar, ensure_ascii=False),
        "hata": "",
        "kullanici": "jussi",
    })

    res = client.get(
        "/api/ictihat/toplu/test-job-id",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["durum"] == "tamamlandi"
    assert data["toplam"] == 1
    assert len(data["sonuclar"]) == 1
    assert data["sonuclar"][0]["esas_no"] == "2024/1234"


# ── GET /api/ictihat/toplu/{job_id}/csv ───────────────────────────────────────

def test_toplu_csv_isleniyor(client, token):
    """Henüz tamamlanmamış job için CSV 409 döner."""
    from app import app as _app
    mock_r = _app.state.redis_sync
    mock_r.hgetall = MagicMock(return_value={
        "durum": "isleniyor",
        "toplam": "2",
        "tamamlanan": "1",
        "sonuclar": "[]",
        "hata": "",
        "kullanici": "jussi",
    })
    res = client.get(
        "/api/ictihat/toplu/test-csv-id/csv",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 409


def test_toplu_csv_tamamlandi(client, token):
    """Tamamlanmış job CSV döner, BOM eklenir."""
    sonuclar = [
        {"esas_no": "2024/1", "karar_no": "2024/99", "daire": "9. Hukuk Dairesi",
         "karar_tarihi": "01.01.2024", "ozet": "test", "orijinal_link": "", "hata": ""},
    ]
    from app import app as _app
    mock_r = _app.state.redis_sync
    mock_r.hgetall = MagicMock(return_value={
        "durum": "tamamlandi",
        "toplam": "1",
        "tamamlanan": "1",
        "sonuclar": json.dumps(sonuclar, ensure_ascii=False),
        "hata": "",
        "kullanici": "jussi",
    })
    res = client.get(
        "/api/ictihat/toplu/test-csv-ok/csv",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    content = res.content.decode("utf-8-sig")
    assert "esas_no" in content
    assert "2024/1" in content


# ── process_toplu_sorgu (jobs.py) ─────────────────────────────────────────────

def test_process_toplu_sorgu_gecersiz_format():
    """Geçersiz format → hata alanı doldurulur, job tamamlanır."""
    import jobs

    mock_redis = AsyncMock()
    hset_calls: list = []

    async def kaydet(*args, **kwargs):
        hset_calls.append(kwargs.get("mapping", {}))

    mock_redis.hset.side_effect = kaydet
    mock_redis.rpush = AsyncMock()
    mock_redis.expire = AsyncMock()

    asyncio.run(jobs.process_toplu_sorgu(
        {"redis": mock_redis},
        job_id="test-123",
        esas_numaralari=["gecersiz", "sadece_metin"],
        daire=None,
    ))

    son_mapping = hset_calls[-1]
    assert son_mapping.get("durum") == "tamamlandi"
    sonuclar = json.loads(son_mapping.get("sonuclar", "[]"))
    assert len(sonuclar) == 2
    assert all(s["hata"] for s in sonuclar)


def test_process_toplu_sorgu_bulunamadi():
    """emsal_getir 0 sonuç döndürdüğünde hata alanı doldurulur."""
    import jobs

    mock_redis = AsyncMock()
    hset_calls: list = []

    async def kaydet(*args, **kwargs):
        hset_calls.append(kwargs.get("mapping", {}))

    mock_redis.hset.side_effect = kaydet
    mock_redis.rpush = AsyncMock()
    mock_redis.expire = AsyncMock()

    rapor_bos = {"ok": True, "kararlar": [], "hata": None, "kayit_sayisi": 0}

    with patch("moduller.ictihat_motoru.yargi_arama.emsal_getir", return_value=rapor_bos):
        asyncio.run(jobs.process_toplu_sorgu(
            {"redis": mock_redis},
            job_id="test-456",
            esas_numaralari=["2024/9999"],
            daire=None,
        ))

    son_mapping = hset_calls[-1]
    assert son_mapping.get("durum") == "tamamlandi"
    sonuclar = json.loads(son_mapping.get("sonuclar", "[]"))
    assert sonuclar[0]["hata"] != ""
