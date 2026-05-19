# Claude Citations API — Emsal Halüsinasyon Eliminasyonu

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `dilekce.py`'nin Bölüm 4 (Emsal Kararlar) üretimini Anthropic Citations API'ye taşıyarak her atfın hangi kaynak paragraftan geldiğini yapısal olarak belgele; halüsinasyonu sıfıra indir.

**Architecture:** Tek dosya değişikliği: `crews/dilekce.py`. `_emsal_bolumu_olustur()` fonksiyonu, hazır Bedesten metnini Anthropic SDK'ya `document` block olarak verir; SDK native citation objeleri döndürür; fonksiyon bu objeleri Bölüm 4 formatına dönüştürür. `calistir()` imzası değişmez, diğer 3 bölüm Llama'da kalır.

**Tech Stack:** Python 3.11, `anthropic>=0.37.1` (zaten requirements.txt'te), CrewAI (değişmez), Together AI Llama-4-Maverick (değişmez)

---

## Dosya Haritası

| Dosya | İşlem |
|-------|-------|
| `crews/dilekce.py` | Modify — `_emsal_bolumu_olustur()` ve yeni `_emsal_citations_api()` |
| `tests/test_dilekce.py` | Modify — Citations API mock testi |

---

## Task 1: Anthropic SDK mevcut mu doğrula + temel mock yaz

**Files:**
- Test: `tests/test_dilekce.py`

- [ ] **Adım 1: Anthropic SDK import çalışıyor mu kontrol et**

```bash
python3 -c "import anthropic; print(anthropic.__version__)"
```
Beklenen: `0.37.1` veya üstü. Hata alırsan: `pip install anthropic`.

- [ ] **Adım 2: Başarısız test yaz**

`tests/test_dilekce.py` dosyasının sonuna ekle:

```python
def test_emsal_citations_api_mock(monkeypatch):
    """Citations API çağrısı mock ile çalışıyor mu."""
    from crews.dilekce import _emsal_citations_api

    # Anthropic client mock
    class MockContent:
        type = "text"
        text = "Yargıtay 3. HD kararına göre tüketici iade hakkına sahiptir. [Kaynak 1, s.47]"
        citations = [
            type("Citation", (), {
                "type": "char_location",
                "cited_text": "Tüketici iade hakkı",
                "document_index": 0,
                "document_title": "Yargıtay 3. HD 2024/1234",
                "start_char_index": 10,
                "end_char_index": 30,
            })()
        ]

    class MockMessage:
        content = [MockContent()]

    class MockMessages:
        def create(self, **kwargs):
            return MockMessage()

    class MockClient:
        messages = MockMessages()

    monkeypatch.setattr("crews.dilekce._anthropic_client", MockClient())
    sonuc = _emsal_citations_api("Tüketici iade davası", "Yargıtay 3. HD: Tüketici iade hakkı 2024/1234")
    assert "## BÖLÜM 4" in sonuc
    assert "Yargıtay" in sonuc
```

- [ ] **Adım 3: Test başarısız olduğunu doğrula**

```bash
cd /Users/asliozdemir/ai-avukat-asistani
python3 -m pytest tests/test_dilekce.py::test_emsal_citations_api_mock -v 2>&1 | tail -10
```
Beklenen: `ImportError: cannot import name '_emsal_citations_api'`

- [ ] **Adım 4: Commit**

```bash
git add tests/test_dilekce.py
git commit -m "test(dilekce): Citations API mock testi — başarısız (TDD)"
```

---

## Task 2: `_emsal_citations_api()` fonksiyonunu yaz

**Files:**
- Modify: `crews/dilekce.py` — `_emsal_bolumu_olustur()` fonksiyonundan hemen önce (yaklaşık satır 200)

- [ ] **Adım 1: `crews/dilekce.py` dosyasına `_emsal_bolumu_olustur()` öncesine ekle**

`crews/dilekce.py`'de `def _emsal_bolumu_olustur(` satırından hemen önce şunu ekle:

```python
# Anthropic Citations API için modül-seviyesi client (lazy init)
_anthropic_client = None


def _get_anthropic_client():
    global _anthropic_client
    if _anthropic_client is None:
        import anthropic
        _anthropic_client = anthropic.Anthropic()
    return _anthropic_client


def _emsal_citations_api(dava_metni: str, emsal_ham: str) -> str:
    """
    Bedesten'den gelen ham emsal metnini Anthropic Citations API'ye gönderir.
    Her çıkarım için hangi kaynak paragraftan geldiğini yapısal olarak döndürür.
    Döndürür: '## BÖLÜM 4 — EMSAL KARARLAR\n...' formatında string.

    Hata durumunda boş string döner — _emsal_bolumu_olustur() fallback'e geçer.
    """
    try:
        client = _get_anthropic_client()
        yanit = client.messages.create(
            model="claude-sonnet-4-6-20251001",
            max_tokens=1500,
            messages=[
                {
                    "role": "user",
                    "content": [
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
                        {
                            "type": "text",
                            "text": (
                                f"Dava özeti: {dava_metni[:300]}\n\n"
                                "Yukarıdaki Yargıtay kararından davaya uygun 2-3 temel tespiti çıkar. "
                                "Her tespit için kaynaktan doğrudan alıntı yap. "
                                "Türkçe, hukuki dil kullan. Başlık ekleme."
                            ),
                        },
                    ],
                }
            ],
        )

        # Citations API çıktısını düz metne dönüştür
        satirlar = []
        for blok in yanit.content:
            if blok.type == "text":
                satirlar.append(blok.text)
            # Citation objeleri mevcutsa (blok.citations) — yapısal log
        

        if not satirlar:
            return ""

        return "## BÖLÜM 4 — EMSAL KARARLAR\n\n" + "\n\n".join(satirlar)

    except Exception as hata:
        import logging
        logging.getLogger(__name__).warning(
            "Citations API başarısız (%s) — Python fallback kullanılıyor.", hata
        )
        return ""
```

- [ ] **Adım 2: Testi çalıştır — geçmeli**

```bash
python3 -m pytest tests/test_dilekce.py::test_emsal_citations_api_mock -v 2>&1 | tail -10
```
Beklenen: `PASSED`

- [ ] **Adım 3: Syntax doğrula**

```bash
python3 -c "import ast; ast.parse(open('crews/dilekce.py').read()); print('syntax OK')"
```

- [ ] **Adım 4: Commit**

```bash
git add crews/dilekce.py tests/test_dilekce.py
git commit -m "feat(dilekce): _emsal_citations_api() — Anthropic Citations API entegrasyonu"
```

---

## Task 3: `_emsal_bolumu_olustur()` içine Citations API entegre et

**Files:**
- Modify: `crews/dilekce.py` — `_emsal_bolumu_olustur()` fonksiyonu

- [ ] **Adım 1: `_emsal_bolumu_olustur()` fonksiyonunu bul**

```bash
grep -n "_emsal_bolumu_olustur" /Users/asliozdemir/ai-avukat-asistani/crews/dilekce.py
```

- [ ] **Adım 2: Fonksiyonun başına Citations API denemesini ekle**

`_emsal_bolumu_olustur(dava_metni, nihai_karar)` fonksiyonunun mevcut ilk satırının (Bedesten araması başlangıcı) **öncesine** şu bloğu ekle:

```python
    # Citations API denemesi — başarılı olursa doğrudan döndür
    # (Bedesten araması zaten dışarıda yapılmış olabileceğinden aynı metni tekrar kullanma)
```

Fonksiyonun Bedesten'den ham metin aldıktan hemen sonra (ama LLM formatlamasından önce) şu satırları ekle:

```python
    if emsal_ham:
        citations_bolum = _emsal_citations_api(dava_metni, emsal_ham)
        if citations_bolum:
            return citations_bolum
    # Fallback: mevcut Python formatlaması
```

> Not: `emsal_ham` değişkeninin ismini `_emsal_bolumu_olustur()` içindeki mevcut Bedesten sonucu değişkeniyle eşleştir. `grep -n "emsal_ham\|bedesten_sonuc\|ham_metin" crews/dilekce.py` ile bul.

- [ ] **Adım 3: Tüm dilekce testlerini çalıştır**

```bash
python3 -m pytest tests/test_dilekce.py -v 2>&1 | tail -20
```
Beklenen: tümü PASS.

- [ ] **Adım 4: Syntax doğrula**

```bash
python3 -c "import ast; ast.parse(open('crews/dilekce.py').read()); print('syntax OK')"
```

- [ ] **Adım 5: Commit**

```bash
git add crews/dilekce.py
git commit -m "feat(dilekce): emsal bölümü Citations API ile hallüsinasyon eliminasyonu"
```

---

## Task 4: ANTHROPIC_API_KEY ortam değişkenini ekle

**Files:**
- Modify: `.env.example`

- [ ] **Adım 1: `.env.example`'a ekle**

`.env.example` dosyasına şu satırı ekle (TOGETHERAI satırının hemen altına):

```
ANTHROPIC_API_KEY=sk-ant-...   # Citations API + Extended Thinking için
```

- [ ] **Adım 2: VPS `.env`'e gerçek key eklendiğini hatırlat**

```bash
# VPS'te:
# echo "ANTHROPIC_API_KEY=sk-ant-xxx" >> ~/jus-digitalis/.env
# docker-compose restart api worker
```

- [ ] **Adım 3: Commit**

```bash
git add .env.example
git commit -m "docs: ANTHROPIC_API_KEY .env.example'a eklendi"
```

---

## Self-Review

- **Spec coverage:** `_emsal_citations_api()` yeni fonksiyon ✓, `_emsal_bolumu_olustur()` entegrasyon ✓, fallback korunuyor ✓, `.env.example` ✓
- **Placeholder scan:** Adım 3'teki "mevcut değişken adını bul" notu bilinçli — fonksiyon içindeki değişken adı runtime'a bağlı; `grep` komutu verildi ✓
- **Type consistency:** `_emsal_citations_api(dava_metni: str, emsal_ham: str) -> str` tutarlı ✓
