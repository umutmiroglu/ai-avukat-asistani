# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project: Jus Digitalis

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

## Tests

```bash
pytest tests/ -v                      # tüm testler (13 test)
pytest tests/test_hierarchy.py -v    # YAML doğrulama testleri
pytest tests/test_router.py -v       # router + iki aşamalı routing testleri
pytest tests/test_dilekce.py -v      # dilekce crew testleri
pytest tests/test_app.py -v          # app.py form parsing ve endpoint testleri
```

## Architecture

`council.py` / `app.py` → `router.py` (orkestratör) → altı ayrı CrewAI crew:

```
council.py / app.py (web)
  └── Router.kickoff(dava_metni)
        ├── crews/rotalama_bas.py   → Baş Hakim (70B): dal tespiti
        ├── crews/rotalama_alt.py   → Alt Hakim (70B): alt_dal tespiti
        │     └── [Kullanıcı onayı]
        ├── crews/yargilama.py      → İlk Derece Hakim + 2 Avukat (70B)
        │     └── MevzuatAramaAraci (ChromaDB) + yargi-mcp (Yargıtay/UYAP)
        ├── crews/inceleme.py       → Alt Hakim (70B): ONAYLA / BOZ
        │     └── [BOZ → yargilama tekrar, max 2 kez]
        ├── crews/nihai.py          → Baş Hakim taslak + Anti-Hakim itiraz → kilitli hüküm
        │     └── MevzuatAramaAraci (ChromaDB) + yargi-mcp
        └── crews/dilekce.py        → Hukuki Dossier Uzmanı (70B)
              → 4 bölümlü Hukuki Dossier (Analiz / Dilekçe / Strateji / Emsal)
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
llm_analiz = LLM(model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo", temperature=0.2)
```

- Tüm crewlar Together AI Llama-3.3-70B kullanır.
- Together AI'da yalnızca **2 serverless model** var: `Qwen/Qwen2.5-7B-Instruct-Turbo` ve `meta-llama/Llama-3.3-70B-Instruct-Turbo`. Diğerleri dedicated endpoint gerektirir → hata verir.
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

### Web UI — app.py

FastAPI + in-memory job store (`_jobs` dict) + background thread.

- **6 alan form:** `davaci`, `davali`, `olay_ozeti`, `talep`, `deliller`, `karsi_taraf_argumanlari`
- `_alanlari_birlestir()` → 6 alanı tek `dava_metni` string'ine birleştirir
- `_bolumler_ayir()` → dossier string'ini `## BÖLÜM \d+ —` regex ile böler; eşleştirme `startswith` değil `in` ile yapılır (DAVA STRATEJİSİ "STRATEJİ" içeriyor ama "STRATEJİ" ile başlamıyor)
- **4 sekme çıktı:** Analiz · Dilekçe · Strateji · Emsal Kararlar
- **PDF export:** `/api/dava/{job_id}/pdf` — `C:\Windows\Fonts\arial.ttf` ile Unicode Türkçe desteği
- `crew.kickoff()` yalnızca son task'ı döndürür; 4 bölüm `task.output.raw` loop'uyla toplanır

### Config-Driven Hiyerarşi

`config/hierarchy.yaml` tüm dal/alt-dal/hakim/kanun tanımlarını içerir. Yeni hukuk dalı eklemek için yalnızca YAML düzenlenir, Python koduna dokunulmaz.

### Boz Döngüsü

`router.py`'de `MAX_RETRY = 2`. İnceleme "BOZ" dönerse yargılama yeniden çalışır; max deneme aşılsa bile nihai aşamaya geçilir.

## Coding Rules

- **Indentation: 4 spaces only — never tabs.**
- `allow_delegation=False` on all agents — keeps adversarial flow deterministic.
- Do not hardcode the API key; always read from `.env` via `load_dotenv()`.
- Agents are defined **inside** `calistir()` functions — not at module level.
- `time.sleep()` kullanma — Together AI'da rate limit yok, tüm `_bekle()` fonksiyonları `pass`.

## Deployment — Demo (Aşama 1a)

Demo Cloudflare Tunnel üzerinden internete açıldı (2026-05-08):

```powershell
# Terminal 1 — uvicorn başlat
uvicorn app:app --port 8080

# Terminal 2 — tunnel başlat (C:\tools\cloudflared.exe indirilmiş olmalı)
& "C:\tools\cloudflared.exe" tunnel --url http://localhost:8080
```

Her oturumda URL değişir (`xxxx.trycloudflare.com`). Kalıcı URL için Aşama 1b (VPS) gerekir.

Sonraki adımlar: `docs/superpowers/plans/2026-05-08-demo-deployment.md` — Task 5'ten itibaren (VPS kurulumu).

## Deployment — VPS (Aşama 1b) — DEVAM EDİYOR

Docker altyapısı hazır (2026-05-08), VPS kurulumu bekliyor:

- `requirements.txt` — oluşturuldu (347 satır, chromadb 1.5.9 ✓)
- `Dockerfile` — python:3.11-slim, chromadb pin satırı dahil
- `.dockerignore` — chroma_db/ ve .env hariç, fonts/ ve mevzuat/ dahil
- `docker-compose.yml` — chroma_data named volume, mevzuat/ read-only mount
- `.env.example` — TOGETHERAI_API_KEY + OPENAI_API_KEY=NA + JWT_SECRET şablonu

**VPS kararı (2026-05-09):** Cenuta (Türkiye DC, x86_64). Oracle (ARM riski + instance reclaim) ve Hetzner (Türkiye'den erişim sorunu) değerlendirildi, Cenuta'ya karar verildi. Sunucu satın alındı, kurulum bekleniyor.

**Sıradaki adım:** Cenuta sunucusu kurulunca IP + OS bilgisi ile Task 5'e devam.
Plan: `docs/superpowers/plans/2026-05-08-demo-deployment.md` Task 5.

## Planlar

- `docs/superpowers/plans/2026-05-08-demo-deployment.md` — Aşama 1a (bitti) + Aşama 1b VPS/Cenuta (Task 5'ten devam)
- `docs/superpowers/plans/2026-05-08-tauri-desktop-shell.md` — Aşama 2 Tauri desktop (9 task, henüz başlanmadı)
- `docs/superpowers/specs/2026-05-08-demo-deployment-ve-beta-vizyonu.md` — Onaylanmış tasarım dokümanı

## Roadmap Context

- **Tamamlandı:** İki aşamalı routing, ChromaDB RAG, yargi-mcp entegrasyonu, Together AI geçişi, Web/API 6-alan form, 4 sekme çıktı + PDF export, 4 bölümlü Hukuki Dossier, emsal Python-driven arama, Word (.docx) export, DejaVuSans font (cross-platform), Cloudflare Tunnel demo (Aşama 1a), Docker altyapısı (requirements.txt + Dockerfile + docker-compose)
- **Devam Eden (Aşama 1b):** Cenuta VPS kurulumu (Türkiye DC) — Docker + Nginx + SSL — sunucu satın alındı, kurulum bekleniyor
- **Sıradaki (Aşama 2):** Tauri masaüstü shell — plan yazıldı, Aşama 1b bittikten sonra başlanacak
- **Gelecek:** 4 modül (İçtihat/Asistan/Ekonomi/Dilekçe Kontrolü), abonelik sistemi, KVKK Presidio, lansman
