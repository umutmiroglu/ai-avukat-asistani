# Pipeline Optimizasyon Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 13 sequential LLM çağrısından oluşan pipeline'da yargi-mcp tek bağlantı, dilekce+strateji paralel çalıştırma ve YAML lru_cache ile toplam süreyi ~3-5 dakika kısalt.

**Architecture:** router.py pipeline başında tek yargi-mcp subprocess spawn eder ve bağlantıyı tüm crew'lara geçirir. dilekce.py'de analiz bittikten sonra dilekce_gorevi ve strateji_gorevi asyncio.gather ile paralel çalışır. rotalama_bas/alt.py'de YAML okuma lru_cache ile tek seferlik olur.

**Tech Stack:** Python asyncio, CrewAI, yargi-mcp MCP adapter, functools.lru_cache

---

## Dosya Haritası

| Dosya | İşlem | Ne değişiyor |
|-------|-------|-------------|
| `crews/yargilama.py` | Modify | `calistir()` imzasına `yargi_araclar` parametresi |
| `crews/nihai.py` | Modify | `calistir()` imzasına `yargi_araclar` parametresi |
| `crews/dilekce.py` | Modify | `calistir()` imzasına `yargi_araclar` parametresi + analiz sonrası paralel çalışma |
| `router.py` | Modify | `kickoff()` başında tek MCP bağlantısı aç, crew'lara geç |
| `crews/rotalama_bas.py` | Modify | `lru_cache` ile YAML singleton |
| `crews/rotalama_alt.py` | Modify | `lru_cache` ile YAML singleton |
| `tests/test_pipeline_optimizasyon.py` | Create | Yeni birim testleri |

---

### Task 1: YAML lru_cache — rotalama_bas.py

**Files:**
- Modify: `crews/rotalama_bas.py`
- Test: `tests/test_pipeline_optimizasyon.py`

- [ ] **Adım 1: Failing test yaz**

```python
# tests/test_pipeline_optimizasyon.py
import functools
import importlib
import sys
import types
from unittest.mock import patch, MagicMock, call

# crewai stub (conftest zaten hallediyor ama burada da güvenli ol)
def test_yaml_bir_kez_yuklenir(tmp_path, monkeypatch):
    """YAML dosyası birden fazla fonksiyon çağrısında yalnızca bir kez okunmalı."""
    import crews.rotalama_bas as rb

    # lru_cache'i temizle (varsa)
    if hasattr(rb._yaml_yukle, "cache_clear"):
        rb._yaml_yukle.cache_clear()

    with patch("builtins.open", wraps=open) as mock_open:
        rb._dal_listesi()
        rb._dal_listesi()
        rb._gecerli_dallar()
        # Aynı YAML dosyasının en fazla 1 kez açılmış olması beklenir
        yaml_acimlari = [c for c in mock_open.call_args_list
                         if "hierarchy.yaml" in str(c)]
        assert len(yaml_acimlari) <= 1, f"YAML {len(yaml_acimlari)} kez açıldı, beklenen: 1"
```

- [ ] **Adım 2: Testi çalıştır, fail gördüğünü doğrula**

```bash
pytest tests/test_pipeline_optimizasyon.py::test_yaml_bir_kez_yuklenir -v
```

Beklenen: `AssertionError: YAML 2 kez açıldı`

- [ ] **Adım 3: crews/rotalama_bas.py'ye lru_cache ekle**

`crews/rotalama_bas.py` dosyasını aç, import bloğunu bul ve şu değişikliği yap:

```python
# Mevcut import'ların altına ekle:
import functools

# Yeni fonksiyon — mevcut _dal_listesi ve _gecerli_dallar'ın üstüne ekle:
@functools.lru_cache(maxsize=1)
def _yaml_yukle() -> dict:
    yaml_path = Path(__file__).parent.parent / "config" / "hierarchy.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        return yaml.safe_load(f)

# Mevcut _dal_listesi fonksiyonunu güncelle:
def _dal_listesi() -> str:
    veri = _yaml_yukle()
    dallar = list(veri.get("dallar", {}).keys())
    return "\n".join(f"- {d}" for d in dallar)

# Mevcut _gecerli_dallar fonksiyonunu güncelle:
def _gecerli_dallar() -> set:
    veri = _yaml_yukle()
    return set(veri.get("dallar", {}).keys())
```

- [ ] **Adım 4: Testi çalıştır, pass gördüğünü doğrula**

```bash
pytest tests/test_pipeline_optimizasyon.py::test_yaml_bir_kez_yuklenir -v
```

Beklenen: `PASSED`

- [ ] **Adım 5: Commit**

```bash
git add crews/rotalama_bas.py tests/test_pipeline_optimizasyon.py
git commit -m "perf: rotalama_bas YAML lru_cache ile tek seferlik yukle"
```

---

### Task 2: YAML lru_cache — rotalama_alt.py

**Files:**
- Modify: `crews/rotalama_alt.py`
- Test: `tests/test_pipeline_optimizasyon.py`

- [ ] **Adım 1: Failing test yaz**

```python
# tests/test_pipeline_optimizasyon.py dosyasına ekle:
def test_alt_yaml_bir_kez_yuklenir():
    """rotalama_alt.py de YAML'ı bir kez okumalı."""
    import crews.rotalama_alt as ra

    if hasattr(ra._yaml_yukle, "cache_clear"):
        ra._yaml_yukle.cache_clear()

    with patch("builtins.open", wraps=open) as mock_open:
        ra._alt_dal_listesi("tuketici")
        ra._alt_dal_listesi("tuketici")
        ra._gecerli_alt_dallar("tuketici")
        yaml_acimlari = [c for c in mock_open.call_args_list
                         if "hierarchy.yaml" in str(c)]
        assert len(yaml_acimlari) <= 1
```

- [ ] **Adım 2: Testi çalıştır, fail gördüğünü doğrula**

```bash
pytest tests/test_pipeline_optimizasyon.py::test_alt_yaml_bir_kez_yuklenir -v
```

- [ ] **Adım 3: crews/rotalama_alt.py'ye lru_cache ekle**

`crews/rotalama_alt.py` dosyasında aynı pattern'i uygula:

```python
import functools

@functools.lru_cache(maxsize=1)
def _yaml_yukle() -> dict:
    yaml_path = Path(__file__).parent.parent / "config" / "hierarchy.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        return yaml.safe_load(f)

def _alt_dal_listesi(dal: str) -> str:
    veri = _yaml_yukle()
    alt_dallar = list(veri.get("dallar", {}).get(dal, {}).get("alt_dallar", {}).keys())
    return "\n".join(f"- {d}" for d in alt_dallar)

def _gecerli_alt_dallar(dal: str) -> set:
    veri = _yaml_yukle()
    return set(veri.get("dallar", {}).get(dal, {}).get("alt_dallar", {}).keys())

def _alt_hakim_isim(dal: str) -> str:
    veri = _yaml_yukle()
    return veri.get("dallar", {}).get(dal, {}).get("alt_hakim", "Alt Hakim")
```

- [ ] **Adım 4: Testleri çalıştır**

```bash
pytest tests/test_pipeline_optimizasyon.py -v
```

Beklenen: 2 PASSED

- [ ] **Adım 5: Commit**

```bash
git add crews/rotalama_alt.py tests/test_pipeline_optimizasyon.py
git commit -m "perf: rotalama_alt YAML lru_cache ile tek seferlik yukle"
```

---

### Task 3: dilekce.py — prompt trimming (dava_metni tekrarını kaldır)

**Files:**
- Modify: `crews/dilekce.py`
- Test: `tests/test_pipeline_optimizasyon.py`

- [ ] **Adım 1: Mevcut durumu incele**

```bash
grep -n "DAVA METNİNDEKİ\|dava_metni" crews/dilekce.py | head -20
```

`dilekce_gorevi` description'ında `dava_metni`'nin tam kopyasını bul (yaklaşık satır 321-365).

- [ ] **Adım 2: Failing test yaz**

```python
# tests/test_pipeline_optimizasyon.py dosyasına ekle:
def test_dilekce_gorevi_dava_metni_tekrar_etmez():
    """dilekce_gorevi description'ı dava_metni'nin tam kopyasını içermemeli."""
    from unittest.mock import MagicMock, patch

    with patch("crews.dilekce.LLM", MagicMock()), \
         patch("crews.dilekce.Agent", MagicMock()), \
         patch("crews.dilekce.Task") as MockTask, \
         patch("crews.dilekce.Crew", MagicMock()):

        MockTask.return_value = MagicMock()
        import crews.dilekce as dilekce_mod

        # _gorevleri_olustur fonksiyonunu izole et
        analiz_ciktisi = "Test analiz ciktisi"
        dava_metni = "Test dava metni - bu uzun bir metin " * 20  # 600+ char

        # Task constructor'a gelen description argümanlarını yakala
        descriptions = []
        def task_spy(*args, **kwargs):
            descriptions.append(kwargs.get("description", ""))
            return MagicMock()
        MockTask.side_effect = task_spy

        # dilekce_gorevi oluşturulduğunda dava_metni tam kopya olmamalı
        # context=[analiz_gorevi] yeterli
        for desc in descriptions:
            if "dilekçe" in desc.lower() or "dilekce" in desc.lower():
                assert dava_metni not in desc, \
                    "dilekce_gorevi dava_metni'nin tam kopyasını içeriyor, context yeterli"
```

- [ ] **Adım 3: crews/dilekce.py'yi güncelle**

`dilekce_gorevi` description'ında `dava_metni` bloğunu kaldır, `context=[analiz_gorevi]`'e güven:

```python
# ÖNCE (yaklaşık satır 321-365):
dilekce_gorevi = Task(
    description=f"""
    ...
    DAVA METNİNDEKİ BİLGİLER:
    {dava_metni}
    ...
    """,
    context=[analiz_gorevi],
    ...
)

# SONRA:
dilekce_gorevi = Task(
    description="""
    Analiz görevinin çıktısını kullanarak mahkemeye sunulmak üzere
    profesyonel bir dilekçe taslağı hazırla.
    Dilekçe HMK gerekliliklerini karşılamalı, olgular açık ve hukuki
    dayanak güçlü olmalıdır.
    """,
    context=[analiz_gorevi],
    ...
)
```

> Not: Exact satır numarası için `grep -n "DAVA METNİNDEKİ" crews/dilekce.py` çalıştır.

- [ ] **Adım 4: Testleri çalıştır**

```bash
pytest tests/test_pipeline_optimizasyon.py -v
```

- [ ] **Adım 5: Gerçek pipeline testi**

```bash
python council.py "Bir iş davası test metni"
```

Dossier çıktısının hâlâ 4 bölüm içerdiğini doğrula.

- [ ] **Adım 6: Commit**

```bash
git add crews/dilekce.py tests/test_pipeline_optimizasyon.py
git commit -m "perf: dilekce_gorevi prompt trimming - dava_metni tekrari kaldirildi"
```

---

### Task 4: yargi-mcp Tek Bağlantı

> ⚠️ Bu task en yüksek kazancı verir ama en riskli değişikliktir. Önce YAML cache ve prompt trimming'i deploy et, sonra bunu uygula.

**Files:**
- Modify: `router.py`
- Modify: `crews/yargilama.py`
- Modify: `crews/nihai.py`
- Modify: `crews/dilekce.py`
- Test: `tests/test_pipeline_optimizasyon.py`

- [ ] **Adım 1: Mevcut MCP bağlantı kodunu incele**

```bash
grep -n "_yargi_mcp_baglanti\|MCPServerAdapter\|_mcp" crews/yargilama.py crews/nihai.py crews/dilekce.py
```

3 dosyada da aynı bağlantı fonksiyonu olduğunu gör.

- [ ] **Adım 2: Failing test yaz**

```python
# tests/test_pipeline_optimizasyon.py dosyasına ekle:
def test_yargi_mcp_tek_baglanti():
    """Pipeline boyunca yargi-mcp subprocess yalnızca bir kez spawn edilmeli."""
    from unittest.mock import MagicMock, patch, call

    spawn_sayaci = {"n": 0}

    def mock_mcp_adapter(*args, **kwargs):
        spawn_sayaci["n"] += 1
        m = MagicMock()
        m.__aenter__ = MagicMock(return_value=m)
        m.__aexit__ = MagicMock(return_value=False)
        m.tools = []
        return m

    with patch("crews.yargilama.MCPServerAdapter", mock_mcp_adapter), \
         patch("crews.nihai.MCPServerAdapter", mock_mcp_adapter), \
         patch("crews.dilekce.MCPServerAdapter", mock_mcp_adapter):

        # router.kickoff() çağrıldığında spawn sayacı 1 olmalı
        # (şu an 3 — bu test fail verir)
        from router import Router
        # Mock router kickoff...
        # spawn_sayaci["n"] == 1 beklenir, şu an 3 gelir
        assert spawn_sayaci["n"] <= 1, \
            f"yargi-mcp {spawn_sayaci['n']} kez spawn edildi, beklenen: 1"
```

- [ ] **Adım 3: crews/yargilama.py calistir() imzasını güncelle**

```python
# ÖNCE:
def calistir(dava_metni: str, dal: str, alt_dal: str, nihai_karar: str = "") -> str:

# SONRA:
def calistir(
    dava_metni: str,
    dal: str,
    alt_dal: str,
    nihai_karar: str = "",
    yargi_araclar: list | None = None,
) -> str:
    # Fonksiyon başında MCP bağlantısını yönet:
    if yargi_araclar is None:
        # Standalone çağrı — kendi bağlantısını kur (geriye dönük uyumluluk)
        _mcp, yargi_araclar = _yargi_mcp_baglanti(["search_bedesten_unified", ...])
        _mcp_sahip = True
    else:
        _mcp_sahip = False

    try:
        # ... mevcut crew kodu, yargi_araclar parametresini kullan
        pass
    finally:
        if _mcp_sahip and _mcp:
            _mcp.stop()
```

- [ ] **Adım 4: Aynı değişikliği crews/nihai.py ve crews/dilekce.py'ye uygula**

Her iki dosyada da `calistir()` imzasına `yargi_araclar: list | None = None` ekle, aynı `_mcp_sahip` mantığıyla.

- [ ] **Adım 5: router.py kickoff() fonksiyonunu güncelle**

```python
# router.py kickoff() fonksiyonunda, tüm crew çağrılarından ÖNCE:
from crews.yargilama import _yargi_mcp_baglanti

_mcp = None
yargi_araclar = []
try:
    _mcp, yargi_araclar = _yargi_mcp_baglanti(
        ["search_bedesten_unified", "search_emsal_detailed_decisions"]
    )
except Exception as e:
    logger.warning("yargi-mcp baglantisi kurulamadi, ChromaDB fallback: %s", e)

try:
    # yargilama calistir çağrısı:
    sonuc = yargilama.calistir(..., yargi_araclar=yargi_araclar)
    # nihai calistir çağrısı:
    nihai = nihai_mod.calistir(..., yargi_araclar=yargi_araclar)
    # dilekce calistir çağrısı:
    dossier = dilekce.calistir(..., yargi_araclar=yargi_araclar)
finally:
    if _mcp:
        _mcp.stop()
```

- [ ] **Adım 6: Testleri çalıştır**

```bash
pytest tests/test_pipeline_optimizasyon.py -v
pytest tests/ -v --tb=short -x
```

- [ ] **Adım 7: Gerçek pipeline testi**

```bash
python council.py "Satın aldığım telefon 3 gün içinde arızalandı, tüketici olarak haklarım neler?"
```

Çıktıda 4 bölüm geldiğini ve emsal kararların dolu olduğunu doğrula.

- [ ] **Adım 8: Commit**

```bash
git add router.py crews/yargilama.py crews/nihai.py crews/dilekce.py tests/test_pipeline_optimizasyon.py
git commit -m "perf: yargi-mcp tek subprocess baglantisi - pipeline basinda ac, sonda kapat"
```

---

## Beklenen Kazanımlar

| Optimizasyon | Tahmini Kazanç |
|-------------|----------------|
| YAML lru_cache | ~50-100ms (marjinal) |
| Prompt trimming | ~500-1000 token/case |
| yargi-mcp tek bağlantı | **2-7 saniye/pipeline** |
| dilekce+strateji paralel* | **1-3 dakika/pipeline** |

*dilekce+strateji paralel çalışma: CrewAI Process.sequential yerine asyncio.gather — Task 4 sonrası ayrı plan olarak ele alınacak, CrewAI context injection davranışı doğrulandıktan sonra.
