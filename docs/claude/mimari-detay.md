# Jussi — Mimari Detaylar

## Modüler Yapı — moduller/

Her modülün `api_*.py` dosyası bağımsız FastAPI `APIRouter` döndürür; `app.py`'e `include_router()` ile eklenir.

```
moduller/
  # Orijinal 4 modül
  ictihat_motoru/    → yargi_arama.py, notion_yazici.py, varlik_cikarici.py, jussi_mutalaa.py
  dava_ekonomisi/    → veri_getirici.py (Yahoo/CoinGecko), rapor_uretici.py, api_ekonomi.py
  dilekce_kontrolu/  → katman1_prosedur.py (HMK), katman2_strateji.py, api_kontrol.py
  hukuki_asistan/    → rag_arama.py, sohbet_motoru.py, mevzuat_yukleyici.py, api_asistan.py

  # 18 Özellik — Aşama 1-3 (2026-05-21)
  ceviri/            → api_ceviri.py   (A7: 12 dil hukuki çeviri, 70B)
  toplanti/          → api_toplanti.py (A8: Jitsi video konferans, toplanti_db.py)
  risk_skoru/        → api_risk.py     (B5: sözleşme risk analizi, pipeline, /api/risk-skoru)
  celiski/           → api_celiski.py  (A2: belgeler arası çelişki, pipeline)
  adversarial/       → api_adversarial.py (B2: dava simülatörü, pipeline)
  arabuluculuk_koc/  → api_arabuluculuk_koc.py (B6: BATNA/ZOPA, /api/arb-koc/)
  mevzuat_zeka/      → api_mevzuat_zeka.py (B8: etki analizi, /api/mevzuat/etki-analizi)
  skills/            → api_skills.py   (A3: beceri sistemi, /api/skills, skills_db.py)

  _template/         → yeni modül şablonu (api_template.py + README.md)
```

## Pipeline Altyapısı — services/ + tasks/

```
services/
  model_router.py   → task_type → model seçimi (sohbet→70B, analiz/pipeline→R1→Sonnet)
  pipeline_service.py → reasoning_pipeline(prompt, context, task_type, output_format)
                        → R1 sistem promptları + Sonnet formatlama promptları
                        task_type'lar: celiski, adversarial, risk_skoru, arabuluculuk_koc,
                                       kazanma, skill, (genişletilebilir)

tasks/
  pipeline_tasks.py → ARQ @job: run_pipeline_task(job_id, task_type, prompt, context, kullanici)
                      Her task_type için (_GOREV_ACIKLAMALARI) başlangıç/bitiş mesajı
```

**Pipeline çalışma akışı:**
1. Endpoint → `redis_async.enqueue(run_pipeline_task, ...)` → `job_id` döner
2. Frontend `GET /api/skills/calistir/{job_id}` veya modül endpoint'i ile poll eder
3. Worker process → `pipeline_service.reasoning_pipeline()` → Redis'e sonuç yazar

## Büro Profili — buro_profil.py

`buro_profil.py` — Practice Profile kişiselleştirme katmanı. Her kullanıcı/büro için `buro_profil.db` SQLite'a profil saklar:
- Tablo: `buro_profiller` (kullanici PK, buro_adi, uzmanlik_dallari, yargi_bolgesi, kirmizi_cizgiler, uslup_tercihi, guncellendi)
- `dilekce.calistir()` çalışmadan önce aktif kullanıcı profili çekilir; agent sistem prompt'larına prefix olarak enjekte edilir
- `jobs.py`'de `_dilekce_mod.calistir._aktif_kullanici = kullanici` atması ile kullanıcı aktarılır

## Yeni Crewlar (2026-05-19)

### crews/arabuluculuk.py
- `calistir(taraf1, taraf2, anlasmazlik, dal, adim_callback)` → 3 task pipeline
- **basvuru_gorevi** → Arabuluculuk Kanunu md.18/A uyumlu başvuru formu
- **strateji_gorevi** → Müzakere stratejisi ve BATNA analizi
- **tutanak_gorevi** → Olası anlaşma tutanak taslağı
- Endpoint: `POST /api/arabuluculuk`; ARQ job; Redis key prefix `arb:{id}`

### crews/icra.py
- `calistir(alacakli, borçlu, anapara, faiz_baslangic, takip_turu, faiz_turu, bitis_tarihi, adim_callback)` → 2 task pipeline
- **takip_gorevi** → İİK md.58 uyumlu icra takip talebi
- **haciz_gorevi** → Haciz talepnamesi
- `icra_hesap.py`'den `toplam_alacak_hesapla()` + `YASAL_FAIZ_ORANLARI` içe aktarır
- Endpoint: `POST /api/icra`; ARQ job; Redis key prefix `icra:{id}`

## Mevzuat Değişiklik Radar — radar.py (B8 ile genişletildi)

`radar.py` + `radar_db.py` — Resmi Gazete RSS tarayıcısı:
- `radar_calistir()` — günlük ARQ cron job (`jobs.py`'de `radar_kontrol`, her sabah 08:00) tarafından çağrılır
- `madde_esle(baslik, madde)` — regex ile Resmi Gazete başlığını kullanıcının takip listesiyle eşleştirir
- Eşleşme bulunca AI özet üretir, FCM push notification gönderir, `radar_db`'ye kaydeder
- Endpoints: `GET/POST/DELETE /api/radar/takipler`, `GET /api/radar/gecmis`, `GET /api/radar/gecmis-zengin`
- **B8 eklentisi** — `dava_etki_analizi(degisiklik_id, degisiklik, kullanici, davalar)`:
  - litellm 70B (ARQ değil, synchronous) ile her kullanıcının aktif davalarını değişiklikle karşılaştırır
  - JSON: `{etkilenen_davalar: [{dava_id, dava_adi, etki_seviyesi: kritik/onemli/bilgi, etki_aciklama, onerilen_aksiyon}]}`
  - `radar_db.etki_analizi` tablosuna kaydeder; `/api/mevzuat/etki-analizi` endpoint'leri ile okunur

## Belge RAG — belge_rag.py

`belge_rag.py` — Dava Kasası sohbet motoru için ChromaDB-tabanlı belge RAG katmanı. Yüklenen PDF'leri kullanıcı + dava bazında namespace'e indeksler; `BelgeSohbetPanel` (B11) sorgu isteklerini karşılar.

## Diğer Yardımcı DB Modülleri

| Dosya | İçerik |
|-------|--------|
| `koleksiyonlar_db.py` | İçtihat koleksiyonları (klasörler + karar kayıtları) |
| `politika_db.py` | Büro politikaları CRUD (C25 PolitikaSekmesi backend) |
| `uslup_db.py` | Üslup profili + örnekler + **derin_metrik** (argüman sırası/ton/atıf) + `uslup_metrik_gecmisi` evrim tablosu (B9) |
| `skills_db.py` | Beceri sistemi CRUD (A3) — prompt/template/kural tipleri, `hazir_skilllar_yukle()`, soft delete |
| `muvekkil_rapor_db.py` | Müvekkil paylaşım linkleri (B7) — UUID link, şifre, görüntülenme sayacı |
| `toplanti_db.py` | Video konferans toplantı kayıtları (A8) — oda_id, link, süre |
| `icra_hesap.py` | İcra hesaplama yardımcıları — `toplam_alacak_hesapla()`, `YASAL_FAIZ_ORANLARI` dict |
| `notifications.py` | Firebase Admin SDK FCM sarmalayıcı — `bildirim_gonder(token, baslik, govde)` |

## Skills Sistemi — skills_db.py + moduller/skills/ (A3)

- Tablo: `skills` (id, kullanici, ad, aciklama, tip, prompt_sablonu, parametreler JSON, kullanim_sayisi, aktif)
- `tip` değerleri: `"prompt"` (AI pipeline), `"template"` (statik ikame), `"kural"` (büro politikası)
- `_parametre_doldur(sablon, params)` — `{param}` placeholder ikamesi
- `_eksik_parametreler(sablon, verilen)` — regex ile eksik param tespiti
- Execution: template/kural → sync dönüş; prompt → ARQ enqueue (task_type="skill") → job_id → poll `/api/skills/calistir/{job_id}`
- `kullanim_guncelle(skill_id)` — çalıştırıldıkça sayaç artar; liste kullanim_sayisi DESC sıralı

## Yazım DNA'sı — uslup_db.py genişletmesi (B9)

- `derin_metrik` sütunu: `ALTER TABLE ... ADD COLUMN` migration (try/except idempotent)
- `derin_metrik_guncelle(metrik_dict)` — profil güncelle; `metrik_snapshot_kaydet()` — evrim için snapshot
- `metrik_gecmisi()` — son 12 snapshot, `id DESC` sıralı
- Endpoint `POST /api/uslup/derin-analiz`: 70B ile argüman_sirasi/atif_tercihi/ton/kapanış_kalıpları/tekrarlanan_ifadeler çıkarır
- Endpoint `POST /api/uslup/uyum-skoru`: verilen metni profile karşı 0-100 puanlar
- `UslupSekmesi.tsx`: 3 alt sekme (Örnekler / Derin DNA / Uyum Kontrolü)

## Web API — app.py Detayları

FastAPI + **ARQ + Redis** async job queue.

- `_alanlari_birlestir()` → 6 alanı tek `dava_metni` string'ine birleştirir; KVKK anonimleştirme burada uygulanır
- `_bolumler_ayir()` → dossier string'ini `## BÖLÜM \d+ —` regex ile böler; eşleştirme `startswith` değil `in` ile yapılır (DAVA STRATEJİSİ "STRATEJİ" içeriyor ama "STRATEJİ" ile başlamıyor)
- **PDF export:** `/api/dava/{job_id}/pdf` — DejaVuSans font, plain `def` (sync), `redis_sync` client
- **DOCX export:** `/api/dava/{job_id}/docx` — plain `def` (sync), `redis_sync` client
- **SSE:** `GET /api/dava/{job_id}/events` — `sse-starlette`, 1s polling, `job:{job_id}:adimlar` Redis list
- `crew.kickoff()` yalnızca son task'ı döndürür; 4 bölüm `task.output.raw` loop'uyla toplanır

### ARQ + Redis Detayı

- `POST /api/dava` → Redis hash'e yaz (`job:{job_id}`) + ARQ job enqueue
- `jobs.py::process_job()` — worker process'te çalışır, pipeline'ı executor'da koşturur
- `router.py::kickoff(adim_callback=)` — 7 noktada callback çağırır, her adım `job:{job_id}:adimlar` listesine push edilir
- `app.state.redis` (async) — API endpoint'leri; `app.state.redis_sync` (sync) — PDF/DOCX endpoint'leri
- `WorkerSettings.functions`: `[process_job, process_toplu_sorgu, process_arabuluculuk, process_icra]`
- `WorkerSettings.cron_jobs`: `bildirim_kontrol` (dakikada bir) + `radar_kontrol` (her sabah 08:00)
- `WorkerSettings`: `max_jobs=2`, `job_timeout=1200`, `max_tries=1`
- Job TTL: 7 gün (`expire 86400 * 7`)
- Redis key prefix'leri: `job:{id}` (dava), `toplu:{id}` (toplu sorgu), `arb:{id}` (arabuluculuk), `icra:{id}` (icra takip)

### Auth — auth.py

`POST /api/auth/login` → PyJWT token (7 gün geçerli). Tüm `/api/dava` rotaları `Depends(require_auth)` ile korunur.

- **DB tabanlı auth:** `db.py` psycopg2 ThreadedConnectionPool — users, paddle_subscriptions, job_history tabloları
- `check_login` → PostgreSQL'den kullanıcı doğrular; psycopg2 yoksa login reddedilir (hardcoded fallback kaldırıldı — K-3)
- JWT payload'da `tier` alanı: `stajyer` / `solo_pro` / `buro_standard` / `buro_pro`
- `require_auth` → str (username) döner — backward compat; `require_auth_info` → dict (sub+tier) döner
- SSE endpoint Bearer header **ve** `?token=` query param'ı her ikisini kabul eder (EventSource header taşıyamaz)
- Tauri Store'da `auth.bin` (token + username) ve `jussi_tier` (tier) saklanır
- Admin endpoint: `POST /api/admin/kullanici`, `PATCH /api/admin/kullanici/{username}/tier`
- Kullanıcı endpoint'leri: `GET /api/kullanici/ben` (kullanım istatistikleri), `GET /api/kullanici/gecmis`
- Tier limitleri: stajyer=5, solo_pro=150, buro_standard=300, buro_pro=9999 dava/ay (429 HTTP)
- Paddle webhook: `POST /api/paddle/webhook` — HMAC-SHA256 imza doğrulama, subscription event → tier güncelle
- **Self-servis kayıt (kayit.py):** `POST /api/auth/kayit` → Redis'te 15 dk TTL'li
  6 haneli kod + bcrypt şifre hash'i → `POST /api/auth/dogrula` → `deneme` tier'lı
  hesap (`deneme_bitis = +14 gün`) + otomatik JWT. Şifre sıfırlama: `sifre-sifirla-istek`
  / `sifre-sifirla` çifti (hesap varlığı sızdırılmaz; her uç IP başına saatlik sınırlı).
  Deneme süresi bitince `verify_token_tier` istekleri stajyer olarak işler (tembel),
  login kalıcı düşürür.
- **Web uygulaması:** `/app{path}` route'u `web_dist/` içinden SPA fallback ile servis
  eder; Vite `base:"/app/"` (yalnız web build), router web'de `BrowserRouter basename="/app"`.

### KVKK Anonimleştirme — kvkk.py

`anonimize(metin)` fonksiyonu, regex ile 5 PII tipini sırayla maskeler:
1. IBAN (`TR\d{24}`)
2. TELEFON (11 haneli — TC'den önce gelir, yoksa 11 haneli telefon TC regex'e takılır)
3. TC_KIMLIK (`\d{11}`)
4. EMAIL
5. PLAKA

Her eşleşme `[LABEL_01]`, `[LABEL_02]` şeklinde numaralandırılır.

## Desktop UI — desktop/

Tauri v2 + React 19 + Tailwind v4. Tüm frontend kodu `desktop/src/` altında:

**Temel yapı:**
- `App.tsx` — `MemoryRouter` + `AuthProvider` sarmalı; korumalı/açık route'lar
- `AuthContext.tsx` — JWT state yönetimi; token `auth.bin` Tauri Store'da saklanır; `API_BASE = "https://api.jussi.tr"` burada tanımlı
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
- `FinansSekmesi.tsx` — E39: 4 alt sekme (Rapor/Müvekkiller/Gelirler/Giderler)
- `ArabuluculukSekmesi.tsx` — E40: 2 alan form (taraflar + anlaşmazlık + dal), SSE ilerleme, 3 sekme sonuç (Başvuru/Strateji/Tutanak Taslağı); `POST /api/arabuluculuk`
- `IcraSekmesi.tsx` — E41: alacaklı/borçlu/anapara/tarih/tür form, 2 sekme sonuç (Takip Talebi/Haciz Talepnamesi); `POST /api/icra`
- `RadarSekmesi.tsx` — E42: takip listesi CRUD + geçmiş değişiklikler tablosu; `GET/POST/DELETE /api/radar/takipler`, `GET /api/radar/gecmis`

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

**Yeni yardımcı bileşenler (2026-05-19):**
- `ThemeContext.tsx` — `useTheme()` hook; `data-theme` attribute toggle; `localStorage` ile kalıcı; `ThemeProvider` sarmalayıcı
- `TourOverlay.tsx` + `tour-config.ts` — sekme bazlı adım adım onboarding turu; `TUR_ADIMLARI[sekmeId][]` config; step index state + overlay spotlight. Alt-sekme turları: buton `data-tur-tetik="sekme:alt"` taşır, tıklanınca o anahtarın turu bir kez gösterilir (localStorage `jussi_tur_<anahtar>`)

## CSS Design System — index.css (Midnight Counsel)

- Tipografi: `Source Serif 4` (display/başlık) + `Plus Jakarta Sans` (body) — Google Fonts import
- Renk paleti: **lacivert × gümüş × krem × altın** — `color-scheme: dark` varsayılan, `[data-theme="light"]`'ta `color-scheme: light`
- Token grupları: `--bg/--bg-1/--bg-2/--surface*` (admiral lacivert), `--gold*` (antik şampanya), `--silver*` (çelik mavi-gri), `--blue*` (interaktif aksent — odak/buton), `--text` (fildişi krem `#EDE8DF`), `--border-gold/--border-silver/--border-blue`
- **Açık mod input düzeltmesi:** `[data-theme="light"]`'ta `color-scheme: light` zorunlu; yoksa tarayıcı input'ları dark render eder. `input/textarea/select`'te `color-scheme: inherit` + `background-color: var(--surface)` + `color: var(--text)` açıkça set edilmeli. Webkit autofill: `-webkit-box-shadow: 0 0 0 1000px var(--surface) inset !important`
- İlerleme çubuğu: altın→gümüş fill (`--gold-dim → --gold → --silver`) — mavi değil
- Sidebar aktif öge: altın vurgu çubuğu (`::before`) + altın/gümüş gradient arka plan
- Sidebar sağ kenar: `::after` gold→silver→gold gradient çizgi
- Header alt çizgisi: `::after` gold→silver gradient
- Login pills: altın çerçeve/nokta; login köşe braketleri: üst=altın, alt=gümüş

## Rust / Tauri

- `src-tauri/src/lib.rs` — store/notification/opener plugin'leri + system tray (sol tık=göster, X=gizle, Çıkış menüsü); `tray-icon` feature Cargo.toml'da
- Tauri webview origin: dev modda `http://localhost:1420`, production'da `http://tauri.localhost` (Windows) / `tauri://localhost` (macOS) — **tüm bu originler** `app.py` CORS listesinde
- `tauri.conf.json`: productName `Jussi`, pencere 1200×800 (min 900×600), identifier `tr.jussi.desktop`
