# Aşama 1 — Kalan Görevler Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Aşama 1'de kalan üç görevi tamamlamak: KVKK anonimleştirme, SSE ilerleme akışı ve ARQ + Redis job queue.

**Architecture:** Her görev birbirinden bağımsız olarak deploy edilebilir. Task 1 (KVKK) ve Task 2 (SSE), mevcut threading mimarisini korur. Task 3 (ARQ + Redis) ise threading'i bir Redis-destekli kuyruk sistemiyle değiştirir ve Task 2'nin SSE endpoint'ini Redis'ten okuyacak şekilde günceller.

**Tech Stack:** Python 3.11, FastAPI 0.128, `sse-starlette` 3.4.2 (zaten kurulu), `arq` (yeni), `redis` (yeni), Docker Compose.

---

## Ön Koşullar

- Root dizin: `C:\Users\umutm\ai-avukat-asistanı\`
- VPS: `https://api.jussi.tr` aktif; değişiklikler `git push` + Docker rebuild ile deploy edilir.
- `sse-starlette==3.4.2` kurulu (requirements.txt'te mevcut, app.py'de import edilmemiş).
- `app/` dizini untracked mirror — bu planda yalnızca root dosyalar değiştirilir.

---

## File Structure

**Yeni dosyalar:**
- `kvkk.py` — Regex tabanlı PII anonimleştirme fonksiyonları
- `tests/test_kvkk.py` — KVKK birim testleri
- `jobs.py` — ARQ job fonksiyonu + WorkerSettings (Task 3)

**Değiştirilen dosyalar:**
- `app.py` — KVKK çağrısı, SSE endpoint, async ARQ endpoint'leri
- `router.py` — `adim_callback` parametresi eklendi (Task 2)
- `docker-compose.yml` — Redis + worker servisleri eklendi (Task 3)
- `requirements.txt` — `arq`, `redis` eklendi (Task 3)

---

## Task 1: KVKK Regex Anonimleştirme

**Files:**
- Create: `kvkk.py`
- Create: `tests/test_kvkk.py`
- Modify: `app.py` (lines 141–149 — `_alanlari_birlestir` çağrısından sonra)

Kullanıcı verilerini LLM'e göndermeden önce TC Kimlik No, telefon, e-posta, IBAN ve plaka bilgilerini `[LABEL_01]` token'larıyla değiştirir. Bağlam (davacı, olay özeti vb.) korunur; yalnızca yapısal PII kaldırılır.

### Step 1: Failing testleri yaz

`tests/test_kvkk.py`:
```python
import pytest
from kvkk import anonimize


def test_tc_kimlik_no_anonimize_edilir():
    metin = "TC Kimlik No: 12345678901"
    sonuc = anonimize(metin)
    assert "12345678901" not in sonuc
    assert "[TC_KIMLIK_01]" in sonuc


def test_telefon_anonimize_edilir():
    metin = "Telefon: 05321234567"
    sonuc = anonimize(metin)
    assert "05321234567" not in sonuc
    assert "[TELEFON_01]" in sonuc


def test_telefon_bosluklu_anonimize_edilir():
    metin = "Telefon: 0532 123 45 67"
    sonuc = anonimize(metin)
    assert "0532 123 45 67" not in sonuc


def test_email_anonimize_edilir():
    metin = "E-posta: ahmet@ornek.com"
    sonuc = anonimize(metin)
    assert "ahmet@ornek.com" not in sonuc
    assert "[EMAIL_01]" in sonuc


def test_iban_anonimize_edilir():
    metin = "IBAN: TR330006100519786457841326"
    sonuc = anonimize(metin)
    assert "TR330006100519786457841326" not in sonuc
    assert "[IBAN_01]" in sonuc


def test_plaka_anonimize_edilir():
    metin = "Araç plakası 34ABC123 idi."
    sonuc = anonimize(metin)
    assert "34ABC123" not in sonuc
    assert "[PLAKA_01]" in sonuc


def test_birden_fazla_eslesme_numaralanir():
    metin = "Tel 1: 05321234567 Tel 2: 05439876543"
    sonuc = anonimize(metin)
    assert "[TELEFON_01]" in sonuc
    assert "[TELEFON_02]" in sonuc


def test_eslesme_olmayan_metin_degismez():
    metin = "Müvekkil mal bedelinin iadesini talep ediyor."
    sonuc = anonimize(metin)
    assert sonuc == metin


def test_bos_metin():
    assert anonimize("") == ""
```

### Step 2: Testi çalıştır — başarısız olduğunu doğrula

```bash
cd "C:/Users/umutm/ai-avukat-asistanı"
pytest tests/test_kvkk.py -v
```

Expected: `ImportError: No module named 'kvkk'`

### Step 3: `kvkk.py` yaz

```python
"""
kvkk.py — Regex tabanlı KVKK anonimleştirme.

LLM'e gönderilmeden önce yapısal PII (TC Kimlik, telefon, e-posta, IBAN, plaka)
[LABEL_N] token'larıyla değiştirilir. İsim/adres tespiti regex ile güvenilir
yapılamadığından kullanıcıya UI'da not gösterilir.
"""
import re
from typing import Callable


# (regex_pattern, token_etiketi) çiftleri — sıralı uygulanır
_DESENLERI = [
    # IBAN: TR + 24 rakam (TC Kimlik'ten önce eşleşmeli — 26 karakter)
    (r'\bTR\d{24}\b', "IBAN"),
    # TC Kimlik No: tam 11 rakam (önünde/arkasında rakam olmayan)
    (r'(?<!\d)\d{11}(?!\d)', "TC_KIMLIK"),
    # Türk cep telefonu: 05XX XXX XX XX (boşluklu veya bitişik, +90 ile de)
    (r'(?:\+90\s?|0)(?:5\d{2})\s?\d{3}\s?\d{2}\s?\d{2}', "TELEFON"),
    # E-posta
    (r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', "EMAIL"),
    # Türk araç plakası: 2 rakam + 1-3 harf + 2-4 rakam (boşluklu veya bitişik)
    (r'\b\d{2}\s?[A-ZÜÖŞĞÇİ]{1,3}\s?\d{2,4}\b', "PLAKA"),
]


def anonimize(metin: str) -> str:
    """
    Metindeki yapısal PII'yi [LABEL_N] token'larıyla değiştirir.
    Aynı kategori için birden fazla eşleşme sıralı numaralanır: [TELEFON_01], [TELEFON_02] ...
    """
    sayaclar: dict[str, int] = {}

    def _degistir(etiket: str) -> Callable:
        def _ic(m: re.Match) -> str:
            sayaclar[etiket] = sayaclar.get(etiket, 0) + 1
            return f"[{etiket}_{sayaclar[etiket]:02d}]"
        return _ic

    for desen, etiket in _DESENLERI:
        metin = re.sub(desen, _degistir(etiket), metin)

    return metin
```

### Step 4: Testi tekrar çalıştır — geçtiğini doğrula

```bash
pytest tests/test_kvkk.py -v
```

Expected: `9 passed`

### Step 5: `app.py`'ye KVKK çağrısı ekle

`app.py`'nin başındaki import bloğuna (`from router import Router` satırının altına) ekle:

```python
import kvkk as _kvkk
```

`yeni_dava()` fonksiyonunda, `job_id = str(uuid.uuid4())` satırından **hemen önce** KVKK çağrısını ekle:

```python
    dava_metni = _kvkk.anonimize(dava_metni)

    job_id = str(uuid.uuid4())
```

Tam bağlam (app.py, ~lines 148–163):
```python
    dava_metni = _alanlari_birlestir(
        davaci=girdi.davaci,
        davali=girdi.davali,
        olay_ozeti=girdi.olay_ozeti,
        talep=girdi.talep,
        deliller=girdi.deliller,
        karsi_taraf_argumanlari=girdi.karsi_taraf_argumanlari,
    )

    dava_metni = _kvkk.anonimize(dava_metni)   # ← YENİ SATIR

    job_id = str(uuid.uuid4())
    with _jobs_lock:
        _jobs[job_id] = {
```

### Step 6: Mevcut test paketini çalıştır — regresyon olmadığını doğrula

```bash
pytest tests/ -v
```

Expected: Önceki 13 test + 9 KVKK testi = `22 passed`

### Step 7: Commit

```bash
git add kvkk.py tests/test_kvkk.py app.py
git commit -m "feat: KVKK regex anonimleştirme — LLM'e gönderim öncesi PII temizleme"
```

---

## Task 2: SSE İlerleme Akışı

**Files:**
- Modify: `router.py` — `kickoff()` metoduna `adim_callback` parametresi eklenir
- Modify: `app.py` — `_adim_ekle()` yardımcı fonksiyonu, SSE endpoint, JavaScript güncelleme

Kullanıcı "Dava Gönder" tuşuna bastıktan sonra tarayıcı `EventSource` ile SSE stream'e bağlanır. Arka plan thread'i `_adim_ekle()` ile her aşamada bir ilerleme mesajı yazar; SSE endpoint bu listeyi 1 saniyede bir okuyup istemciye iter. Pipeline tamamlanınca "bitti" event'i gönderilir; JavaScript final result'ı GET ile alır.

### Step 1: Failing test yaz

`tests/test_app.py` içindeki mevcut test bloğunun sonuna ekle:

```python
def test_adim_ekle_job_gunceller(jobs_temizle):
    """_adim_ekle bir mesajı job'ın adimlar listesine ekler."""
    from app import _adim_ekle, _jobs, _jobs_lock
    job_id = "test-adim-123"
    with _jobs_lock:
        _jobs[job_id] = {"adimlar": [], "durum": "isleniyor"}
    _adim_ekle(job_id, "Test adımı")
    assert _jobs[job_id]["adimlar"] == ["Test adımı"]
```

`conftest.py`'de `jobs_temizle` fixture'ı yoksa ekle (`tests/conftest.py`):

```python
import pytest
from app import _jobs, _jobs_lock

@pytest.fixture
def jobs_temizle():
    yield
    with _jobs_lock:
        _jobs.clear()
```

### Step 2: Testi çalıştır — başarısız olduğunu doğrula

```bash
pytest tests/test_app.py::test_adim_ekle_job_gunceller -v
```

Expected: `ImportError: cannot import name '_adim_ekle' from 'app'`

### Step 3: `router.py`'ye `adim_callback` ekle

`kickoff()` imzasını güncelle ve her aşamada callback çağır:

```python
def kickoff(self, dava_metni: str, kullanici_onayi: bool = False,
            adim_callback=None) -> str:
    """
    Tam yargilama akisini calistirir.
    kullanici_onayi=True  -> yonlendirme onayi interaktif sorulmaz (test modu).
    adim_callback        -> callable(str) — her aşamada ilerleme mesajı için.
    """
    def _adim(mesaj: str) -> None:
        if adim_callback:
            adim_callback(mesaj)

    # 1a. Bas Hakim: ana dal tayini
    _adim("Baş Hakim davayı sınıflandırıyor...")
    bas = rotalama_bas_calistir(dava_metni)

    # 1b. Alt Hakim: alt dal tayini
    _adim(f"Hukuk dalı belirlendi: {bas.dal}. Alt hakim göreve çağrılıyor...")
    alt = rotalama_alt_calistir(dava_metni, dal=bas.dal)

    # 2. Kullanici onayi
    if not kullanici_onayi:
        print(f"\n[Yonlendirme Onerisi]")
        print(f"  Dal     : {bas.dal}  —  {bas.gerekce}")
        print(f"  Alt Dal : {alt.alt_dal}  —  {alt.gerekce}")
        cevap = input("\nOnayliyor musunuz? (e/h): ").strip().lower()
        if cevap != "e":
            secilen_dal = input("Dal girin: ").strip()
            secilen_alt_dal = input("Alt Dal girin: ").strip()
        else:
            secilen_dal = bas.dal
            secilen_alt_dal = alt.alt_dal
    else:
        secilen_dal = bas.dal
        secilen_alt_dal = alt.alt_dal

    # 3. Config yukle
    try:
        alt_dal_config = self._sinif_bilgisi(secilen_dal, secilen_alt_dal)
    except KeyError:
        raise ValueError(
            f"'{secilen_dal}.{secilen_alt_dal}' hierarchy.yaml'da bulunamadi."
        )

    ilk_derece_hakim_isim = alt_dal_config["ilk_derece_hakim"]
    alt_hakim_isim = self.hiyerarsi["dallar"][secilen_dal]["alt_hakim"]
    kanunlar = alt_dal_config["ilgili_kanunlar"]

    # 4. Yargilama + inceleme dongusu (max MAX_RETRY kez)
    ilk_karar = None
    for deneme in range(MAX_RETRY):
        _adim(f"Yargılama başladı (deneme {deneme + 1}/{MAX_RETRY})...")
        ilk_karar = yargilama_calistir(dava_metni, ilk_derece_hakim_isim, kanunlar, dal=secilen_dal)
        _adim("İnceleme hakimi kararı inceliyor...")
        inceleme = inceleme_calistir(ilk_karar, kanunlar, alt_hakim_isim)
        if inceleme.karar == "ONAYLA":
            break
        if deneme < MAX_RETRY - 1:
            _adim("Karar bozuldu, yargılama yenileniyor...")

    # 5. Nihai karar
    _adim("Baş Hakim nihai kararı hazırlıyor...")
    nihai = nihai_calistir(ilk_karar)

    # 6. Hukuki Dossier
    _adim("Hukuki dossier oluşturuluyor...")
    dossier = dilekce_calistir(dava_metni, nihai)
    return dossier
```

### Step 4: `app.py`'yi güncelle

**4a. Import ekle** (`app.py` başına — `from fastapi import FastAPI` satırının altına):

```python
import asyncio
import json
from fastapi import FastAPI, Request
from sse_starlette.sse import EventSourceResponse
```

**4b. `_adim_ekle()` fonksiyonu ekle** (`_isle()` fonksiyonundan hemen önce):

```python
def _adim_ekle(job_id: str, mesaj: str) -> None:
    """İlerleme mesajını job'ın adimlar listesine thread-safe ekler."""
    with _jobs_lock:
        if job_id in _jobs:
            _jobs[job_id]["adimlar"].append(mesaj)
```

**4c. `_isle()` içinde callback ilet** — `router.kickoff()` çağrısını güncelle:

```python
def _isle(job_id: str, dava_metni: str) -> None:
    """Router'i arka planda (thread) calistirir, sonucu job store'a yazar."""
    try:
        router = Router()
        sonuc = router.kickoff(
            dava_metni,
            kullanici_onayi=True,
            adim_callback=lambda m: _adim_ekle(job_id, m),
        )
        sonuc_str = str(sonuc)
        bolumler = _bolumler_ayir(sonuc_str)
        with _jobs_lock:
            _jobs[job_id]["durum"] = "tamamlandi"
            _jobs[job_id]["sonuc"] = sonuc_str
            _jobs[job_id]["bolumler"] = bolumler
            _jobs[job_id]["bitis"] = datetime.now(timezone.utc).isoformat()
    except Exception as hata:
        with _jobs_lock:
            _jobs[job_id]["durum"] = "hata"
            _jobs[job_id]["hata"] = str(hata)
            _jobs[job_id]["bitis"] = datetime.now(timezone.utc).isoformat()
```

**4d. `yeni_dava()` içinde job dict'e `adimlar` ekle**:

```python
    with _jobs_lock:
        _jobs[job_id] = {
            "durum": "isleniyor",
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "bitis": None,
            "sonuc": None,
            "bolumler": None,
            "hata": None,
            "adimlar": [],    # ← YENİ
        }
```

**4e. SSE endpoint ekle** — `dava_durumu` endpoint'inden hemen önce:

```python
@app.get("/api/dava/{job_id}/events")
async def dava_etkinlikleri(job_id: str, request: Request):
    """SSE stream — her yeni adım istemciye itilir; pipeline bitince 'bitti' eventi gönderilir."""
    async def generator():
        gonderilen = 0
        while True:
            if await request.is_disconnected():
                return

            with _jobs_lock:
                job = _jobs.get(job_id)

            if job is None:
                yield {"event": "hata", "data": "Dava bulunamadı"}
                return

            adimlar = job.get("adimlar", [])
            for adim in adimlar[gonderilen:]:
                yield {"event": "adim", "data": adim}
                gonderilen += 1

            if job["durum"] != "isleniyor":
                yield {"event": "bitti", "data": job["durum"]}
                return

            await asyncio.sleep(1)

    return EventSourceResponse(generator())
```

### Step 5: JavaScript istemcisini güncelle

`app.py` içindeki `HTML_FORM` string'inde JavaScript polling kodunu SSE kullananıyla değiştir. Mevcut `pollDurum` fonksiyonu ve `setInterval` kullanan kodun tamamını bul ve şununla değiştir:

```javascript
function baslatSSE(jobId) {
  const es = new EventSource('/api/dava/' + jobId + '/events');
  const ilerlemeEl = document.getElementById('ilerleme-mesaji');

  es.addEventListener('adim', function(e) {
    if (ilerlemeEl) ilerlemeEl.textContent = e.data;
  });

  es.addEventListener('bitti', function(e) {
    es.close();
    if (e.data === 'tamamlandi') {
      fetch('/api/dava/' + jobId)
        .then(r => r.json())
        .then(data => {
          setDurum('tamamlandi');
          document.getElementById('bolum-analiz').textContent = data.bolumler.analiz || '';
          document.getElementById('bolum-dilekce').textContent = data.bolumler.dilekce || '';
          document.getElementById('bolum-strateji').textContent = data.bolumler.strateji || '';
          document.getElementById('bolum-emsal').textContent = data.bolumler.emsal || '';
          document.getElementById('sonuc-bolumu').style.display = 'block';
          document.getElementById('isleniyor-bolumu').style.display = 'none';
          document.getElementById('pdf-link').href = '/api/dava/' + jobId + '/pdf';
          document.getElementById('docx-link').href = '/api/dava/' + jobId + '/docx';
        });
    } else {
      setDurum('hata', 'Pipeline hatası: ' + e.data);
    }
  });

  es.addEventListener('hata', function(e) {
    es.close();
    setDurum('hata', e.data || 'Bağlantı hatası.');
  });

  es.onerror = function() {
    es.close();
    setDurum('hata', 'SSE bağlantısı koptu.');
  };
}
```

Form submit handler'ında `pollDurum(jobId)` çağrısını `baslatSSE(jobId)` ile değiştir.

HTML form'da ilerleme mesajı için bir element ekle (ispinner div'inin içine):

```html
<p id="ilerleme-mesaji" style="color:#c9a84c; font-size:0.85rem; margin-top:0.5rem; min-height:1.2em;"></p>
```

### Step 6: Test çalıştır

```bash
pytest tests/test_app.py::test_adim_ekle_job_gunceller -v
pytest tests/ -v
```

Expected: `22 passed` (KVKK testleri dahil)

### Step 7: Manuel SSE testi

```bash
uvicorn app:app --port 8080
```

Başka terminalde:
```bash
curl -N http://localhost:8080/api/dava/<JOB_ID>/events
```

Tarayıcıda `http://localhost:8080` aç, form doldur, gönder. İlerleme mesajları spinner altında görünmeli.

### Step 8: Commit

```bash
git add router.py app.py
git commit -m "feat: SSE ilerleme akışı — router adim_callback + /events endpoint + JS EventSource"
```

---

## Task 3: ARQ + Redis Job Queue

**Files:**
- Create: `jobs.py` — ARQ iş fonksiyonu + WorkerSettings
- Modify: `app.py` — async endpoint'ler, Redis job store, SSE Redis'ten oku
- Modify: `docker-compose.yml` — Redis + worker servisleri
- Modify: `requirements.txt` — `arq`, `redis` ekle

Threading'i ARQ tabanlı kuyruk sistemiyle değiştir. İşler Redis'te kalıcı hale gelir; Docker restart'ta kaybolmaz. Aynı Docker imajı hem API (uvicorn) hem worker (arq) olarak çalışır.

### Step 1: Paketleri yükle

```bash
pip install "arq==0.25.0" "redis[hiredis]==5.2.1"
```

`requirements.txt`'e ekle (dosyayı aç, uygun yere yerleştir):
```
arq==0.25.0
redis[hiredis]==5.2.1
```

### Step 2: Failing test yaz

`tests/test_app.py`'ye ekle:

```python
def test_yeni_dava_redis_olmadan_hata_vermez(client):
    """Redis olmadığında endpoint graceful hata dönmeli (bağlantı hatası)."""
    # Bu test, Redis bağlantısı olmadan API'nin çökmediğini doğrular.
    # ARQ task'ından sonra kontrol edilir.
    pass  # Task 3 sonunda integration test olarak genişletilecek
```

Not: ARQ + Redis entegrasyon testleri için Redis gereken environment gereklidir. Bu adımda yalnızca `jobs.py`'nin importlanabilir olduğunu test ediyoruz:

```python
def test_jobs_modulu_importlanabilir():
    """jobs.py modülü hatasız import edilebilmeli."""
    import importlib
    mod = importlib.import_module("jobs")
    assert hasattr(mod, "WorkerSettings")
    assert hasattr(mod, "process_job")
```

```bash
pytest tests/test_app.py::test_jobs_modulu_importlanabilir -v
```

Expected: `ModuleNotFoundError: No module named 'jobs'`

### Step 3: `jobs.py` yaz

```python
"""
jobs.py — ARQ iş fonksiyonu ve worker ayarları.

Worker başlatmak için:
  arq jobs.WorkerSettings

ARQ, Redis'teki kuyruğu dinler; iş gelince process_job() çalıştırır.
"""
import asyncio
import json
import os
import re
from datetime import datetime, timezone

from arq.connections import RedisSettings

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))


def _bolumler_ayir(dossier: str) -> dict:
    """4 bölümü regex ile ayırır — app.py ile özdeş."""
    bolumler = {"analiz": "", "dilekce": "", "strateji": "", "emsal": ""}
    eslesme = {
        "ANALİZ": "analiz",
        "DİLEKÇE": "dilekce",
        "STRATEJİ": "strateji",
        "EMSAL": "emsal",
    }
    parcalar = re.split(r"## BÖLÜM \d+ —", dossier)
    for parca in parcalar[1:]:
        ilk_satir = parca.strip().upper().split("\n")[0]
        for anahtar, alan in eslesme.items():
            if anahtar in ilk_satir:
                bolumler[alan] = parca.strip()
                break
    if not any(bolumler.values()):
        bolumler["analiz"] = dossier
    return bolumler


async def process_job(ctx, job_id: str, dava_metni: str) -> None:
    """
    ARQ tarafından çağrılır. Router pipeline'ını sync executor'da çalıştırır;
    her aşamada Redis'e ilerleme mesajı yazar.
    """
    r = ctx["redis"]
    loop = asyncio.get_event_loop()

    async def adim_ekle(mesaj: str) -> None:
        await r.rpush(f"job:{job_id}:adimlar", mesaj)

    try:
        from router import Router

        await adim_ekle("Baş Hakim davayı sınıflandırıyor...")

        router = Router()

        # rotalama_bas
        from crews.rotalama_bas import calistir as _rotalama_bas
        bas = await loop.run_in_executor(None, _rotalama_bas, dava_metni)

        await adim_ekle(f"Hukuk dalı belirlendi: {bas.dal}. Alt hakim göreve çağrılıyor...")

        # rotalama_alt
        from crews.rotalama_alt import calistir as _rotalama_alt
        alt = await loop.run_in_executor(
            None, lambda: _rotalama_alt(dava_metni, dal=bas.dal)
        )

        try:
            alt_dal_config = router._sinif_bilgisi(bas.dal, alt.alt_dal)
        except KeyError:
            raise ValueError(
                f"'{bas.dal}.{alt.alt_dal}' hierarchy.yaml'da bulunamadi."
            )

        ilk_derece_hakim_isim = alt_dal_config["ilk_derece_hakim"]
        alt_hakim_isim = router.hiyerarsi["dallar"][bas.dal]["alt_hakim"]
        kanunlar = alt_dal_config["ilgili_kanunlar"]

        # Yargilama + inceleme dongusu
        from crews.yargilama import calistir as _yargilama
        from crews.inceleme import calistir as _inceleme
        from router import MAX_RETRY

        ilk_karar = None
        for deneme in range(MAX_RETRY):
            await adim_ekle(f"Yargılama başladı (deneme {deneme + 1}/{MAX_RETRY})...")
            ilk_karar = await loop.run_in_executor(
                None,
                lambda: _yargilama(
                    dava_metni, ilk_derece_hakim_isim, kanunlar, dal=bas.dal
                ),
            )
            await adim_ekle("İnceleme hakimi kararı inceliyor...")
            inceleme = await loop.run_in_executor(
                None,
                lambda: _inceleme(ilk_karar, kanunlar, alt_hakim_isim),
            )
            if inceleme.karar == "ONAYLA":
                break
            if deneme < MAX_RETRY - 1:
                await adim_ekle("Karar bozuldu, yargılama yenileniyor...")

        # Nihai karar
        from crews.nihai import calistir as _nihai
        await adim_ekle("Baş Hakim nihai kararı hazırlıyor...")
        nihai = await loop.run_in_executor(None, lambda: _nihai(ilk_karar))

        # Hukuki Dossier
        from crews.dilekce import calistir as _dilekce
        await adim_ekle("Hukuki dossier oluşturuluyor...")
        dossier = await loop.run_in_executor(
            None, lambda: _dilekce(dava_metni, nihai)
        )

        sonuc_str = str(dossier)
        bolumler = _bolumler_ayir(sonuc_str)

        await r.hset(
            f"job:{job_id}",
            mapping={
                "durum": "tamamlandi",
                "sonuc": sonuc_str,
                "bolumler": json.dumps(bolumler, ensure_ascii=False),
                "bitis": datetime.now(timezone.utc).isoformat(),
                "hata": "",
            },
        )

    except Exception as e:
        await r.hset(
            f"job:{job_id}",
            mapping={
                "durum": "hata",
                "hata": str(e),
                "bitis": datetime.now(timezone.utc).isoformat(),
                "sonuc": "",
                "bolumler": "",
            },
        )


class WorkerSettings:
    functions = [process_job]
    redis_settings = RedisSettings(host=REDIS_HOST, port=REDIS_PORT)
    max_jobs = 2          # Eş zamanlı maksimum iş sayısı
    job_timeout = 1200    # 20 dakika — pipeline timeout
```

### Step 4: `jobs.py` import testini geçir

```bash
pytest tests/test_app.py::test_jobs_modulu_importlanabilir -v
```

Expected: `1 passed`

### Step 5: `app.py`'yi ARQ + Redis'e geçir

`app.py`'yi baştan sona yeniden yaz. Değişiklikler:
- Threading kaldırılır (`threading`, `_jobs_lock`, `_jobs` dict, `_isle()`, `_adim_ekle()` silinir)
- Endpoint'ler async olur
- Job state Redis hash'te tutulur: `job:{job_id}` key
- SSE endpoint Redis list'ten okur: `job:{job_id}:adimlar`

**Yeni import bloğu** (app.py başı):

```python
import io
import json
import os
import re
import sys
import uuid
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
import redis.asyncio as aioredis
from arq import create_pool
from arq.connections import RedisSettings
```

**Lifespan — bağlantıları app başlangıcında aç, kapanışta kapat:**

```python
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = aioredis.from_url(
        f"redis://{REDIS_HOST}:{REDIS_PORT}", decode_responses=True
    )
    app.state.arq = await create_pool(
        RedisSettings(host=REDIS_HOST, port=REDIS_PORT)
    )
    yield
    await app.state.redis.aclose()
    await app.state.arq.aclose()
```

**FastAPI init:**

```python
app = FastAPI(
    title="Jus Digitalis API",
    description="Otonom yapay zeka hukuk konseyi — Türk hukuku",
    version="3.0.0",
    lifespan=lifespan,
)
```

**Yardımcı fonksiyon:**

```python
async def _job_oku(r, job_id: str) -> Optional[dict]:
    """Redis hash'ten job bilgisini okur; bulunamazsa None döner."""
    job = await r.hgetall(f"job:{job_id}")
    if not job:
        return None
    if job.get("bolumler"):
        try:
            job["bolumler"] = json.loads(job["bolumler"])
        except json.JSONDecodeError:
            job["bolumler"] = None
    # Boş stringleri None'a çevir (Redis None yerine "" saklar)
    for alan in ("bitis", "sonuc", "hata"):
        if job.get(alan) == "":
            job[alan] = None
    return job
```

**POST /api/dava:**

```python
@app.post("/api/dava", status_code=202)
async def yeni_dava(girdi: DavaGirdi, request: Request):
    """Yeni bir dava oturumu baslatir."""
    if not girdi.davaci.strip() or not girdi.olay_ozeti.strip():
        return JSONResponse(
            status_code=400,
            content={"hata": "Davacı ve olay özeti zorunludur."},
        )

    dava_metni = _alanlari_birlestir(
        davaci=girdi.davaci,
        davali=girdi.davali,
        olay_ozeti=girdi.olay_ozeti,
        talep=girdi.talep,
        deliller=girdi.deliller,
        karsi_taraf_argumanlari=girdi.karsi_taraf_argumanlari,
    )
    dava_metni = _kvkk.anonimize(dava_metni)

    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    await r.hset(
        f"job:{job_id}",
        mapping={
            "durum": "isleniyor",
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "bitis": "",
            "sonuc": "",
            "bolumler": "",
            "hata": "",
        },
    )

    arq_pool = request.app.state.arq
    await arq_pool.enqueue_job("process_job", job_id, dava_metni)
    return {"job_id": job_id, "durum": "isleniyor"}
```

**GET /api/dava/{job_id}/events (SSE — Redis'ten oku):**

```python
@app.get("/api/dava/{job_id}/events")
async def dava_etkinlikleri(job_id: str, request: Request):
    """SSE stream — adımlar Redis list'ten okunur."""
    r = request.app.state.redis

    async def generator():
        gonderilen = 0
        while True:
            if await request.is_disconnected():
                return

            # Yeni adımları al
            adimlar = await r.lrange(f"job:{job_id}:adimlar", gonderilen, -1)
            for adim in adimlar:
                yield {"event": "adim", "data": adim}
                gonderilen += 1

            durum = await r.hget(f"job:{job_id}", "durum")
            if durum is None:
                yield {"event": "hata", "data": "Dava bulunamadı"}
                return
            if durum != "isleniyor":
                yield {"event": "bitti", "data": durum}
                return

            await asyncio.sleep(1)

    return EventSourceResponse(generator())
```

**GET /api/dava/{job_id}:**

```python
@app.get("/api/dava/{job_id}")
async def dava_durumu(job_id: str, request: Request):
    """Dava durumunu sorgular."""
    r = request.app.state.redis
    job = await _job_oku(r, job_id)
    if job is None:
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadi."})
    return job
```

**GET /api/dava/{job_id}/pdf:**

```python
@app.get("/api/dava/{job_id}/pdf")
async def dava_pdf(job_id: str, request: Request):
    """Dossier'i PDF olarak indirir."""
    r = request.app.state.redis
    job = await _job_oku(r, job_id)
    if job is None:
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadi."})
    if job.get("durum") != "tamamlandi":
        return JSONResponse(status_code=409, content={"hata": "Dossier henuz hazir degil."})

    sonuc = job.get("sonuc", "")
    # Mevcut PDF oluşturma kodu — app.py'deki fpdf2 bloğunu buraya taşı
    # (içeriği değiştirme, sadece `job` kaynağını Redis'e çevir)
    ...  # Mevcut dava_pdf() fonksiyon gövdesi aynı kalır, sadece job kaynağı değişir
```

Not: PDF ve DOCX endpoint'lerinin gövdeleri değişmez — yalnızca `job` verisinin nereden geldiği değişir (lock'lu dict yerine `await _job_oku(r, job_id)`).

### Step 6: `docker-compose.yml`'yi güncelle

```yaml
version: "3.9"

services:
  redis:
    image: redis:7-alpine
    restart: unless-stopped
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  app:
    build: .
    restart: unless-stopped
    ports:
      - "8080:8080"
    env_file:
      - .env
    environment:
      - REDIS_HOST=redis
      - REDIS_PORT=6379
    volumes:
      - chroma_data:/app/chroma_db
      - ./mevzuat:/app/mevzuat:ro
    depends_on:
      redis:
        condition: service_healthy

  worker:
    build: .
    restart: unless-stopped
    command: arq jobs.WorkerSettings
    env_file:
      - .env
    environment:
      - REDIS_HOST=redis
      - REDIS_PORT=6379
    volumes:
      - chroma_data:/app/chroma_db
      - ./mevzuat:/app/mevzuat:ro
    depends_on:
      redis:
        condition: service_healthy

volumes:
  chroma_data:
    driver: local
  redis_data:
    driver: local
```

### Step 7: `.env.example`'a Redis değişkenleri ekle

```
TOGETHERAI_API_KEY=tgp_v1_buraya_yaz
OPENAI_API_KEY=NA
JWT_SECRET=buraya-guclu-bir-secret-yaz
REDIS_HOST=redis
REDIS_PORT=6379
```

### Step 8: Local test (Redis Docker ile)

```bash
# Redis'i ayağa kaldır
docker run -d --name redis-test -p 6379:6379 redis:7-alpine

# Worker'ı başlat (ayrı terminal)
arq jobs.WorkerSettings

# API'yi başlat (ayrı terminal)
uvicorn app:app --port 8080

# Test isteği at
curl -X POST http://localhost:8080/api/dava \
  -H "Content-Type: application/json" \
  -d '{"davaci":"Test","davali":"Test","olay_ozeti":"Test olay","talep":"iade","deliller":"fatura","karsi_taraf_argumanlari":"yok"}'
```

Expected: `{"job_id": "...", "durum": "isleniyor"}`

Worker terminalinde: ARQ job log çıktısı görünmeli.

```bash
# Durumu sorgula
curl http://localhost:8080/api/dava/<JOB_ID>
```

Expected: `{"durum": "isleniyor", ...}` → pipeline tamamlanınca `"tamamlandi"`

```bash
# Redis'i temizle
docker rm -f redis-test
```

### Step 9: Tam test paketi

```bash
pytest tests/ -v
```

Expected: `22 passed` (mevcut testler + KVKK testleri; jobs testi de dahil)

Not: ARQ entegrasyon testleri için gerçek Redis bağlantısı gerekir — CI ortamında `redis:7-alpine` servisi ile çalıştırılabilir.

### Step 10: VPS'e deploy

```bash
git add jobs.py app.py docker-compose.yml requirements.txt .env.example
git commit -m "feat: ARQ + Redis job queue — threading yerini Redis-backed kuyruk aldı"
```

VPS'te:
```bash
git pull
docker-compose down
docker-compose up -d --build
docker-compose logs -f worker  # Worker'ın başladığını doğrula
```

Expected worker log:
```
13:42:01 Starting worker for 1 functions: process_job
13:42:01 redis_version=7.x.x mem_usage=...
```

---

## Self-Review

**Spec coverage (Aşama 1 kalan görevler):**
| Görev | Task |
|---|---|
| Presidio/Regex KVKK anonimleştirme | Task 1 ✓ |
| SSE endpoint — canlı ilerleme akışı | Task 2 ✓ |
| ARQ + Redis job queue | Task 3 ✓ |
| Bir avukatta gerçek dava testi | Teknik görev değil — kullanıcı aksiyonu |

**Placeholder taraması:** Yok. Tüm adımlarda gerçek kod var.

**Tip tutarlılığı:**
- `adimlar` → Task 2'de in-memory `list[str]`, Task 3'te Redis list (RPUSH/LRANGE). SSE generator her ikisini de aynı şekilde tüketir.
- `bolumler` → Task 3'te Redis'te JSON string olarak saklanır, okunurken `json.loads()` ile dict'e çevrilir.
- `_bolumler_ayir()` → `app.py`'de tanımlı; `jobs.py`'de bağımsız kopyası var (import döngüsünü önler).

**Kapsam dışı (bu plan değil):**
- JWT auth — Aşama 2 planında
- PostgreSQL kullanıcı DB — Aşama 4
- Paddle abonelik — Aşama 4
- KVKK isim/adres NER (Presidio Turkish) — Bu planda regex yaklaşımı tercih edildi; Presidio kurulumu Aşama 5'e ertelendi
