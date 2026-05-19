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

## Genel Durum (2026-05-19)

| Bileşen | Durum |
|---------|-------|
| Backend testleri (`pytest tests/`) | ✅ 161/161 PASSED, 3 skipped |
| Flutter testleri (`flutter test`) | ✅ 12/12 PASSED |
| VPS `api.jussi.tr` | ⚠️ DOWN — kurtarma: SSH → git pull → docker-compose build --no-cache api worker → up -d |
| Desktop `.msi` | ✅ `Jussi_0.1.0_x64_en-US.msi` üretildi |
| Son pull | 2026-05-19 — E40-E47 (Arabuluculuk/İcra/Radar/Maverick/HomeScreen/Profil/Dark-Light/Tour) |
| **Güvenlik Denetimi** | ⚠️ Beta lansmanına hazır değil — 5 P0 bulgu kapatılmalı (bkz. guvenlik.md) |

**P0 Açık Güvenlik Bulguları (beta öncesi zorunlu):**
- **KRİTİK-0** — `.env` gerçek API key'leri git'te açıkta — Groq/Gemini/TogetherAI derhal rotate edilmeli
- **K-1 IDOR** — Job endpoint'leri sahiplik doğrulaması yapmıyor (`app.py`)
- **K-3 Hardcoded credentials** — `auth.py` fallback `jussi/jussi2026` kaldırılmalı
- **K-4 8 auth-free endpoint** — `api_kontrol.py`, `api_asistan.py`, `api_ekonomi.py`, `yargi_arama.py`'a `Depends(require_auth)` ekle (`/ictihat/mutalaa` dahil)
- **K-6 Dev araçları production'da** — `open-interpreter`, `debugpy`, `jupyter` vb. `requirements.txt`'ten çıkar
- **DevOps** — Dockerfile `USER appuser` + Redis `requirepass` ekle
- **App.tsx:10** — Dev mode auth bypass production build'de aktif kalabilir, kaldır

Detaylı düzeltme kılavuzu: `@docs/claude/guvenlik.md`

## Deployment

**VPS:** `https://api.jussi.tr` — ⚠️ down (kurtarma: SSH → git pull → docker-compose build --no-cache api worker → up -d)  
**Desktop:** Windows `Jussi_0.1.0_x64_en-US.msi` üretildi

@docs/claude/deployment.md

## Güvenlik & Pre-Launch Aksiyon Planı

@docs/claude/guvenlik.md

## Mimari Detaylar

@docs/claude/mimari-detay.md

## Roadmap & Tamamlanan Özellikler

@docs/claude/roadmap.md
