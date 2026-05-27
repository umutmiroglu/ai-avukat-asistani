# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project: Jussi

An autonomous AI legal council for Turkish law, built on CrewAI's multi-agent framework. Takes a 6-field case form, routes through sequential AI agents arguing opposing positions, produces a 4-section Hukuki Dossier (analysis, petition, strategy, precedents).

## Environment Setup

API anahtarları `.env` dosyasından otomatik yüklenir:

```
TOGETHERAI_API_KEY=tgp_v1_...
```

**KRİTİK:** `crewai` her güncellemede `chromadb`'yi 1.1.1'e düşürür. `pip install crewai*` sonrası mutlaka:
```bash
pip install "chromadb>=1.3.5,<2.0.0"
```
Aksi hâlde `pyo3_runtime.PanicException` ile sessizce çöker.

**KRİTİK — Windows ChromaDB HNSW:** Proje yolu `ai-avukat-asistanı` içindeki `ı` harfi ChromaDB'nin Rust backend'inde HNSW index yazımını kırıyor. `.env`'e şu satır zorunlu:
```
CHROMA_PATH=C:/chroma_jussi
```
`veri_yukleyici.py` başında `load_dotenv()` çağrılır (CHROMA_YOLU set edilmeden önce). `crews/tools.py` de aynı env var'ı okur.

The code sets `OPENAI_API_KEY=NA` automatically — do not remove this.

## Running the System

```bash
python veri_yukleyici.py   # İlk kurulumda ChromaDB indeksleme (tek seferlik)
python council.py          # CLI — interaktif
uvicorn app:app --port 8080  # Web API

# Desktop (Tauri):
cd desktop && npm run tauri dev    # geliştirme
cd desktop && npm run tauri build  # Windows .msi

# Testler:
pytest tests/ -v
cd mobile && flutter test
```

## Architecture

`council.py` / `app.py` → `router.py` → 6 CrewAI crew:

```
Router.kickoff(dava_metni)
  ├── crews/rotalama_bas.py   → Baş Hakim (70B): dal tespiti
  ├── crews/rotalama_alt.py   → Alt Hakim (70B): alt_dal tespiti
  ├── crews/yargilama.py      → İlk Derece Hakim + 2 Avukat (Maverick) + ChromaDB + yargi-mcp
  ├── crews/inceleme.py       → Alt Hakim: ONAYLA / BOZ [max 2 retry]
  ├── crews/nihai.py          → Baş Hakim taslak + Anti-Hakim itiraz → kilitli hüküm
  └── crews/dilekce.py        → 4 bölümlü Hukuki Dossier + Harvey atıf haritası

Bağımsız crewlar:
  ├── crews/arabuluculuk.py  → 3 task: Kanun md.18/A başvurusu + BATNA stratejisi + anlaşma tutanağı
  └── crews/icra.py          → 2 task: İİK md.58 icra takip talebi + haciz talepnamesi
                               (icra_hesap.py'den toplam_alacak_hesapla() + YASAL_FAIZ_ORANLARI kullanır)
```

### LLM Stratejisi — crews/llms.py

```python
llm_triage = LLM(model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo", temperature=0.1)
llm_analiz = LLM(model="together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8", temperature=0.2)
```

- `llm_analiz` → **Llama 4 Maverick** (GPT-4 class, %69 ucuz input vs 70B) — 2026-05-18 itibarıyla
- Model adı değişirse **yalnızca `crews/llms.py`'e** dokunulur.
- LiteLLM prefix: `together_ai/` (alt çizgiyle, tire değil).
- `_bekle()` tüm crewlarda `pass` — Together AI'da rate limit yok.
- Qwen-7B → birden fazla tool call → Instructor hatası. Triage için de 70B kullan.

### RAG — ChromaDB

`crews/tools.py` → `MevzuatAramaAraci` (CrewAI `BaseTool`):
- `all-MiniLM-L6-v2` embedding, singleton `_get_db()`, `./chroma_db/` dizini
- Yeni PDF: `mevzuat/<dal>/` → `python veri_yukleyici.py`

### yargi-mcp

`router.py` MCP bağlantısını tek seferlik açar (`_yargi_mcp_baglanti()`); `yargi_araclar` listesi `yargilama`, `nihai`, `dilekce` crew'larına iletilir. Bağlantı kesilirse fallback: yalnızca ChromaDB.

`dilekce.py`'de emsal araması Python kodu yapar (LLM'e bırakılmaz):
- `_sorgular_olustur()` — regex ile 3 sorgu üretir
- `_emsal_onceden_ara()` — `bedesten.run(sorgu)` doğrudan çağırır

### İki Aşamalı Routing

1. `rotalama_bas.py` → `dal` belirler
2. `rotalama_alt.py` → `alt_dal` belirler

`_normalize_anahtar()` her iki dosyada: `"anahtar: açıklama"` biçimindeki kirlenmiş değerleri temizler.

### Boz Döngüsü

`router.py`'de `MAX_RETRY = 2`. `IncelemeOutput` 5 alan: `karar`, `gerekce`, `yapisal_sorunlar`, `analiz_eksiklikleri`, `usul_ihlalleri`. BOZ dönünce 3 liste `"; "` ile birleştirilir → `yargilama.calistir(inceleme_gerekce=...)` yeniden çağrılır.

### Config-Driven Hiyerarşi

`config/hierarchy.yaml` — tüm dal/alt-dal/hakim/kanun tanımları. Yeni dal eklemek için yalnızca YAML düzenlenir.

### Web API Özet — app.py

- 6 alan form: `davaci`, `davali`, `olay_ozeti`, `talep`, `deliller`, `karsi_taraf_argumanlari`
- ARQ + Redis job queue; SSE: `GET /api/dava/{job_id}/events`
- `_bolumler_ayir()`: `## BÖLÜM \d+ —` regex, eşleştirme `in` ile (startswith değil)
- PDF/DOCX export: plain `def` (sync), `redis_sync` client

## Coding Rules

- **Indentation: 4 spaces only — never tabs.**
- `allow_delegation=False` tüm agentlarda.
- API key'i hardcode etme; `.env` + `load_dotenv()`.
- Agentlar `calistir()` içinde tanımlanır — modül düzeyinde değil.
- `time.sleep()` kullanma.

## Genel Durum (2026-05-27)

| Bileşen | Durum |
|---------|-------|
| Backend testleri (`pytest tests/`) | ✅ 572 passed, 13 skipped (LLM kalite — kredi/endpoint), 4 skipped (diğer) |
| Flutter testleri (`flutter test`) | ✅ 12/12 PASSED |
| VPS `api.jussi.tr` | ✅ AYAKTA — son deploy 2026-05-27 |
| Desktop `.msi` | ✅ `Jussi_0.1.0_x64_en-US.msi` üretildi |
| **Güvenlik Denetimi** | ✅ TÜM P0+P1 KAPATILDI — Beta lansmanı hazır |
| **P2 Teknik Borç** | ✅ TAMAMLANDI (2026-05-24) |
| **A5 WhatsApp AI** | ✅ TAMAMLANDI — sadece Meta API credentials kaldı |
| **Frontend Testler** | ✅ 75+ Vitest smoke test (27 sekme) |
| **Chrome Ext Testler** | ✅ 30 Jest test (content.js + background.js) |
| **ChromaDB RAG** | ✅ 10.463 parça — 8 hukuk dalı + İş Kanunu 4857 eklendi |
| **hierarchy.yaml** | ✅ 8 dal (önceki: 2) — İş/Aile/Ceza/Borçlar/İcra/İdare/Usul eklendi |
| **Pipeline E2E** | ✅ is_hukuku → isse_iade davası başarıyla tamamlandı |
| **llm_analiz** | ✅ Qwen3-235B-A22B-Instruct-2507-tput (serverless, 235B MoE) |
| **Modül Banner Animasyonu** | ✅ TAMAMLANDI (2026-05-27) — tüm 27 sekme + alt-sekmeler |
| **PostgreSQL Günlük Yedek** | ✅ TAMAMLANDI (2026-05-27) — VPS cron 02:00, 14 gün saklama |

### Son Oturumda Tamamlananlar (2026-05-27)

- ✅ `desktop/src/BannerContext.tsx` — yeni context: `goster(label, aciklama, Icon?)` + `key` trick animasyon reset
- ✅ `desktop/src/Dashboard.tsx` — `ModulBanner` bileşeni, `BannerProvider` sarmalayıcı, `useEffect` sekme geçişi
- ✅ `desktop/src/index.css` — `.modul-banner` 4.5s animasyon, altın üst-çizgi, shimmer, z-index 50
- ✅ 13 sekmesi dosyası — `useModulBanner()` + alt-sekme `goster()` çağrıları (tüm modüller)
- ✅ `desktop/src/AuthContext.tsx` — `VITE_API_BASE` env override (dev → production API yönlendirme)
- ✅ `app.py` — login rate limiter fail-open (Redis yokken 500 hatası vermez)
- ✅ `mevzuat/is_hukuku/IK_4857.pdf` — İş Kanunu RAG'a eklendi, 10.463 parçaya çıkıldı
- ✅ VPS deploy — `git pull` + `docker restart`, `api.jussi.tr` canlı
- ✅ `/opt/scripts/backup_jussi_db.sh` — VPS cron aktif, her gece 02:00, 14 gün saklama

**Pipeline Hata Düzeltmeleri (2026-05-25):**
- ✅ `crews/tools.py` — `sanitize_mcp_tools`: sarmalama yerine `_run` instance patch; `args_schema` korunur (LLM doğru argüman adlarını görür), istisnalar yakalanır
- ✅ `crews/yargilama.py` + `nihai.py` — `max_iter=8`; sonsuz araç-deneme döngüsü sınırlandırıldı
- ✅ `crews/dilekce.py` — `crew.kickoff()` etrafına `StackDepthExceededError` yakalama; kısmi çıktı korunur
- ✅ `crews/llms.py` — `llm_analiz` = Qwen3-235B-A22B-Instruct-2507-tput (Maverick dedicated → serverless geçişi)

**RAG & Routing (önceki oturum):**
- ✅ `config/hierarchy.yaml` — 2 → 8 dal: `is_hukuku`, `aile_hukuku`, `ceza_hukuku`, `borclar_hukuku`, `icra_hukuku`, `idare_hukuku`, `usul_hukuku` eklendi
- ✅ `mevzuat/` klasör yapısı — 9 PDF (TMK/TBK/TCK/İİK/TTK/HMK/Anayasa/İYUK/TKHK) dal alt-dizinlerine taşındı
- ✅ ChromaDB 10.266 parça indekslendi — `C:/chroma_jussi` (ASCII path)
- ✅ Windows HNSW fix: `veri_yukleyici.py`'e `load_dotenv()` erken çağrı + `CHROMA_PATH` env var
- ✅ `crews/tools.py` — `CHROMA_YOLU` artık `CHROMA_PATH` env var'ından okunuyor

**CrewAI StackDepthExceededError — Kök Neden:**
- `_handle_execution_error` → `execute_task` → `_handle_execution_error` sonsuz döngü (CrewAI bug)
- Düzeltme: (1) araç hataları exception yerine string döndürür, (2) `max_iter=8` döngüyü keser, (3) `StackDepthExceededError` yakalanır kısmi çıktı korunur

### Son Oturumda Tamamlananlar (2026-05-24)

**P2 Teknik Borç:**
- ✅ `moduller/finans/finans_db.py` — f-string SQL → allowlist frozenset (`_MUVEKKIL_IZIN` vb.)
- ✅ `tests/test_yargilama.py` — 18 test (crew yapısı, BOZ gerekçe, MCP, allow_delegation)
- ✅ `tests/test_nihai.py` — 17 test (2 agent + 3 task, BOZ inject, adapter.stop cleanup)
- ✅ `desktop/vitest.config.ts` + `desktop/src/test/` — 27 sekme smoke test (75+ test)

**A5 WhatsApp AI Asistanı:**
- ✅ `moduller/whatsapp/api_whatsapp.py` — 9 endpoint, HMAC-SHA256, IDOR koruması, KVKK
- ✅ `moduller/whatsapp/whatsapp_db.py` — 3 tablo: wa_konusmalar, wa_mesajlar, wa_ayarlar
- ✅ `desktop/src/WhatsAppSekmesi.tsx` — 2 panel layout, AI öneri onay kutusu, polling
- ✅ async fix: `_ai_onerisi_uret` → `asyncio.to_thread()` (blocking sync → thread pool)
- ✅ `jobs.py` — `whatsapp_mesaj_temizle` cron (ayın 1'i, 03:00)
- ⚠️ **Kalan:** Meta Business API credentials (business.facebook.com — ~15 dk)

**Proje Yapısı:**
- ✅ 19 root dosyası `moduller/` altına taşındı (`git mv` ile, history korundu)
- ✅ Chrome Extension Jest test suite — 30 test

**Test Altyapısı:**
- ✅ `tests/conftest.py` — `_stub_crewai` gerçek crewai yüklüyse import eder
- ✅ `tests/conftest.py` — `_auto_skip_llm_errors` fixture: litellm credit/dedicated endpoint → skip
- ✅ `services/model_router.py` — `BadRequestError`'da retry yapılmaz (fatal hata)

### Modül Dosya Konumları (2026-05-24 sonrası)

Root'tan `moduller/` altına taşınan dosyalar:
```
moduller/dava_kasasi/    ← belge_rag.py, dava_kasasi_db.py
moduller/buro_profil/    ← buro_profil.py
moduller/computable_law/ ← computable_law_db.py
moduller/dava_dna/       ← dava_dna_db.py
moduller/etebligat/      ← etebligat_db.py
moduller/finans/         ← finans_db.py
moduller/icra/           ← icra_hesap.py
moduller/kazanma/        ← kazanma_db.py
moduller/ictihat_motoru/ ← koleksiyonlar_db.py
moduller/muvekkil_portal/← muvekkil_db.py, muvekkil_rapor_db.py
moduller/dilekce_kontrolu/← politika_db.py, uslup_db.py
moduller/mevzuat_zeka/   ← radar.py, radar_db.py
moduller/skills/         ← skills_db.py
moduller/toplanti/       ← toplanti_db.py
moduller/uyap_zeka/      ← uyap_aktivite_db.py
moduller/whatsapp/       ← whatsapp_db.py, api_whatsapp.py (YENİ — A5)
```

**✅ P0 Güvenlik Bulguları — Tümü kapatıldı (2026-05-19):**
- ✅ KRİTİK-0 — API key'ler rotate edildi, git geçmişi temizlendi
- ✅ K-1 IDOR — Job endpoint sahiplik kontrolü eklendi
- ✅ K-3 Hardcoded credentials — `auth.py` fallback kaldırıldı
- ✅ K-4 Auth-free endpoint'ler — 8 endpoint'e `require_auth` eklendi
- ✅ K-6 Dev araçları — `requirements.txt`'ten çıkarıldı
- ✅ DevOps — `USER appuser` + Redis `requirepass` eklendi

### Açık Görevler (kod dışı)

| Görev | Açıklama |
|-------|----------|
| ✅ VPS kurtarma | Tamamlandı 2026-05-24 |
| ✅ PostgreSQL yedek | Tamamlandı 2026-05-27 — `/opt/scripts/backup_jussi_db.sh` cron aktif |
| Meta WhatsApp API | business.facebook.com → token + phone_id + verify_token + app_secret → `.env` |
| EV Kod İmzalama | Windows Defender false positive — ~$300-500/yıl |

## Deployment

**VPS:** `https://api.jussi.tr` — ✅ AYAKTA (2026-05-24 kurtarıldı)  
**Desktop:** Windows `Jussi_0.1.0_x64_en-US.msi` üretildi

@docs/claude/deployment.md

## Güvenlik & Pre-Launch Aksiyon Planı

@docs/claude/guvenlik.md

## Mimari Detaylar

@docs/claude/mimari-detay.md

## Roadmap & Tamamlanan Özellikler

@docs/claude/roadmap.md

## 19 Özellik Geliştirme Planı

Tüm 19 özellik tamamlandı (A5 WhatsApp dahil — 2026-05-24). Detaylar roadmap.md içinde.
