# Claude Prompt Caching — Crew Sistem Prompt Maliyet/Gecikme Optimizasyonu

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Citations API veya Extended Thinking için Claude'a geçen crew'larda (`nihai.py`, `dilekce.py` emsal bölümü) her LLM çağrısında tekrar eden uzun sistem prompt içeriklerini `cache_control: {"type": "ephemeral"}` ile cache'le; hit başına %90 maliyet ve %85 gecikme azalt.

**Architecture:** Sadece Claude'a geçirilmiş crew'larda geçerli — Together AI/LiteLLM prompt caching'i desteklemez. Şu an Citations API planından `_emsal_citations_api()` ve Extended Thinking planından `llm_nihai` bu scope'ta. Cache kontrolü Anthropic SDK çağrısının `messages` listesindeki ilgili `content` bloğuna `cache_control` alanı eklenerek yapılır; CrewAI agent tanımı değişmez.

**Tech Stack:** Python 3.11, `anthropic>=0.37.1`, Anthropic Prompt Caching (ephemeral TTL: 5 dk)

---

## Dosya Haritası

| Dosya | İşlem |
|-------|-------|
| `crews/dilekce.py` | Modify — `_emsal_citations_api()` içindeki document block'a cache_control |
| `tests/test_dilekce.py` | Modify — cache_control alanının varlığını doğrula |

> `nihai.py` için caching: CrewAI LLM sınıfı üzerinden `cache_control` enjekte etmek LiteLLM proxy'si nedeniyle kırılgandır. `nihai.py` caching'i bu plandan **dışarıda** bırakıldı — SDK doğrudan çağrısına geçilirse o zaman eklenir.

---

## Task 1: `_emsal_citations_api()` document block'una cache_control ekle

**Files:**
- Modify: `crews/dilekce.py` — `_emsal_citations_api()` içinde `"type": "document"` bloğu

**Ön koşul:** Citations API planı (`2026-05-18-claude-citations-api.md`) tamamlanmış olmalı.

- [ ] **Adım 1: Mevcut document block'u bul**

```bash
grep -n "cache_control\|\"document\"" /Users/asliozdemir/ai-avukat-asistani/crews/dilekce.py
```

- [ ] **Adım 2: Başarısız test yaz**

`tests/test_dilekce.py` dosyasına ekle:

```python
def test_emsal_citations_api_cache_control_var(monkeypatch):
    """Citations API çağrısındaki document block'ta cache_control bulunmalı."""
    from crews.dilekce import _emsal_citations_api

    yakalanan_kwargs = {}

    class MockMessages:
        def create(self, **kwargs):
            yakalanan_kwargs.update(kwargs)
            class R:
                content = []
            return R()

    class MockClient:
        messages = MockMessages()

    monkeypatch.setattr("crews.dilekce._anthropic_client", MockClient())
    _emsal_citations_api("test dava", "test emsal")

    # document block'u bul
    mesajlar = yakalanan_kwargs.get("messages", [])
    assert mesajlar, "messages parametresi gönderilmemiş"
    icerik = mesajlar[0]["content"]
    doc_bloklar = [b for b in icerik if isinstance(b, dict) and b.get("type") == "document"]
    assert doc_bloklar, "document bloğu bulunamadı"
    assert "cache_control" in doc_bloklar[0], "cache_control alanı eksik"
    assert doc_bloklar[0]["cache_control"] == {"type": "ephemeral"}
```

- [ ] **Adım 3: Test başarısız olduğunu doğrula**

```bash
python3 -m pytest tests/test_dilekce.py::test_emsal_citations_api_cache_control_var -v 2>&1 | tail -10
```
Beklenen: `AssertionError: cache_control alanı eksik`

- [ ] **Adım 4: `_emsal_citations_api()` içindeki document bloğuna `cache_control` ekle**

`crews/dilekce.py`'deki `_emsal_citations_api()` fonksiyonunda şu değişikliği yap:

```python
# Eski:
                        {
                            "type": "document",
                            "source": {
                                "type": "text",
                                "media_type": "text/plain",
                                "data": emsal_ham,
                            },
                            "title": "Yargıtay Emsal Karar",
                            "citations": {"enabled": True},
                        },

# Yeni:
                        {
                            "type": "document",
                            "source": {
                                "type": "text",
                                "media_type": "text/plain",
                                "data": emsal_ham,
                            },
                            "title": "Yargıtay Emsal Karar",
                            "citations": {"enabled": True},
                            "cache_control": {"type": "ephemeral"},
                        },
```

- [ ] **Adım 5: Test geçiyor mu doğrula**

```bash
python3 -m pytest tests/test_dilekce.py -v 2>&1 | tail -15
```
Beklenen: tümü `PASSED`.

- [ ] **Adım 6: Syntax doğrula**

```bash
python3 -c "import ast; ast.parse(open('crews/dilekce.py').read()); print('syntax OK')"
```

- [ ] **Adım 7: Commit**

```bash
git add crews/dilekce.py tests/test_dilekce.py
git commit -m "perf(dilekce): emsal document block'a cache_control eklendi — Citations API hit başına %90 maliyet azalt"
```

---

## Task 2: Caching etkinliğini doğrulamak için log satırı ekle

**Files:**
- Modify: `crews/dilekce.py` — `_emsal_citations_api()` içinde response logging

- [ ] **Adım 1: Anthropic yanıt usage nesnesine cache hit kontrolü ekle**

`_emsal_citations_api()` içinde `yanit = client.messages.create(...)` satırından sonra şunu ekle:

```python
        # Prompt caching etkinliği logu
        usage = getattr(yanit, "usage", None)
        if usage:
            cache_hit = getattr(usage, "cache_read_input_tokens", 0) or 0
            cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
            import logging as _log
            _log.getLogger(__name__).info(
                "Citations API usage — cache_hit=%d cache_write=%d input=%d output=%d",
                cache_hit,
                cache_write,
                getattr(usage, "input_tokens", 0),
                getattr(usage, "output_tokens", 0),
            )
```

- [ ] **Adım 2: Syntax doğrula**

```bash
python3 -c "import ast; ast.parse(open('crews/dilekce.py').read()); print('syntax OK')"
```

- [ ] **Adım 3: Testlerin hâlâ geçtiğini doğrula**

```bash
python3 -m pytest tests/test_dilekce.py -v 2>&1 | tail -10
```
Beklenen: tümü `PASSED`.

- [ ] **Adım 4: Commit**

```bash
git add crews/dilekce.py
git commit -m "perf(dilekce): cache hit/write token logu eklendi — etkinlik takibi"
```

---

## Self-Review

- **Spec coverage:** `cache_control` ekleme ✓, test ✓, log ✓
- **Placeholder scan:** Yok ✓
- **Kapsam notu:** `nihai.py` caching bu plandan kasıtlı olarak dışarıda — CrewAI LiteLLM proxy'si `cache_control` field'ını şu an güvenilir biçimde iletmiyor. Nihai.py doğrudan Anthropic SDK'ya geçince (gelecek plan) o zaman eklenir.
- **TTL:** Ephemeral cache TTL = 5 dakika. Ardışık job'larda aynı emsal metni tekrar kullanılıyorsa hit olasılığı yüksek; farklı dava metinleri için miss normaldir.
