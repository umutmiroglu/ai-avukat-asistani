# LLM Model Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `llm_analiz`'i Llama 3.3-70B'den Llama 4 Maverick'e yükselt — aynı Together AI provider'da %69 ucuz input, GPT-4 class güç.

**Architecture:** Yalnızca `crews/llms.py` değişir. Tüm crew'lar bu dosyadan import ettiği için tek nokta değişikliği. Önce testlerle Türkçe structured output compliance doğrulanır, sonra deploy edilir.

**Tech Stack:** Together AI, LiteLLM, CrewAI LLM wrapper

---

## Dosya Haritası

| Dosya | İşlem | Ne değişiyor |
|-------|-------|-------------|
| `crews/llms.py` | Modify | Model adı güncelleme |
| `tests/test_llm_upgrade.py` | Create | Türkçe structured output testleri |

---

### Task 1: Model ID Doğrulama

- [ ] **Adım 1: Together AI'da Llama 4 Maverick model ID'sini doğrula**

Tarayıcıda aç: `https://docs.together.ai/docs/serverless-models`

Llama 4 Maverick'in tam model ID'sini bul. Muhtemel format:
`meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8`

LiteLLM prefix ile tam string:
`together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8`

- [ ] **Adım 2: Together AI playground'da hızlı test**

Together AI playground'da Maverick modeline şu prompt'u gönder:

```
Sen bir Türk hukuk sınıflandırma asistanısın.
Aşağıdaki hukuk dallarından birini seç: tuketici, is, aile, ticaret, icra, ceza
Sadece anahtar kelimeyi yaz, başka hiçbir şey yazma.

Dava: Satın aldığım telefon arızalandı, para iadesi istemek istiyorum.
```

Beklenen çıktı: `tuketici` (tek kelime, temiz)

- [ ] **Adım 3: Yanıtı kaydet**

Model ID ve playground test sonucunu not al. Eğer çıktı `tuketici: tüketici hukuku` gibi "kirlenmiş" gelirse `_normalize_anahtar()` fonksiyonu zaten bunu temizliyor — sorun değil.

---

### Task 2: Test Dosyası Oluştur

**Files:**
- Create: `tests/test_llm_upgrade.py`

- [ ] **Adım 1: Test dosyasını oluştur**

```python
# tests/test_llm_upgrade.py
"""
Llama 4 Maverick ile Türkçe structured output compliance testleri.
Bu testler gerçek API çağrısı yapar — TOGETHERAI_API_KEY gerekli.
Ortam değişkeni yoksa skip edilir.
"""
import os
import pytest

MAVERICK_ID = "together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8"

has_api_key = pytest.mark.skipif(
    not os.getenv("TOGETHERAI_API_KEY") or os.getenv("TOGETHERAI_API_KEY") == "test_key",
    reason="Gercek TOGETHERAI_API_KEY gerekli",
)

GECERLI_DALLAR = {"tuketici", "is", "aile", "ticaret", "icra", "ceza"}


@has_api_key
def test_maverick_dal_siniflandirma():
    """Maverick, tüketici davasını 'tuketici' olarak sınıflandırmalı."""
    from crewai import LLM
    llm = LLM(model=MAVERICK_ID, temperature=0.1)

    yanit = llm.call([{
        "role": "user",
        "content": (
            "Türk hukuk dalları: tuketici, is, aile, ticaret, icra, ceza\n"
            "Sadece uygun dal adını yaz.\n"
            "Dava: Satın aldığım ürün ayıplı çıktı, para iadesi istiyorum."
        )
    }])

    # _normalize_anahtar mantığı: iki nokta üstteyse önce gelen kısım
    anahtar = yanit.split(":")[0].strip().lower().replace(" ", "_")
    assert anahtar in GECERLI_DALLAR, f"Bilinmeyen dal: {anahtar!r}"
    assert anahtar == "tuketici", f"Yanlis siniflandirma: {anahtar!r}"


@has_api_key
def test_maverick_is_hukuku():
    """İş davası 'is' olarak sınıflandırılmalı."""
    from crewai import LLM
    llm = LLM(model=MAVERICK_ID, temperature=0.1)

    yanit = llm.call([{
        "role": "user",
        "content": (
            "Türk hukuk dalları: tuketici, is, aile, ticaret, icra, ceza\n"
            "Sadece uygun dal adını yaz.\n"
            "Dava: İşten çıkarıldım, kıdem tazminatımı almak istiyorum."
        )
    }])

    anahtar = yanit.split(":")[0].strip().lower().replace(" ", "_")
    assert anahtar == "is", f"Yanlis siniflandirma: {anahtar!r}"


@has_api_key
def test_maverick_turkce_yasal_metin_uretir():
    """Maverick Türkçe hukuki metin üretebilmeli."""
    from crewai import LLM
    llm = LLM(model=MAVERICK_ID, temperature=0.2)

    yanit = llm.call([{
        "role": "user",
        "content": (
            "Aşağıdaki dava için kısa bir hukuki analiz yaz (3-4 cümle, Türkçe):\n"
            "Dava: Kiracı 3 aydır kira ödemiyor, tahliye istiyorum."
        )
    }])

    # Türkçe karakter var mı?
    turkce_karakterler = set("çğışöüÇĞİŞÖÜ")
    assert any(c in yanit for c in turkce_karakterler), \
        "Yanıt Türkçe karakter içermiyor"
    assert len(yanit) > 100, "Yanıt çok kısa"
```

- [ ] **Adım 2: Testleri çalıştır (API key'le)**

```bash
TOGETHERAI_API_KEY=<gercek_key> pytest tests/test_llm_upgrade.py -v
```

3 test de PASSED görmeden bir sonraki adıma geçme.

---

### Task 3: llms.py Güncelle

**Files:**
- Modify: `crews/llms.py`

- [ ] **Adım 1: llms.py'yi güncelle**

```python
# crews/llms.py
"""
Paylaşılan LLM örnekleri — model adı yalnızca burada değişir.

llm_triage : Yönlendirme / sınıflandırma görevleri için model.
llm_analiz : Hukuki analiz, argüman, karar ve dossier için güçlü model.
"""
from crewai import LLM

# Sınıflandırma / triage — 70B (Qwen-7B multiple tool call hatası veriyor)
# NOT: Maverick triage testleri geçerse bu da Maverick'e alınabilir
llm_triage = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.1,
)

# Hukuki analiz — Llama 4 Maverick (GPT-4 class, %69 ucuz input vs 70B)
# Model ID: https://docs.together.ai/docs/serverless-models
llm_analiz = LLM(
    model="together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8",
    temperature=0.2,
)
```

- [ ] **Adım 2: Smoke test — gerçek pipeline**

```bash
python council.py "Satın aldığım telefon 3 gün içinde arızalandı."
```

Beklenen: 4 bölümlü dossier çıktısı, Türkçe içerik, emsal kararlar dolu.

Eğer routing bozulursa (dal tespiti hatalı), `llm_analiz`'i eski modele geri al ve yalnızca `llm_triage`'ı dene.

- [ ] **Adım 3: Tam test paketi**

```bash
pytest tests/ -v --tb=short
```

Geçen test sayısı düşmediyse devam et.

- [ ] **Adım 4: Commit**

```bash
git add crews/llms.py tests/test_llm_upgrade.py
git commit -m "feat: llm_analiz Llama 4 Maverick'e yukseltildi - GPT-4 class, ucuz input"
```

---

### Task 4: (Opsiyonel) Groq ile Routing Hızlandırma

> Bu adım Groq API key'i gerektirir. Task 3 başarılıysa ve routing latency sorunsa uygula.

**Files:**
- Modify: `crews/llms.py`
- Modify: `.env`

- [ ] **Adım 1: Groq API key al**

`https://console.groq.com` → API Keys → Create Key

`.env` dosyasına ekle:
```
GROQ_API_KEY=gsk_...
```

- [ ] **Adım 2: llms.py'yi güncelle**

```python
import os

# Routing — Groq Llama 3.1 8B (500+ tok/s, $0.05/M, sub-100ms)
# Fallback: Groq key yoksa Together AI 70B kullan
if os.getenv("GROQ_API_KEY"):
    llm_triage = LLM(
        model="groq/llama-3.1-8b-instant",
        temperature=0.1,
    )
else:
    llm_triage = LLM(
        model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
        temperature=0.1,
    )
```

- [ ] **Adım 3: Routing testleri**

```bash
pytest tests/test_router.py -v
```

Tüm routing testleri PASSED olmadan deploy etme.

- [ ] **Adım 4: Commit**

```bash
git add crews/llms.py .env.example
git commit -m "perf: routing Groq Llama 3.1 8B ile hizlandirildi (opsiyonel)"
```

---

## Maliyet Karşılaştırması

150 case/ay (Solo Pro tier), case başı ~2000 input + 1500 output token, 6 crew:

| Strateji | Maliyet/Ay | Tasarruf |
|----------|-----------|---------|
| Mevcut (70B) | ~$1.40 | — |
| Maverick analiz | ~$1.00 | **-29%** |
| Groq triage + Maverick | ~$0.87 | **-38%** |

> Asıl kazanç maliyet değil **kalite**: Maverick, 70B'den ciddi daha güçlü hukuki muhakeme yapıyor.

## Rollback

Eğer Maverick Türkçe structured output compliance'da sorun çıkarırsa:

```python
# crews/llms.py — geri al:
llm_analiz = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.2,
)
```
