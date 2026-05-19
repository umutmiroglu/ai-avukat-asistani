# Claude Extended Thinking — Nihai Karar Kalitesi

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `crews/nihai.py`'deki Baş Hakim + Anti-Hakim döngüsünü Claude Opus 4.7 + Extended Thinking'e taşıyarak nihai kararda "commit before think" tuzağını ortadan kaldır; adversarial itiraz→yanıt döngüsünün kalitesini belgelenebilir şekilde artır.

**Architecture:** Tek dosya değişikliği: `crews/nihai.py`. `llm_analiz` (Llama-4-Maverick) yerine, sadece bu crew için `claude-opus-4-7-20260101` + `thinking: {"type": "enabled", "budget_tokens": 8000}` kullanan yeni bir LLM wrapper yazılır. `calistir()` imzası değişmez. Diğer tüm crewlar Llama'da kalır.

**Tech Stack:** Python 3.11, `anthropic>=0.37.1`, CrewAI `LLM` sınıfı, `ANTHROPIC_API_KEY` ortam değişkeni

---

## Dosya Haritası

| Dosya | İşlem |
|-------|-------|
| `crews/llms.py` | Modify — `llm_nihai` eklenir |
| `crews/nihai.py` | Modify — `llm_analiz` → `llm_nihai` |
| `tests/test_nihai_llm.py` | Create — llm_nihai yapılandırma testi |

---

## Task 1: `llm_nihai` yapılandırmasını yaz ve test et

**Files:**
- Modify: `crews/llms.py`
- Create: `tests/test_nihai_llm.py`

- [ ] **Adım 1: Başarısız test yaz**

Yeni dosya `tests/test_nihai_llm.py` oluştur:

```python
"""llm_nihai yapılandırma testleri — gerçek API çağrısı yapmaz."""
import os


def test_llm_nihai_var():
    """llm_nihai crews/llms.py'den import edilebilmeli."""
    from crews.llms import llm_nihai
    assert llm_nihai is not None


def test_llm_nihai_model_adi():
    """llm_nihai doğru Claude modelini kullanmalı."""
    from crews.llms import llm_nihai
    assert "claude" in llm_nihai.model.lower()


def test_llm_nihai_extended_thinking_konfig():
    """llm_nihai extended thinking parametrelerini taşımalı."""
    from crews.llms import llm_nihai
    extra = getattr(llm_nihai, "model_kwargs", {}) or {}
    thinking = extra.get("thinking", {})
    assert thinking.get("type") == "enabled"
    assert thinking.get("budget_tokens", 0) >= 4000
```

- [ ] **Adım 2: Testi çalıştır — başarısız olduğunu doğrula**

```bash
cd /Users/asliozdemir/ai-avukat-asistani
python3 -m pytest tests/test_nihai_llm.py -v 2>&1 | tail -10
```
Beklenen: `ImportError: cannot import name 'llm_nihai'`

- [ ] **Adım 3: `crews/llms.py`'e `llm_nihai` ekle**

`crews/llms.py` dosyasının sonuna ekle:

```python
import os as _os

# Nihai karar — Claude Opus 4.7 + Extended Thinking
# Sadece nihai.py kullanır; diğer crewlar llm_analiz'de kalır.
# ANTHROPIC_API_KEY ortam değişkeni gereklidir.
# Key yoksa None döner — nihai.py fallback olarak llm_analiz kullanır.
def _llm_nihai_olustur():
    if not _os.getenv("ANTHROPIC_API_KEY"):
        return None
    try:
        return LLM(
            model="anthropic/claude-opus-4-7-20260101",
            temperature=1,  # Extended Thinking zorunlu olarak temperature=1 ister
            model_kwargs={
                "thinking": {"type": "enabled", "budget_tokens": 8000},
            },
        )
    except Exception:
        return None


llm_nihai = _llm_nihai_olustur()
```

- [ ] **Adım 4: Testi çalıştır — geçmeli**

```bash
ANTHROPIC_API_KEY=test-key python3 -m pytest tests/test_nihai_llm.py -v 2>&1 | tail -10
```
Beklenen: tüm testler `PASSED`.

- [ ] **Adım 5: Syntax doğrula**

```bash
python3 -c "import ast; ast.parse(open('crews/llms.py').read()); print('syntax OK')"
```

- [ ] **Adım 6: Commit**

```bash
git add crews/llms.py tests/test_nihai_llm.py
git commit -m "feat(llms): llm_nihai — Claude Opus 4.7 + Extended Thinking (ANTHROPIC_API_KEY opsiyonel)"
```

---

## Task 2: `nihai.py`'de `llm_nihai` kullan, fallback koru

**Files:**
- Modify: `crews/nihai.py` — agent tanımları

- [ ] **Adım 1: `nihai.py`'deki import satırını güncelle**

```python
# Eski:
from crews.llms import llm_analiz

# Yeni:
from crews.llms import llm_analiz, llm_nihai as _llm_nihai
```

- [ ] **Adım 2: Etkin LLM seçimini ekle — `calistir()` fonksiyonunun başına**

`calistir()` fonksiyonunun ilk satırı olarak ekle (mevcut `inceleme_notu = ""` satırından önce):

```python
    # llm_nihai mevcut değilse (ANTHROPIC_API_KEY yok) Llama'ya düş
    _etkin_llm = _llm_nihai if _llm_nihai is not None else llm_analiz
```

- [ ] **Adım 3: Agent tanımlarında `llm=llm_analiz` → `llm=_etkin_llm` yap**

`nihai.py` içinde Agent oluşturulan her yerde (2 Agent: `bas_hakim` ve `bas_anti_hakim`) `llm=llm_analiz` satırını `llm=_etkin_llm` ile değiştir:

```python
        bas_hakim = Agent(
            ...
            llm=_etkin_llm,   # llm_analiz yerine
            ...
        )

        bas_anti_hakim = Agent(
            ...
            llm=_etkin_llm,   # llm_analiz yerine
            ...
        )
```

- [ ] **Adım 4: Syntax doğrula**

```bash
python3 -c "import ast; ast.parse(open('crews/nihai.py').read()); print('syntax OK')"
```

- [ ] **Adım 5: Mevcut testler kırılmadı mı kontrol et**

```bash
python3 -m pytest tests/test_nihai_llm.py tests/test_router.py -v 2>&1 | tail -15
```
Beklenen: tümü `PASSED`.

- [ ] **Adım 6: Commit**

```bash
git add crews/nihai.py
git commit -m "feat(nihai): Extended Thinking etkinleştirildi — ANTHROPIC_API_KEY yoksa Llama fallback"
```

---

## Task 3: CLAUDE.md ve `.env.example` güncelle

**Files:**
- Modify: `CLAUDE.md` — LLM Stratejisi bölümü
- Modify: `.env.example`

- [ ] **Adım 1: `.env.example` satırını doğrula**

```bash
grep "ANTHROPIC_API_KEY" .env.example
```
Citations API planından zaten eklenmiş olmalı. Yoksa ekle:
```
ANTHROPIC_API_KEY=sk-ant-...   # Citations API + Extended Thinking için
```

- [ ] **Adım 2: CLAUDE.md LLM Stratejisi bölümüne llm_nihai satırı ekle**

LLM Stratejisi bölümündeki kod bloğuna şu satırı ekle:

```python
llm_nihai  = LLM(model="anthropic/claude-opus-4-7-20260101", ...)  # nihai.py — ANTHROPIC_API_KEY opsiyonel
```

Ve açıklama listesine:
```
- `llm_nihai` — ANTHROPIC_API_KEY varsa Claude Opus 4.7 + Extended Thinking; yoksa llm_analiz'e düşer. Yalnızca nihai.py kullanır.
```

- [ ] **Adım 3: Commit**

```bash
git add CLAUDE.md .env.example
git commit -m "docs: llm_nihai (Extended Thinking) CLAUDE.md ve .env.example'a eklendi"
```

---

## Self-Review

- **Spec coverage:** `llm_nihai` yeni LLM ✓, `nihai.py` entegrasyon ✓, fallback mekanizması ✓, `.env.example` ✓, CLAUDE.md ✓
- **Placeholder scan:** Yok ✓
- **Type consistency:** `_llm_nihai` / `llm_nihai` isimlendirmesi tutarlı; `_etkin_llm` local değişken ✓
- **Extended Thinking notu:** CrewAI'nın LLM sınıfı `model_kwargs`'ı doğrudan LiteLLM'e iletir. LiteLLM `anthropic/` prefix'ini destekler. `temperature=1` Extended Thinking için zorunludur (API şartı).
