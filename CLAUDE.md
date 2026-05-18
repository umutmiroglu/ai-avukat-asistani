# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project: Jussi

An autonomous AI legal council for Turkish law, built on CrewAI's multi-agent framework. The system takes a case file (6-field form), routes it through sequential AI agents arguing opposing legal positions, and produces a 4-section Hukuki Dossier (analysis, petition draft, strategy, precedents).

## Environment Setup

API anahtarları `.env` dosyasından otomatik yüklenir:

```
TOGETHERAI_API_KEY=tgp_v1_...   # hem routing hem analiz (Llama-3.3-70B)
```

Dependencies: `crewai`, `pyyaml`, `python-dotenv`, `pytest`, `chromadb>=1.3.5,<2.0.0`, `sentence-transformers`, `pypdf`, `langchain-community`, `langchain-huggingface`, `langchain-chroma`, `langchain-text-splitters`, `fpdf2`, `yargi-mcp`. The code sets `OPENAI_API_KEY=NA` automatically as a dummy value to satisfy LiteLLM's startup validation — do not remove this.

**KRITIK:** `crewai` her güncellemede `chromadb`'yi 1.1.1'e düşürür. Herhangi bir `pip install crewai*` sonrası mutlaka:
```bash
pip install "chromadb>=1.3.5,<2.0.0"
```
Aksi hâlde `pyo3_runtime.PanicException` ile sessizce çöker, job sonsuza kadar "isleniyor" kalır.

## Running the System

```bash
# İlk kurulumda (ChromaDB henüz yoksa):
python veri_yukleyici.py   # mevzuat/ altındaki PDF'leri ChromaDB'ye yükler — tek seferlik

# CLI — interaktif giriş (boş satır ile bitir):
python council.py

# CLI — argüman olarak:
python council.py "30 Nisan 2026 tarihinde aldığım telefon..."

# Web API (http://localhost:8080):
uvicorn app:app --port 8080
```

## Desktop App (Tauri)

```bash
# Geliştirme (hot-reload):
cd desktop && npm run tauri dev

# Production build (Windows .msi):
cd desktop && npm run tauri build

# Sadece frontend (Tauri olmadan):
cd desktop && npm run dev
```

## Tests

```bash
pytest tests/ -v                          # tüm testler (backend)
pytest tests/test_hierarchy.py -v        # YAML doğrulama testleri
pytest tests/test_router.py -v           # router + iki aşamalı routing testleri
pytest tests/test_dilekce.py -v          # dilekce crew testleri
pytest tests/test_app.py -v              # app.py form parsing ve endpoint testleri
pytest tests/test_mobil_backend.py -v   # mobil SQLite CRUD testleri
pytest tests/test_mobil_endpoints.py -v # mobil FastAPI endpoint testleri
pytest tests/test_mobil_ocr.py -v       # OCR endpoint testleri
# Flutter testleri:
cd mobile && flutter test              # 10/10 Flutter birim testleri
```

## Architecture

`council.py` / `app.py` → `router.py` (orkestratör) → altı ayrı CrewAI crew:

```
council.py / app.py (web)
  └── Router.kickoff(dava_metni)
        ├── crews/rotalama_bas.py   → Baş Hakim (70B): dal tespiti
        ├── crews/rotalama_alt.py   → Alt Hakim (70B): alt_dal tespiti
        │     └── [Kullanıcı onayı]
        ├── crews/yargilama.py      → İlk Derece Hakim + 2 Avukat (Maverick)
        │     └── MevzuatAramaAraci (ChromaDB) + yargi-mcp (Yargıtay/UYAP)
        ├── crews/inceleme.py       → Alt Hakim (Maverick): ONAYLA / BOZ (yapisal/analiz/usul_ihlalleri)
        │     └── [BOZ → inceleme_gerekce ile yargilama yenilenir, max 2 kez]
        ├── crews/nihai.py          → Baş Hakim taslak + Anti-Hakim itiraz → kilitli hüküm
        │     └── MevzuatAramaAraci (ChromaDB) + yargi-mcp
        └── crews/dilekce.py        → Hukuki Dossier Uzmanı (Maverick)
              → 4 bölümlü Hukuki Dossier (Analiz / Dilekçe / Strateji / Emsal)
              └── atif_haritasi_cikar() — Harvey tarzı [Kaynak N, s.X] cümle eşleme
              └── _sorgular_olustur() — 3 aşamalı Bedesten sorgu üretimi (talep → özet → madde)

Bağımsız crewlar (Router dışı, doğrudan endpoint'ten tetiklenir):
  ├── crews/arabuluculuk.py  → 3 task: basvuru_gorevi / strateji_gorevi / tutanak_gorevi
  │     Arabuluculuk K. md.18/A uyumlu başvuru + BATNA analizi + anlaşma tutanağı
  └── crews/icra.py          → 2 task: takip_gorevi / haciz_gorevi
        İİK md.58 uyumlu icra takip talebi + haciz talepnamesi; icra_hesap.py'den faiz/tutar alır
```

### İki Aşamalı Routing

Eski `siniflandirma.py` kaldırıldı. Routing artık iki ayrı LLM çağrısıyla yapılır:

1. `rotalama_bas.py` — Baş Hakim, `dal` belirler (örn: `"tuketici"`)
2. `rotalama_alt.py` — İlgili Alt Hakim, `alt_dal` belirler (örn: `"ayipli_urun"`)

Her iki dosyada da `_normalize_anahtar()` fonksiyonu var: modelin `"anahtar: açıklama"` biçiminde döndürebileceği kirlenmiş değerleri temizler.

### LLM Stratejisi

İki model, `crews/llms.py`'de tanımlı — model adı değişmesi gerekirse **yalnızca buraya** dokunulur:

```python
llm_triage = LLM(model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo", temperature=0.1)
llm_analiz = LLM(model="together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8", temperature=0.2)
```

- `llm_triage` — routing/sınıflandırma; kısa bağlam, derin analiz gerekmez.
- `llm_analiz` — Llama 4 Maverick (GPT-4 sınıfı, Llama-3.3-70B'ye kıyasla %69 daha ucuz input); tüm hukuki analiz crewları kullanır.
- Together AI'da serverless olarak ikisi de mevcut. Diğer modeller dedicated endpoint gerektirir → hata verir.
- Qwen-7B birden fazla tool call dönebiliyor → Instructor hatası. Triage için de 70B kullan.
- LiteLLM prefix: `together_ai/` (alt çizgiyle, tire değil).
- `_bekle()` fonksiyonları tüm crewlarda `pass` — Together AI'da rate limit yok.

### RAG — ChromaDB

`crews/tools.py` içindeki `MevzuatAramaAraci` (CrewAI `BaseTool`):
- `mevzuat/tuketici/` altındaki 2 PDF (1.311 sayfa, 5.472 chunk) ChromaDB'de indeksli
- Singleton pattern: `_get_db()` embedding modeli ve DB'yi yalnızca bir kez yükler
- `all-MiniLM-L6-v2` embedding modeli — yerel, sıfır maliyet
- ChromaDB dizini: `./chroma_db/` (git'e gitmiyor)

Yeni PDF eklemek için: `mevzuat/<dal>/` klasörüne koy → `python veri_yukleyici.py` çalıştır.

### Canlı Mahkeme Kararı — yargi-mcp

`yargilama.py` ve `nihai.py` her çalıştığında [yargi-mcp](https://github.com/saidsurucu/yargi-mcp) MCP sunucusuna STDIO üzerinden bağlanır. Araçlar: `search_bedesten_unified`, `search_emsal_detailed_decisions`.

`dilekce.py` içinde emsal araması **Python kodu tarafından yapılır** (LLM'e bırakılmaz):
- `_sorgular_olustur()` — dava metni + nihai karardan regex ile 3 sorgu üretir (madde refs, özet, cümle)
- `_emsal_onceden_ara()` — `bedesten.run(sorgu)` doğrudan çağırır, ilk sonuçlu sorgunun ham metnini döndürür
- Sonuç varsa emsal task'a **hazır veri** olarak verilir; LLM sadece formatlar
- Sonuç yoksa "emsal uydurma" talimatı verilir

Kurulum: `pip install yargi-mcp`. Bağlantı kesilirse otomatik fallback: yalnızca ChromaDB kullanılır.

`router.py` MCP bağlantısını **tek seferlik** açar (`_yargi_mcp_baglanti()`); `yargi_araclar` listesi `yargilama`, `nihai` ve `dilekce` crew'larına parametre olarak iletilir — her crew ayrı bağlantı açmaz.

### Modüler Yapı — moduller/

4 bağımsız modül, her biri kendi `api.py` endpoint dosyasıyla:

```
moduller/
  ictihat_motoru/    → yargi_arama.py (emsal_getir()), notion_yazici.py, varlik_cikarici.py, jussi_mutalaa.py
  dava_ekonomisi/    → veri_getirici.py (Yahoo/CoinGecko), rapor_uretici.py, api_ekonomi.py
  dilekce_kontrolu/  → katman1_prosedur.py (HMK), katman2_strateji.py (Anti-Hakim), api_kontrol.py
  hukuki_asistan/    → rag_arama.py, sohbet_motoru.py, mevzuat_yukleyici.py, api_asistan.py
```

Her modülün `api_*.py` dosyası bağımsız FastAPI `APIRouter` döndürür; `app.py`'e `include_router()` ile eklenir.

### Büro Profili — buro_profil.py

`buro_profil.py` — Practice Profile kişiselleştirme katmanı. Her kullanıcı/büro için `buro_profil.db` SQLite'a profil saklar:
- Tablo: `buro_profiller` (kullanici PK, buro_adi, uzmanlik_dallari, yargi_bolgesi, kirmizi_cizgiler, uslup_tercihi, guncellendi)
- `dilekce.calistir()` çalışmadan önce aktif kullanıcı profili çekilir; agent sistem prompt'larına prefix olarak enjekte edilir
- `jobs.py`'de `_dilekce_mod.calistir._aktif_kullanici = kullanici` atması ile kullanıcı aktarılır

### Mevzuat Değişiklik Radar — radar.py

`radar.py` + `radar_db.py` — Resmi Gazete RSS tarayıcısı:
- `radar_calistir()` — günlük ARQ cron job (`jobs.py`'de `radar_kontrol`, her sabah 08:00) tarafından çağrılır
- `madde_esle(baslik, madde)` — regex ile Resmi Gazete başlığını kullanıcının takip listesiyle eşleştirir
- Eşleşme bulunca AI özet üretir, FCM push notification gönderir, `radar_db`'ye kaydeder

### Belge RAG — belge_rag.py

`belge_rag.py` — Dava Kasası sohbet motoru için ChromaDB-tabanlı belge RAG katmanı. Yüklenen PDF'leri kullanıcı + dava bazında namespace'e indeksler; `BelgeSohbetPanel` (B11) sorgu isteklerini karşılar.

### Diğer Yardımcı DB Modülleri

| Dosya | İçerik |
|-------|--------|
| `koleksiyonlar_db.py` | İçtihat koleksiyonları (klasörler + karar kayıtları) |
| `politika_db.py` | Büro politikaları CRUD (C25 PolitikaSekmesi backend) |
| `uslup_db.py` | Üslup profili örnekleri + çıkarılan profil metni (C22 UslupSekmesi) |
| `icra_hesap.py` | İcra hesaplama yardımcıları — `toplam_alacak_hesapla()`, `YASAL_FAIZ_ORANLARI` dict |
| `notifications.py` | Firebase Admin SDK FCM sarmalayıcı — `bildirim_gonder(token, baslik, govde)` |

### Desktop UI — desktop/

Tauri v2 + React 19 + Tailwind v4. Tüm frontend kodu `desktop/src/` altında:

**Temel yapı:**
- `App.tsx` — `MemoryRouter` + `AuthProvider` sarmalı; korumalı/açık route'lar
- `AuthContext.tsx` — JWT state yönetimi; token `auth.bin` Tauri Store'da saklanır; uygulama açılışında otomatik yüklenir; `API_BASE = "https://api.jussi.tr"` burada tanımlı
- `LoginPage.tsx` — `POST /api/auth/login` çağırır, başarılı girişte `/`'e yönlendirir
- `Dashboard.tsx` — 7 sekmeli layout: Dilekçe / Şablon / Kontrol / Asistan / Ekonomi / İçtihat / Kasam

**Sekmeler:**
- `DilekceSekmesi.tsx` — 6 alan form + SSE ilerleme + polling fallback + 4 sekme sonuç (Analiz/Dilekçe/Strateji/Emsal) + PDF/Word/UDF indirme; C16 editör+kopyala stüdyosu; C21 sağ-tık AI yeniden yaz; C23 modüler toolbar (Anti-Hakim/HMK/Politika/Üslup)
- `IctihatSekmesi.tsx` — Grup A (A1–A8): esas/karar no arama, mahkeme/daire/tarih filtreleri, mevzuat köprüleri, atıf kopyalama, dipnot sistemi, geçerlilik analizi, halüsinasyon filtresi, çok turlu diyalog
- `DavaKasasiSekmesi.tsx` — Grup B (B9–B15): koleksiyonlar, kasam PDF yönetimi, RAG sohbet, risk tablosu, kronoloji, çapraz karşılaştırma, karşı taraf analizi, tanık sorgulama, sözleşme risk analizi
- `SablonSekmesi.tsx` — C18/C19: 7 şablon türü, form bazlı üretim, düzenle/kopyala
- `KontrolHub` (Dashboard içinde) — iki alt sekme: PolitikaSekmesi (C25) + UslupSekmesi (C22)
- `AsistanSekmesi.tsx` — D30: ChromaDB RAG + Llama serbest sohbet
- `EkonomiSekmesi.tsx` — Grup D: yasal faiz/kıdem/harç/vekalet hesaplama, zamanaşımı + .ics export, TR↔EN hukuki tercüme

**Yardımcı bileşenler:**
- `AiYenidenYazMenu.tsx` — C21: context menu (5 preset + özel talimat), textarea seçim bazlı AI yeniden yaz
- `LegalTextRenderer.tsx` — A3/A5: kanun maddesi köprüleri + dipnot atıfları
- `TanikSorgulamaPanel.tsx` — C24: tanık sorgu grupları + itiraz/yanıt taslakları
- `BelgeSohbetPanel.tsx` — B11: belge RAG sohbeti
- `RiskTablosu.tsx` — B12: sıralanabilir risk/tutarsızlık tablosu
- `ZamanCizelgesi.tsx` — B13: otomatik kronoloji
- `KarsilastirmaPanel.tsx` — B14: çapraz belge karşılaştırma
- `KarsiTarafAnalizi.tsx` — B15: karşı taraf zayıflık tespiti
- `SozlesmeAnalizi.tsx` — C20: sözleşme risk analizi
- `PolitikaSekmesi.tsx` — C25: büro politikaları CRUD + denetleme
- `UslupSekmesi.tsx` — C22: örnek dilekçe yükle → üslup profili → uygula

**CSS Design System — `index.css` (Midnight Counsel):**
- Tipografi: `Source Serif 4` (display/başlık) + `Plus Jakarta Sans` (body) — Google Fonts import
- Renk paleti: **lacivert × gümüş × krem × altın** — `color-scheme: dark` varsayılan, `[data-theme="light"]`'ta `color-scheme: light`
- Token grupları: `--bg/--bg-1/--bg-2/--surface*` (admiral lacivert), `--gold*` (antik şampanya), `--silver*` (çelik mavi-gri), `--blue*` (interaktif aksent — odak/buton), `--text` (fildişi krem `#EDE8DF`), `--border-gold/--border-silver/--border-blue`
- **Açık mod input düzeltmesi:** `[data-theme="light"]`'ta `color-scheme: light` zorunlu; yoksa tarayıcı input'ları dark render eder. `input/textarea/select`'te `color-scheme: inherit` + `background-color: var(--surface)` + `color: var(--text)` açıkça set edilmeli. Webkit autofill: `-webkit-box-shadow: 0 0 0 1000px var(--surface) inset !important`
- İlerleme çubuğu: altın→gümüş fill (`--gold-dim → --gold → --silver`) — mavi değil
- Sidebar aktif öge: altın vurgu çubuğu (`::before`) + altın/gümüş gradient arka plan
- Sidebar sağ kenar: `::after` gold→silver→gold gradient çizgi
- Header alt çizgisi: `::after` gold→silver gradient
- Login pills: altın çerçeve/nokta; login köşe braketleri: üst=altın, alt=gümüş

**Rust / Tauri:**
- `src-tauri/src/lib.rs` — store/notification/opener plugin'leri + system tray (sol tık=göster, X=gizle, Çıkış menüsü); `tray-icon` feature Cargo.toml'da
- Tauri webview origin: dev modda `http://localhost:1420`, production'da `http://tauri.localhost` (Windows) / `tauri://localhost` (macOS) — **tüm bu originler** `app.py` CORS listesinde
- `tauri.conf.json`: productName `Jussi`, pencere 1200×800 (min 900×600), identifier `tr.jussi.desktop`

### Web UI — app.py

FastAPI + **ARQ + Redis** async job queue (threading kaldırıldı).

- **6 alan form:** `davaci`, `davali`, `olay_ozeti`, `talep`, `deliller`, `karsi_taraf_argumanlari`
- `_alanlari_birlestir()` → 6 alanı tek `dava_metni` string'ine birleştirir; KVKK anonimleştirme burada uygulanır
- `_bolumler_ayir()` → dossier string'ini `## BÖLÜM \d+ —` regex ile böler; eşleştirme `startswith` değil `in` ile yapılır (DAVA STRATEJİSİ "STRATEJİ" içeriyor ama "STRATEJİ" ile başlamıyor)
- **4 sekme çıktı:** Analiz · Dilekçe · Strateji · Emsal Kararlar
- **PDF export:** `/api/dava/{job_id}/pdf` — DejaVuSans font, plain `def` (sync), `redis_sync` client
- **DOCX export:** `/api/dava/{job_id}/docx` — plain `def` (sync), `redis_sync` client
- **SSE:** `GET /api/dava/{job_id}/events` — `sse-starlette`, 1s polling, `job:{job_id}:adimlar` Redis list
- `crew.kickoff()` yalnızca son task'ı döndürür; 4 bölüm `task.output.raw` loop'uyla toplanır

#### ARQ + Redis Mimarisi

- `POST /api/dava` → Redis hash'e yaz (`job:{job_id}`) + ARQ job enqueue
- `jobs.py::process_job()` — worker process'te çalışır, pipeline'ı executor'da koşturur
- `router.py::kickoff(adim_callback=)` — 7 noktada callback çağırır, her adım `job:{job_id}:adimlar` listesine push edilir
- `app.state.redis` (async) — API endpoint'leri; `app.state.redis_sync` (sync) — PDF/DOCX endpoint'leri
- `WorkerSettings.functions`: `[process_job, process_toplu_sorgu, process_arabuluculuk, process_icra]`
- `WorkerSettings.cron_jobs`: `bildirim_kontrol` (dakikada bir) + `radar_kontrol` (her sabah 08:00)
- `WorkerSettings`: `max_jobs=2`, `job_timeout=1200`, `max_tries=1`
- Job TTL: 7 gün (`expire 86400 * 7`)
- Redis key prefix'leri: `job:{id}` (dava), `toplu:{id}` (toplu sorgu), `arb:{id}` (arabuluculuk), `icra:{id}` (icra takip)

#### Auth — auth.py

`POST /api/auth/login` → PyJWT token (7 gün geçerli). Tüm `/api/dava` rotaları `Depends(require_auth)` ile korunur.

- **DB tabanlı auth:** `db.py` psycopg2 ThreadedConnectionPool — users, paddle_subscriptions, job_history tabloları
- `check_login` → PostgreSQL'den kullanıcı doğrular; psycopg2 yoksa `jussi`/`TEST_PASSWORD` fallback
- JWT payload'da `tier` alanı: `stajyer` / `solo_pro` / `buro_standard` / `buro_pro`
- `require_auth` → str (username) döner — backward compat; `require_auth_info` → dict (sub+tier) döner
- SSE endpoint Bearer header **ve** `?token=` query param'ı her ikisini kabul eder (EventSource header taşıyamaz)
- Tauri Store'da `auth.bin` (token + username) ve `jussi_tier` (tier) saklanır
- Admin endpoint: `POST /api/admin/kullanici`, `PATCH /api/admin/kullanici/{username}/tier`
- Kullanıcı endpoint'leri: `GET /api/kullanici/ben` (kullanım istatistikleri), `GET /api/kullanici/gecmis`
- Tier limitleri: stajyer=5, solo_pro=150, buro_standard=300, buro_pro=9999 dava/ay (429 HTTP)
- Paddle webhook: `POST /api/paddle/webhook` — HMAC-SHA256 imza doğrulama, subscription event → tier güncelle

#### KVKK Anonimleştirme — kvkk.py

`anonimize(metin)` fonksiyonu, regex ile 5 PII tipini sırayla maskeler:
1. IBAN (`TR\d{24}`)
2. TELEFON (11 haneli — TC'den önce gelir, yoksa 11 haneli telefon TC regex'e takılır)
3. TC_KIMLIK (`\d{11}`)
4. EMAIL
5. PLAKA

Her eşleşme `[LABEL_01]`, `[LABEL_02]` şeklinde numaralandırılır.

### Config-Driven Hiyerarşi

`config/hierarchy.yaml` tüm dal/alt-dal/hakim/kanun tanımlarını içerir. Yeni hukuk dalı eklemek için yalnızca YAML düzenlenir, Python koduna dokunulmaz.

### Boz Döngüsü

`router.py`'de `MAX_RETRY = 2`. `IncelemeOutput` 5 alan: `karar`, `gerekce`, `yapisal_sorunlar: list[str]`, `analiz_eksiklikleri: list[str]`, `usul_ihlalleri: list[str]`.

BOZ dönünce 3 liste `"; "` ile birleştirilir → `inceleme_gerekce` parametresiyle `yargilama.calistir()` yeniden çağrılır. Max deneme aşılsa bile nihai aşamaya geçilir. `inceleme.gerekce` (serbest metin özet) `nihai.calistir(inceleme_gerekce=...)` parametresine aktarılır.

## Coding Rules

- **Indentation: 4 spaces only — never tabs.**
- `allow_delegation=False` on all agents — keeps adversarial flow deterministic.
- Do not hardcode the API key; always read from `.env` via `load_dotenv()`.
- Agents are defined **inside** `calistir()` functions — not at module level.
- `time.sleep()` kullanma — Together AI'da rate limit yok, tüm `_bekle()` fonksiyonları `pass`.

## Deployment — Demo (Aşama 1a) — TAMAMLANDI

Demo Cloudflare Tunnel üzerinden internete açıldı (2026-05-08). Artık kullanılmıyor — VPS aktif.

## Deployment — VPS (Aşama 1b) — TAMAMLANDI

**⚠️ jus-api ÇÖKMÜŞ — 2026-05-18 itibarıyla site erişilemez**  
jus-redis ✅ jus-worker ✅ jus-api ❌ (litellm eksikliği + requirements.txt uyumsuzlukları)

**Sonraki adım:** VPS'e bağlan → `cd ~/jus-digitalis/app && git pull && cd ~/jus-digitalis && docker-compose build --no-cache api worker && docker-compose up -d`

**Canlı URL: `https://api.jussi.tr`** (2026-05-15 itibarıyla aktif, şu an down)

Docker altyapısı ve VPS kurulumu tamamlandı:

- `requirements.txt` — oluşturuldu (347 satır, chromadb 1.5.9 ✓)
- `Dockerfile` — python:3.11-slim, chromadb pin satırı dahil
- `.dockerignore` — chroma_db/ ve .env hariç, fonts/ ve mevzuat/ dahil
- `docker-compose.yml` — chroma_data named volume, mevzuat/ read-only mount
- `.env.example` — TOGETHERAI_API_KEY + OPENAI_API_KEY=NA + JWT_SECRET şablonu

**VPS dizin yapısı** (`~/jus-digitalis/`):
```
~/jus-digitalis/
  app/            ← Python uygulama kodu (git repo buraya clone edilmeli)
  docker-compose.yml
  mevzuat/        ← PDF'ler (read-only mount)
  chromadb_data/  ← ChromaDB kalıcı volume
```
VPS'te git yoksa: `cd ~/jus-digitalis/app && git init && git remote add origin <url> && git fetch origin main && git checkout origin/main -- app.py`  
Güncelleme: `cd ~/jus-digitalis/app && git pull && cd .. && docker-compose up -d --build`

**VPS docker-compose servis adları:** `redis`, `api` (API, port 8000→8080, container `jus-api`), `worker` (container `jus-worker`)  
Restart: `docker-compose restart api` — repo'daki `app` değil, VPS'te `api`  
VPS'teki `docker-compose.yml` **ayrı** yönetilir (repo'dakinden farklı — servis adları, port mapping ve API key'ler farklı); `api` servisi `./app` dizininden build eder.

**VPS Docker build sorunları ve çözümleri (2026-05-16):**

1. **CPU torch zorunlu** — Dockerfile'da `requirements.txt`'ten önce CPU-only torch kur, aksi hâlde `sentence-transformers` CUDA torch (~1.5GB) çeker ve build timeout olur:
   ```dockerfile
   RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
   RUN pip install --no-cache-dir -r requirements.txt
   ```

2. **litellm ayrı kurulmalı** — crewai 1.14.4 artık litellm'i bundle etmiyor; Dockerfile'a ayrı satır ekle:
   ```dockerfile
   RUN pip install --no-cache-dir litellm
   ```

3. **mcpadapt Python sürümü** — `mcpadapt==0.1.20` Python >=3.12 gerektirir; VPS Python 3.11 için `mcpadapt==0.1.19` kullan:
   ```bash
   sudo sed -i 's/mcpadapt==0.1.20/mcpadapt==0.1.19/' requirements.txt
   ```

4. **pywin32 Linux'ta yok** — `pywin32==311` Windows-only; Linux VPS'te requirements.txt'ten kaldır:
   ```bash
   sudo sed -i '/pywin32/d' requirements.txt
   ```

5. **Docker daemon timeout** — uzun build'lerde `UnixHTTPConnectionPool Read timed out` hatası alınırsa:
   ```bash
   sudo systemctl restart docker
   COMPOSE_HTTP_TIMEOUT=300 docker-compose up -d --build
   ```

6. **VPS dosyaları root'a ait** — `~/jus-digitalis/app/` altındaki dosyalar root'a ait; tüm düzenlemelerde `sudo` gerekir.

7. **SSH terminal line wrapping** — uzun komutlar (URL'ler, `&&` zincirleri) satır kırılmasıyla bozulabilir; shell değişkeni kullan:
   ```bash
   F=/home/ubuntu/jus-digitalis/app/Dockerfile
   sudo sed -i 's/eski/yeni/' $F
   ```

8. **pip dependency conflicts (aider-chat, chromadb, protobuf)** — `requirements.txt` Windows'ta `pip freeze` ile üretildiğinden Linux'ta çakışmalar çıkar:
   - `aider-chat` kaldır (geliştirme aracı, proje bağımlılığı değil): `sudo sed -i '/aider-chat/d' $R`
   - `chromadb` pinini kaldır (Dockerfile ayrıca kuruyor): `sudo sed -i '/^chromadb/d' $R`
   - `protobuf` pinini kaldır (google-ai-generativelanguage ile çakışır): `sudo sed -i '/^protobuf/d' $R`
   - Kalan çakışmalar için `--no-deps` kullan; requirements.txt zaten tam freeze olduğundan transitive dep'ler mevcut:
     ```bash
     # nano ile Dockerfile'ı aç, şu satırı bul ve --no-deps ekle:
     RUN pip install --no-cache-dir --no-deps -r requirements.txt
     ```

9. **docker-compose 1.29.2 + yeni Docker Engine uyumsuzluğu** — `KeyError: 'ContainerConfig'` hatası; eski container'ı sil:
   ```bash
   docker rm -f $(docker ps -aq --filter name=api)
   COMPOSE_HTTP_TIMEOUT=300 docker-compose up -d
   ```

## Planlar

- `C:\Users\umutm\Downloads\jussi master plan v3.docx` — Güncel master plan (Mayıs 2026) — 5 aşamalı yol haritası
- `docs/superpowers/plans/2026-05-08-tauri-desktop-shell.md` — Aşama 2 Tauri desktop detayları
- `docs/superpowers/specs/2026-05-08-demo-deployment-ve-beta-vizyonu.md` — Onaylanmış tasarım dokümanı

## Roadmap Context — Jussi Master Plan v3 (Mayıs 2026)

### Tamamlananlar
- İki aşamalı routing, ChromaDB RAG, yargi-mcp entegrasyonu, Together AI geçişi
- Web/API 6-alan form, 4 sekme çıktı + PDF export, 4 bölümlü Hukuki Dossier
- Emsal Python-driven arama, Word (.docx) export, DejaVuSans font (cross-platform)
- Cloudflare Tunnel demo (Aşama 1a), Docker altyapısı
- **VPS canlı: `https://api.jussi.tr`** — Aşama 1b TAMAMLANDI
- **KVKK regex anonimleştirme** (`kvkk.py`) — IBAN/TELEFON/TC/EMAIL/PLAKA maskesi
- **ARQ + Redis job queue** (`jobs.py`) — threading tamamen kaldırıldı, async pipeline
- **SSE endpoint** (`/api/dava/{job_id}/events`) — crew adımları gerçek zamanlı akış
- **Rebrand** — Jus Digitalis → **Jussi** (UI başlık, footer, PDF export, API title)
- **Minimal JWT auth** (`auth.py`) — `POST /api/auth/login`, tüm `/api/dava` rotaları korundu, web form login kartı eklendi
- **Yakında modül kartları** — web UI'da footer öncesi 4 kart: İçtihat Arama / Hukuki Asistan / Dava Ekonomisi / Dilekçe Kontrolü (shimmer + fade-in animasyonları)
- **Aşama 2 büyük bölümü tamamlandı** (2026-05-16) — 5 sekmeli Dashboard, DilekceSekmesi (form+SSE+sonuç+indirme), system tray, CORS fix; kalan: .msi build
- **Legal-yazım protokolü** (`crews/inceleme.py` + `crews/dilekce.py`, 2026-05-18) — bütünsel okuma disiplini, `[DOGRULA]` bayrağı, Anti-Tekrar Kuralı; `IncelemeOutput` 5 alana genişledi (`yapisal_sorunlar` / `analiz_eksiklikleri` / `usul_ihlalleri`); BOZ gerekçesi yapılandırılmış 3 liste olarak retry'a aktarılıyor; tek paylaşımlı yargi-mcp bağlantısı `router.py`'den tüm crew'lara geçiliyor

### 5 Aşamalı Yol Haritası (Master Plan v3)

**Aşama 0 — Bug Fix + Stack Migration** (1–2 hafta) — `GEÇİŞ KRİTERİ: pytest 13/13 ✓ PDF 4 bölüm ✓ Word export ✓`
- fpdf2 Unicode font (DejaVuSans/NotoSans) — Türkçe karakter fix
- python-docx Word export — dilekce.py'ye .docx fonksiyonu
- llms.py Together.ai geçişi doğrulama

**Aşama 1 — VPS Deployment + İlk Gerçek Kullanıcı Testi** (2–3 hafta) — `GEÇİŞ KRİTERİ: Avukat gerçek davayla test etti ✓`
- ✅ Hetzner/VPS + Docker + Nginx + SSL — api.jussi.tr aktif
- ✅ Regex KVKK anonimleştirme — `kvkk.py`, 5 PII tipi, POST /api/dava middleware'inde
- ✅ ARQ + Redis job queue — pipeline async job'a çevrildi, threading kaldırıldı, `docker-compose` worker service eklendi
- ✅ SSE endpoint — `/api/dava/{job_id}/events`, sse-starlette, 7 adım noktası, JS EventSource
- ☐ Bir avukatta gerçek dava testi + geri bildirim

**Aşama 2 — Tauri Masaüstü Shell** (3–4 hafta) — `GEÇİŞ KRİTERİ: Avukat .msi kurdu, terminale dokunmadan kullandı ✓`
- ✅ Rust kuruldu — rustup 1.29.0 / rustc 1.95.0; `~/.cargo/bin` PATH'e eklendi
- ✅ Node.js 24.14.1 mevcut
- ✅ Rust PATH doğrulandı — rustup 1.29.0 / rustc 1.95.0 ✓
- ✅ `npm install -g @tauri-apps/cli@2` — Tauri CLI 2.11.1 kuruldu
- ✅ Backend: `auth.py` + `app.py` — minimal JWT, `POST /api/auth/login`, `Depends(require_auth)`, test: `jussi`/`jussi2026` (env: TEST_PASSWORD)
- ✅ `desktop/` Tauri scaffold — create-tauri-app@4.6.2, Tauri v2, React 19, react-ts, identifier: `tr.jussi.desktop`
- ✅ Tailwind v4 + @tailwindcss/vite + plugin'ler (store, updater, notification) — Cargo.toml + lib.rs + vite.config.ts güncellendi
- ✅ Login ekranı + JWT token (Tauri store plugin) — `AuthContext.tsx` + `LoginPage.tsx`, token `auth.bin` Store'da
- ✅ 7 sekmeli dashboard: Dilekçe / Şablon / Kontrol / Asistan / Ekonomi / İçtihat / Kasam + Abonelik — `Dashboard.tsx`
- ✅ Dilekçe sekmesi: 6 alan form + SSE ilerleme + polling fallback + 4 sekme sonuç + PDF/Word fetch+blob indir
- ✅ System tray: `tray-icon` feature, pencere kapat=gizle, sol tık=göster, Çıkış menüsü
- ✅ Windows .msi build — `Jussi_0.1.0_x64_en-US.msi` + `Jussi_0.1.0_x64-setup.exe` (NSIS) üretildi
- ⚠ Windows Defender false positive — başlangıçta tanıdık kitleye gönder
- Detaylı görev planı: `docs/superpowers/plans/2026-05-08-tauri-desktop-shell.md`

**Aşama 3 — 4 Modül Ekleme** (4–6 hafta) — `GEÇİŞ KRİTERİ: Her modül gerçek davayla test edildi ✓`
- İçtihat Arama: yargi-mcp wrapper endpoint + arama UI
- Hukuki Asistan: ChromaDB RAG + Llama serbest sohbet + session geçmişi
- Dava Ekonomisi: analiz.jussi.com mantığı FastAPI'ye port (Yahoo Finance + CoinGecko)
- Dilekçe Kontrolü: Katman 1 (HMK prosedürel) + Katman 2 (Anti-Hakim + yargi-mcp stratejik)
- Her modül PDF + Word çıktı

**✅ Aşama 4 — Abonelik Sistemi + Production Auth** — TAMAMLANDI (2026-05-17)
- ✅ PostgreSQL kullanıcı DB + tam JWT auth (`db.py` — users, paddle_subscriptions, job_history)
- ✅ Paddle webhook entegrasyonu — HMAC-SHA256 imza, subscription.activated/updated/cancelled → tier güncelle
- ✅ 4 Tier: Stajyer (ücretsiz/5) / Solo Pro (1.500 TRY/150) / Büro Standard (4.500 TRY/300) / Büro Pro (6.000 TRY/∞)
- ✅ Aylık kullanım takibi + 429 limit koruması; dava geçmişi kayıt
- ✅ Frontend: Dashboard'da tier badge + AbonelikSekmesi (fiyatlandırma + kullanım göstergesi)
- ⚠ VPS deploy: `docker-compose up -d --build` + admin kullanıcı oluşturma + Paddle Dashboard webhook ayarı YET YAPILMADI (kullanıcı yapacak)

**Aşama 5 — Hukuki Uyum + Lansman** (2–3 hafta)
- ✅ Her çıktıda disclaimer: "Bu taslak hukuki tavsiye değildir, avukat kontrolü zorunludur" (PDF/DOCX/frontend)
- ✅ KVKK aydınlatma metni + Avukatlık Kanunu md.35 uyarısı — `OnboardingModal.tsx` (3 adımlı wizard, localStorage flag)
- ✅ Onboarding flow — ilk girişte otomatik gösterilir; footer'dan "KVKK Aydınlatma" ve "Hukuki Uyarı" linkleri her zaman erişilebilir
- ☐ Windows kod imzalama araştırması (EV sertifika ~$300-500/yıl)
- ☐ İlk 10 kullanıcı (en az 5'i ödeme yapıyor)

### 5 Modül
1. **Dilekçe Oluşturucu** — 4 fazlı adversarial pipeline (mevcut) + domain hakimler (6 alan) + İçtihat Agenti (query rewriting + cross-encoder reranking)
2. **İçtihat Arama** — yargi-mcp, Yargıtay/Danıştay/UYAP Emsal
3. **Hukuki Asistan** — ChromaDB RAG + Llama serbest sohbet
4. **Dava Ekonomisi** — TÜFE/faiz/BIST100/Altın/BTC bazlı gerçek değer kaybı raporu (analiz.jussi.com portu)
5. **Dilekçe Kontrolü** — HMK prosedürel (Katman 1) + Anti-Hakim stratejik (Katman 2)

### Domain Hakimler (Dilekçe Modülü)
| Domain | RAG Kaynağı |
|--------|-------------|
| Tüketici | TKHK + Yargıtay 11. HD |
| İş | İş K. + Yargıtay 9. HD |
| Aile | TMK + Yargıtay 2. HD |
| Ticaret | TTK + Yargıtay 11. HD |
| İcra | İİK + Yargıtay 12. HD |
| Ceza | TCK + CMK + Yargıtay ceza daireleri |

### Hedef Kullanıcı — "Emre"
Solo avukat, 34 yaşında, Ankara, İş ve Ticaret Hukuku. Şu an Lexpera + ChatGPT = 4.050 TRY/ay. Satış mesajı: "Jussi Solo Pro ile 1.500 TRY'ye aynı işi yapıyorsun, üstelik içtihat entegre."

### Mevcut Mimari (Aşama 4 sonrası)
- **PostgreSQL** — ✅ users, paddle_subscriptions, job_history (`db.py`, docker-compose postgres servisi)
- **Paddle** — ✅ webhook endpoint (`paddle.py`, `POST /api/paddle/webhook`); checkout linkleri Aşama 5'te aktif
- **Tauri** — ✅ Windows .msi desktop shell; Aşama 5'te auto-updater eklenecek

---

## Sıradaki Özellik Grupları (Aşama 3+)

38 özellik 5 gruba ayrıldı. **Grup A–D tamamlandı.** Kalan: yalnızca Grup E (Gelecek Vizyon, Aşama 4+).

### ✅ Grup A — Arama, Filtreleme & Atıf — TAMAMLANDI
*Modül 2 (İçtihat Arama) güçlendirmesi. Lexpera'ya karşı temel rekabet avantajı.*

| # | Özellik | Açıklama |
|---|---------|----------|
| 1 | **Esas/Karar No ile Doğrudan Arama** | Olay anlatmadan, eldeki spesifik numara ile nokta atışı karar bulma |
| 2 | **Hiyerarşik Filtreler** | Mahkeme türü (Yargıtay/Danıştay/AYM), Daire, Tarih Aralığı filtreleri |
| 3 | **Tıklanabilir Mevzuat Köprüleri** | Karardaki kanun maddesi (TMK m.2) tıklanınca o madde küçük pencerede açılır |
| 4 | **Standart Atıf Kopyalama Butonu** | "Yargıtay 3. HD, T: 14.05.2026, E: 2025/123, K: 2026/456" formatında tek tıkla panoya kopyala |
| 5 | **Cümle Bazlı Kesin Atıf (Dipnot) Sistemi** | Üretilen metnin her cümlesine kaynak içtihat/madde linki — halüsinasyon kanıtı ("EmsalDava modeli") |
| 6 | **İçtihat Geçerlilik ve Soyağacı Analizi** | Emsal kararın üst mahkemece bozulup bozulmadığını otomatik kontrol, uyarı bayrakları |
| 7 | **Mutlak Atıf Bağlantısı ve Halüsinasyon Filtresi** | Her çıkarımın altına ilgili paragraf linki — "Yapay zeka uydurdu mu?" sorusunu ortadan kaldırır |
| 8 | **Çoklu Tur Bağlamsal Muhakeme Diyaloğu** | Önceki soruları ve hukuki bağlamı hafızada tutarak kıdemli avukatla tartışır gibi zincirleme diyalog |

---

### ✅ Grup B — Belge Yönetimi & Dava Kasası — TAMAMLANDI
*Yeni modül. Kullanıcının kararları ve dosyaları saklaması için.*

| # | Özellik | Açıklama |
|---|---------|----------|
| 9 | **Koleksiyonlar (Klasörleme) ve Manuel Notasyon** | "Tahliye Davaları", "İşçi Alacağı" gibi klasörler; karar üstüne not düşme |
| 10 | **Dava Kasası (Workspace/Vault)** | Tauri'de "Yeni Dava Dosyası Aç" — bir davaya ait birden fazla PDF yönetimi |
| 11 | **Kendi Dosyanla Soru-Cevap (Chat with Document)** | Yüklenen evraklar ChromaDB'ye indekslenir; "Bilirkişi raporunda kusur oranı kime verilmiş?" |
| 12 | **Tablo Bazlı Analiz ve Veri Çıkarımı** | Yüzlerce sayfalık dosyadan risk/tutarsızlık → Excel benzeri sıralanabilir Risk Tablosu |
| 13 | **Otomatik Kronoloji ve Zaman Çizelgesi** | Tüm belgeleri okuyarak olayların sırasını saptar, davanın omurgasını kurar |
| 14 | **Çapraz Belge Karşılaştırma ve Tutarsızlık Tespiti** | İki belge versiyonunu veya iki tanık ifadesini karşılaştırıp çelişkileri işaretler |
| 15 | **Karşı Taraf Dilekçesi Analizi ve Zayıflık Tespiti** | PDF dilekçeyi yükle → "Karşı tarafın dayandığı içtihatların zayıf yönleri neler?" raporu |

---

### ✅ Grup C — Dilekçe & Export Güçlendirme — TAMAMLANDI
*Modül 1 (Dilekçe Oluşturucu) ve Modül 5 (Dilekçe Kontrolü) güçlendirmesi.*

| # | Özellik | Açıklama |
|---|---------|----------|
| 16 | **Dilekçe Stüdyosu (Entegre Metin Editörü)** | Notion/Word yerine sistemin kendi içinde çalışan basit metin editörü |
| 17 | **UDF Export (UYAP Formatı)** | Üretilen metni `.udf` formatında indir; FastAPI'de XML dönüşüm scripti |
| 18 | **Parametrik Belge ve Sözleşme Üretimi** | Kullanıcının verdiği kurallara göre sıfırdan sözleşme veya hukuki metin üretimi |
| 19 | **Form Tabanlı Dilekçe Üretimi** | "Davacı / Davalı / Konu / Talep / Mahkeme" formları → garantili şablon uyumlu dilekçe |
| 20 | **Sözleşme İnceleme ve Risk Analizi** | Yüklenen sözleşmeyi Llama ile tara → tek taraflı cezai şartlar, aleyhe maddeler listele |
| 21 | **Yapay Zeka Destekli Doküman Güncelleme** | Paragraf seç + "Bu kısmı daha agresif yaz" → Tauri'de sağ tık AI menüsü |
| 22 | **Bespoke AI (Üslup Öğrenme)** | 3-4 örnek dilekçe yükle → Llama üslup profili çıkarır → yeni dilekçeler bu profile göre |
| 23 | **Modüler Ajan Akışları** | "Sadece Anti-Hakim'i çalıştır" / "Sadece HMK Kontrolü Yap" butonları |
| 24 | **Karşı Taraf Sorgusu ve İtiraz Hazırlığı** | Karşı taraf tanıklarına yöneltilecek stratejik sorular + olası itirazlara cevap taslakları |
| 25 | **Kurumsal Politika ve Şablon Denetimi** | Büronun "kırmızı çizgilerini" gir → her yeni taslak otomatik uygunluk denetiminden geçer |

---

### ✅ Grup D — Takvim, Hesaplama & Küçük Araçlar — TAMAMLANDI
*Düşük karmaşıklık, yüksek kullanıcı değeri. Hızlı teslimat hedefi.*

| # | Özellik | Açıklama |
|---|---------|----------|
| 26 | **Hukuki Hesaplama Araçları (Deterministik)** | Tazminat / dava harcı / yasal faiz / vekalet ücreti — LLM değil, saf Python kodla |
| 27 | **Dava Tarihçesi ve Zamanaşımı Alarmı** | Dilekçe oluşturulunca önemli tarihler listelenir + `.ics` Outlook/Google Calendar dosyası |
| 28 | **Standart Atıf Kopyalama Butonu** | (Grup A md.4 ile örtüşür — oraya bakılacak) |
| 29 | **Doküman Çevirisi (Hukuki Tercüme)** | İngilizce↔Türkçe hukuki sözleşme çevirisi endpoint'i |
| 30 | **Serbest Hukuki Soru-Cevap (Chat) Arayüzü** | Karar aramadan bağımsız; "TMK m.166 nedir?" → Llama makale gibi cevaplar (Modül 3 zaten var) |
| 31 | **Spesifik Dava Türleri İçin Uzman Ajanlar** | İş/Aile/İcra/Gayrimenkul için ayrı system prompt'lı uzman alt-ajanlar |
| 32 | **Güncel Mevzuat/İçtihat Takibi ve Uyarılar** | Arka planda yeni emsal kararlar → "Bu hafta aleyhinize içtihat çıktı" bildirimi |
| 33 | **Çok Dilli Hukuki Destek** | Yabancı dil sözleşme analizi / hukuki terminolojiye uygun çeviri |
| 34 | **Görsel İçtihat Haritalama** | Kararların atıf ilişkisini interaktif ağ grafiği olarak görselleştir |

---

### 🔄 Grup E — Gelecek Vizyon (Aşama 4+) — DEVAM EDİYOR

| # | Özellik | Durum |
|---|---------|-------|
| 35 | **UYAP Chrome Extension** | ✅ TAMAMLANDI — `chrome-extension/` dizini, Manifest V3, content.js + background.js + popup, `/api/kasam/uyap-aktar` endpoint, 42 test |
| 36 | **Mobil Uygulama ve Push Notification** | ✅ TAMAMLANDI (2026-05-17) — `mobile/` Flutter app, 8/8 test, FCM dahil |
| 37 | **Mobil OCR (Cepte Metin Çıkarma)** | ✅ TAMAMLANDI (2026-05-17) — `POST /api/mobil/ocr` (pytesseract tur+eng), Flutter `ocr_screen.dart` + `image_picker`, İçtihat Ara entegrasyonu, 5 test |
| 38 | **Toplu UYAP Evrak Sorgulama** | ✅ TAMAMLANDI (2026-05-17) — 4 endpoint, ARQ job, SSE ilerleme, CSV export, IctihatSekmesi "Toplu Sorgu" sekmesi, 10 test |
| 39 | **Büro Finans ve Ön Muhasebe** | ✅ TAMAMLANDI (2026-05-17) — `finans_db.py` SQLite, 13 endpoint, `FinansSekmesi.tsx` 4 alt sekme |

#### E36 — Mobil Uygulama Detayı

**Backend (FastAPI) — ✅ TAMAMLANDI** (2026-05-16)
- `dava_kasasi_db.py`: `durusmalar` + `fcm_tokenlar` tabloları + 9 CRUD fonksiyonu
- `notifications.py`: Firebase Admin SDK FCM sarmalayıcı (`firebase-admin>=6.0.0,<8.0.0`)
- `app.py`: `POST /api/mobil/fcm-token`, `GET/POST/PUT/DELETE /api/mobil/takvim`, `GET /api/mobil/takvim/sync`
- `jobs.py`: `bildirim_kontrol` ARQ cron job + `WorkerSettings.cron_jobs` (dakikada bir)
- Testler: 64/64 PASSED (`tests/test_mobil_backend.py` + `tests/test_mobil_endpoints.py`)
- Plan: `docs/superpowers/plans/2026-05-16-mobil-backend.md`

**Flutter App (iOS + Android) — ✅ TAMAMLANDI** (2026-05-17)
- Flutter 3.41.9 kurulu: `C:\Users\umutm\Flutter\flutter\bin\flutter.bat`
- Plan: `docs/superpowers/plans/2026-05-16-mobil-flutter.md`
- `mobile/pubspec.yaml`: firebase_core/messaging, flutter_local_notifications, flutter_secure_storage, speech_to_text, http, intl
- `mobile/lib/core/`: `constants.dart` (kApiBase), `api_client.dart` (Bearer + timeout)
- `mobile/lib/auth/`: `auth_service.dart` (JWT + FlutterSecureStorage), `login_screen.dart`
- `mobile/lib/takvim/`: `takvim_service.dart` (Durusma model + CRUD + sync), `takvim_screen.dart`, `durusma_ekle.dart`
- `mobile/lib/ictihat/`: `ictihat_service.dart` (IctihatSonuc + ara()), `ictihat_screen.dart` (STT tr-TR + `baslangicSorgu` param), `ictihat_detay.dart`
- `mobile/lib/notifications/fcm_service.dart`: `FcmService.init(jwtToken)` — kanal kurulum, foreground bildirim, token kayıt + refresh
- `mobile/lib/ocr/`: `ocr_service.dart` (multipart POST /api/mobil/ocr), `ocr_screen.dart` (kamera/galeri + önizleme + İçtihat Ara)
- `mobile/lib/main.dart`: `Firebase.initializeApp()` + `FcmService.init` startup
- `mobile/lib/auth/login_screen.dart`: başarılı girişte `FcmService.init` çağrısı
- `mobile/pubspec.yaml`: `image_picker: ^1.0.0` eklendi (E37)
- `mobile/lib/takvim/takvim_screen.dart` AppBar: sync + OCR (document_scanner) + içtihat arama ikonları
- Testler: 10/10 PASSED (`test/auth_service_test.dart` + `test/takvim_service_test.dart` + `test/ictihat_service_test.dart` + `test/ocr_service_test.dart`)
- Android: `RECORD_AUDIO`, `RECEIVE_BOOT_COMPLETED`, `VIBRATE` izinleri; `google-services` plugin eklendi
- iOS: `NSMicrophoneUsageDescription` + `NSSpeechRecognitionUsageDescription`; `GoogleService-Info.plist` yerleştirildi

**E36 Backend Deploy Notları (VPS'e almadan önce):**
- `FIREBASE_KEY_PATH=/path/to/serviceAccountKey.json` → VPS `.env`'e ekle
- `docker-compose restart worker` — bildirim cron job worker'da çalışır
- Tarihler UTC ISO-8601 olarak gönderilmeli: `2026-06-15T09:00:00` (offset yok)

#### E37 — Mobil OCR — ✅ TAMAMLANDI (2026-05-17)

**Backend (`app.py`, `requirements.txt`, `Dockerfile`):**
- `POST /api/mobil/ocr` — `UploadFile` (JPEG/PNG/WebP, max 10MB); 400 diğer formatlar, 413 >10MB
- Önişlem: Pillow resize (max 1500px) + grayscale + `ImageEnhance.Contrast(x2)`
- `pytesseract.image_to_string(img, lang="tur+eng")`; yanıt: `{"metin": "..."}`
- `requirements.txt`: `pytesseract==0.3.13` eklendi
- `Dockerfile`: `apt-get install tesseract-ocr tesseract-ocr-tur` eklendi
- Testler (`tests/test_mobil_ocr.py`, 3 test): auth, başarılı (mock), desteksiz format

**Flutter (`mobile/`):**
- `mobile/lib/ocr/ocr_service.dart`: `OcrService.gorseldenMetinCikar(Uint8List, dosyaAdi, mimeType)` — multipart POST, 30s timeout
- `mobile/lib/ocr/ocr_screen.dart`: Kamera/Galeri → fotoğraf önizleme → metin alanı → **İçtihat Ara** (baslangicSorgu ile IctihatScreen'e geç) + **Kopyala**
- `mobile/lib/ictihat/ictihat_screen.dart`: `baslangicSorgu` opsiyonel param — otomatik arama tetikler
- `mobile/lib/takvim/takvim_screen.dart`: AppBar'a `Icons.document_scanner` ikonu eklendi
- `mobile/pubspec.yaml`: `image_picker: ^1.0.0`
- Testler (`test/ocr_service_test.dart`, 2 test): başarılı yanıt + hata → null

#### E38 — Toplu UYAP Evrak Sorgulama — ✅ TAMAMLANDI (2026-05-17)

**Backend (`app.py`):**
- `POST /api/ictihat/toplu` — `{"esas_numaralari": [...], "daire": null}`, max 50 numara, ARQ job enqueue eder
- `GET /api/ictihat/toplu/{job_id}` — job durumu (`isleniyor` / `tamamlandi` / `hata`) + sonuç listesi
- `GET /api/ictihat/toplu/{job_id}/events` — SSE ilerleme akışı (`adim` / `bitti` eventleri); Bearer header + `?token=` query param destekler
- `GET /api/ictihat/toplu/{job_id}/csv` — tamamlanmış sorguyu UTF-8 BOM CSV olarak indirir (Excel uyumlu)
- Redis key prefix: `toplu:{job_id}` (dava job'larından `job:{job_id}` ayrı)

**Worker (`jobs.py`):**
- `process_toplu_sorgu(ctx, job_id, esas_numaralari, daire)` — her esas no için `emsal_getir()` çağırır
- Geçersiz format (`YYYY/NNNN` dışı) ve bulunamayan kararlar için `hata` alanı doldurulur, job yine `tamamlandi` biter
- SSE adım mesajı formatı: `[3/10] Sorgulanıyor: 2024/1234`
- `WorkerSettings.functions`'a eklendi

**Frontend (`desktop/src/IctihatSekmesi.tsx`):**
- `type Gorunum` tipine `"toplu"` eklendi
- Tab barına **Toplu Sorgu** sekmesi eklendi (Arama / Koleksiyonlarım / Toplu Sorgu)
- Yeni `TopluSorguPanel` bileşeni (dosya sonunda):
  - Textarea: her satır/virgül/noktalı virgülle ayrılmış esas numaraları
  - Daire filtresi (opsiyonel, tüm daireler varsayılan)
  - Geçerli numara sayısı göstergesi (`X geçerli esas no`)
  - Progress bar + son adım mesajı (SSE tabanlı)
  - Sonuç tablosu: Esas No / Daire / Karar Tarihi / Özet / Kaynak linki
  - Bulunamayan kayıtlarda kırmızı hata mesajı
  - **CSV İndir** butonu (tamamlanınca aktif)

**Testler (`tests/test_toplu_sorgu.py`, 10 test):**
- `test_toplu_basla_bos_liste` — boş liste 400
- `test_toplu_basla_limit_asimi` — 51 numara 400
- `test_toplu_basla_basarili` — job_id döner
- `test_toplu_basla_auth_olmadan` — 401
- `test_toplu_durum_404` — olmayan job 404
- `test_toplu_durum_tamamlandi` — sonuç yapısı doğrulanır
- `test_toplu_csv_isleniyor` — henüz bitmemiş job 409
- `test_toplu_csv_tamamlandi` — CSV içeriği + BOM doğrulanır
- `test_process_toplu_sorgu_gecersiz_format` — geçersiz numaralar hata alanı doldurur
- `test_process_toplu_sorgu_bulunamadi` — 0 sonuç → hata alanı

#### E39 — Büro Finans & Ön Muhasebe — ✅ TAMAMLANDI (2026-05-17)

**Backend:**
- `finans_db.py` — SQLite (`finans.db`), 3 tablo: `muvekkiller`, `gelirler`, `giderler`
- `finans_db.init_db()` — `app.py` lifespan'e eklendi
- 13 endpoint: `GET/POST/PUT/DELETE /api/finans/muvekkiller/{id}`, `/api/finans/gelirler/{id}`, `/api/finans/giderler/{id}`, `GET /api/finans/rapor`, `GET /api/finans/gider-turleri`
- `rapor_ozet()` — tahsilat oranı, net kâr, bekleyen alacak, aylık gelir/gider breakdown (12 ay)
- 8 gider türü: `mahkeme_harci`, `tebligat`, `bilirkisi`, `fotokopi`, `posta`, `tercume`, `yol_konaklama`, `diger`
- Gelir durumları: `beklemede` / `kismi` / `tahsil_edildi` / `iptal`

**Frontend — `desktop/src/FinansSekmesi.tsx`:**
- 4 alt sekme: **Rapor** / **Müvekkiller** / **Gelirler** / **Giderler**
- Rapor: 7 istatistik kartı + aylık özet tablosu (gelir/tahsilat/gider yan yana)
- Müvekkiller: ekle/düzenle/sil + dava sayısı + tahsilat özeti listesi
- Gelirler: vekalet ücreti takibi, durum badge (renkli), müvekkil bağlantısı, tablo görünümü
- Giderler: tür seçici, tarih, fatura var/yok, müvekkil bağlantısı, toplam satırı
- `Dashboard.tsx`: "Finans" sekmesi eklendi (Kasam–Abonelik arası)
