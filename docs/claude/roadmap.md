# Jussi — Roadmap & Tamamlanan Özellikler

## Planlar

- `C:\Users\umutm\Downloads\jussi master plan v3.docx` — Güncel master plan (Mayıs 2026) — 5 aşamalı yol haritası
- `docs/superpowers/plans/2026-05-08-tauri-desktop-shell.md` — Aşama 2 Tauri desktop detayları
- `docs/superpowers/specs/2026-05-08-demo-deployment-ve-beta-vizyonu.md` — Onaylanmış tasarım dokümanı

## 5 Aşamalı Yol Haritası

**✅ Aşama 0 — Bug Fix + Stack Migration** — TAMAMLANDI  
**✅ Aşama 1 — VPS Deployment** — TAMAMLANDI (api.jussi.tr şu an down, bkz. deployment.md)  
**✅ Aşama 2 — Tauri Masaüstü Shell** — TAMAMLANDI (.msi build ✓, Windows Defender false positive ⚠)  
**✅ Aşama 3 — 4 Modül Ekleme** — TAMAMLANDI (İçtihat / Asistan / Ekonomi / Dilekçe Kontrolü)  
**✅ Aşama 4 — Abonelik Sistemi + Production Auth** — TAMAMLANDI (2026-05-17)

**Aşama 5 — Hukuki Uyum + Lansman** (devam ediyor):
- ✅ Disclaimer, KVKK aydınlatma metni, OnboardingModal (3 adımlı wizard)
- ☐ Windows kod imzalama (EV sertifika ~$300-500/yıl)
- ☐ İlk 10 kullanıcı (en az 5'i ödeme yapıyor)

### Mevcut Mimari (Aşama 4 sonrası)
- **PostgreSQL** — users, paddle_subscriptions, job_history (`db.py`)
- **Paddle** — webhook endpoint (`paddle.py`, `POST /api/paddle/webhook`)
- **Tauri** — Windows .msi desktop shell; Aşama 5'te auto-updater

### Hedef Kullanıcı — "Emre"
Solo avukat, 34 yaşında, Ankara, İş ve Ticaret Hukuku. Şu an Lexpera + ChatGPT = 4.050 TRY/ay. Satış mesajı: "Jussi Solo Pro ile 1.500 TRY'ye aynı işi yapıyorsun, üstelik içtihat entegre."

## 18 Özellik Geliştirme Planı — Durum (2026-05-21)

### ✅ Aşama 0 — Altyapı (TAMAMLANDI)
- `services/model_router.py`: task_type bazlı model yönlendirme (sohbet→70B, analiz→pipeline)
- `services/pipeline_service.py`: R1→Sonnet async pipeline (skill, celiski, adversarial, risk_skoru vb. task type'ları)
- `tasks/pipeline_tasks.py`: ARQ async pipeline task şablonu
- `moduller/_template/`: yeni modül şablonu (backend + frontend)

### ✅ Aşama 1 — Hızlı Kazanımlar (TAMAMLANDI)
- **A7** Hukuki Çeviri — `moduller/ceviri/api_ceviri.py` + `CeviriSekmesi.tsx` (12 dil, 70B)
- **A8** Video Konferans — `moduller/toplanti/api_toplanti.py` + `VideoKonferansSekmesi.tsx` + `toplanti_db.py`
- **B5** Risk Skoru — `moduller/risk_skoru/api_risk.py` + `RiskSkoruSekmesi.tsx` (TBK/TTK pipeline)
- **B7** Müvekkil Raporu — `muvekkil_rapor_db.py` + `/api/muvekkil-rapor/` endpoint altyapısı

### ✅ Aşama 2 — Orta Zorluk Grup 1 (TAMAMLANDI)
- **A2** Çelişki Tespiti — `moduller/celiski/api_celiski.py` + `CeliskiSekmesi.tsx` (pipeline, çoklu belge)
- **B2** Adversarial Simülatör — `moduller/adversarial/api_adversarial.py` + `AdversarialSekmesi.tsx`
- **B6** Arabuluculuk Koç — `moduller/arabuluculuk_koc/api_arabuluculuk_koc.py` + `ArabuluculukKocSekmesi.tsx` (BATNA/ZOPA)
- **B8** Mevzuat Değişiklik Zekası — `moduller/mevzuat_zeka/api_mevzuat_zeka.py` + `RadarSekmesi.tsx` (etki analizi, dava eşleştirme)
  - `radar_db.py`: `etki_analizi` tablosu + CRUD (`etki_analizi_kaydet`, `etkilenen_davalar` vb.)
  - `radar.py`: `dava_etki_analizi()` — litellm 70B ile dava etkisi (kritik/önemli/bilgi)

### ✅ Aşama 3 — Orta Zorluk Grup 2 (KISMEN TAMAMLANDI)
- **A3** Skills / Beceri Sistemi — `skills_db.py` + `moduller/skills/api_skills.py` + `SkillsSekmesi.tsx`
  - Skill tipleri: `prompt | template | kural`; `hazir_skilllar_yukle()` 4 hazır şablon
  - `_parametre_doldur()` + `_eksik_parametreler()` — `{param}` ikamesi + eksik tespit
  - Pipeline entegrasyonu: prompt skill → ARQ enqueue (task_type="skill"), poll via `/api/skills/calistir/{job_id}`
- **B9** Yazım DNA'sı — `uslup_db.py` genişletildi + `UslupSekmesi.tsx` (3 alt sekme)
  - `derin_metrik` sütun migrasyonu + `uslup_metrik_gecmisi` tablosu
  - `POST /api/uslup/derin-analiz`: argüman sırası, atıf tercihi, ton, kapanış kalıpları vb.
  - `POST /api/uslup/uyum-skoru`: metin → 0-100 uyum skoru (uyumlu/uyumsuz özellikler)
  - `GET /api/uslup/metrik-gecmisi`: evrim takibi için son 12 snapshot
- **B3** UYAP Zeka Katmanı ✅ TAMAMLANDI (2026-05-21)
  - `chrome-extension/content.js`: olay tespiti (yeni_dava/duruşma/karar) + `background.js`: POST `/api/uyap/olay`
  - `moduller/uyap_zeka/api_uyap_zeka.py`: 4 endpoint (olay/aktiviteler/aktivite/durum), auth düzeltildi
  - `uyap_aktivite_db.py`: SQLite aktivite deposu
  - `desktop/src/UyapZekaSekmesi.tsx`: aktivite listesi + rapor görüntüleme
  - Testler: 10/10 PASSED (`test_uyap_zeka.py`), 4/4 PASSED (`test_uyap_aktar.py`)
- **B4** Dava DNA Haritası ✅ TAMAMLANDI (2026-05-22)
  - `dava_dna_db.py`: SQLite DNA deposu (timeline/parties/evidence_map JSON)
  - `moduller/dava_dna/api_dava_dna.py`: 6 endpoint (yukle, olustur, durum, getir, liste, sil), auth+boyut kontrolü eklendi
  - `_auth_kullanici()` fix: `verify_token()` doğrudan string döner (dict değil)
  - Testler: 13/13 PASSED (`tests/test_dava_dna.py`)

### ✅ Aşama 5 — Yüksek Zorluk Grup 2 (TAMAMLANDI)
- **A4** Müvekkil Portalı ✅ TAMAMLANDI (2026-05-21)
  - `muvekkil_db.py`: SQLite (muvekkillerr + muvekkil_davalar + muvekkil_belgeler tabloları)
  - `moduller/muvekkil_portal/api_muvekkil_portal.py`: 13 endpoint (davet, auth/giris, davalar, belgeler, AI asistan, Jinja2 web portal)
  - Magic link JWT: ayrı `rol="muvekkil"` claim, avukat JWT'sinden bağımsız, 30 gün geçerli
  - Web portal: `/portal/giris/{token}` → cookie → `/portal/davalar` + `/portal/dava/{id}` (Tailwind CDN, mobil uyumlu)
  - `desktop/src/MuvekkilPortalSekmesi.tsx`: 3 alt sekme (Müvekkiller/Davalar/Belgeler), davet linki oluştur, belge gönder
  - Testler: 19 test geçiyor
- **A6** E-Tebligat Yönetimi ✅ TAMAMLANDI (2026-05-21)
  - `etebligat_db.py`: SQLite (etebligatlar + etebligat_loglar tabloları), `bekleyen_sureler()` sorgusu
  - `services/etebligat_service.py`: `sure_hesapla()` HMK/İİK 9 kategori, `PttKatmani` stub (PTT_API_KEY yoksa), `ai_siniflandir()` 70B
  - `moduller/etebligat/api_etebligat.py`: 8 endpoint (liste, ekle, getir, isle, bekleyen-sureler, gonder, siniflandir, sure-hesapla)
  - `desktop/src/EtebligatSekmesi.tsx`: 3 sekme (Gelen/Giden/Gönder), `BekleyenUyarilar` üst kartı, renk-kodlu süre badge'leri, AI sınıflandır butonu
  - Testler: 22 geçiyor (5 endpoint + 10 db + 6 süre motoru + 1 skip)

### 🔄 Aşama 4 — Yüksek Zorluk Grup 1 (TAMAMLANDI)
- **A1** Kazanma Olasılığı Analizi ✅ TAMAMLANDI (2026-05-21)
  - `kazanma_db.py`: SQLite tahminler tablosu (UUID PK, tahmin_dogru doğruluk takibi)
  - `moduller/kazanma/api_kazanma.py`: 6 endpoint (analiz/sonuç/kaydet/geçmiş/gerçek-sonuç/doğruluk)
  - `services/pipeline_service.py`: "kazanma" task_type — JSON çıktı (olasilik, güven, faktörler, içtihat)
  - `desktop/src/KazanmaSekmesi.tsx`: SVG arc skoru dairesi, polling, geçmiş ve model doğruluk istatistiği
- **B1** Computable Law Stüdyosu ✅ TAMAMLANDI (2026-05-21)
  - `computable_law_db.py`: SQLite ağaç deposu (dugumler/sonuclar JSON)
  - `moduller/computable_law/api_computable_law.py`: 6 endpoint (analiz, sonuç, listele, getir, değerlendir, sil)
  - `desktop/src/ComputableLawSekmesi.tsx`: React Flow görsel, 3 sekme (Stüdyo/Kütüphane/Değerlendir)
  - `_dava_gec()`: pure Python karar ağacı traversal — evet/hayır sorularla adım adım
- **B10** Büro Zeka Paneli ✅ TAMAMLANDI (2026-05-21)
  - `moduller/buro_zeka/api_buro_zeka.py`: 5 endpoint (ozet, aktivite, ai-insight, sonuç, son-insight)
  - `services/pipeline_service.py`: "buro_zeka" task_type — finans+kazanma+skill+aktivite metrikleri
  - `desktop/src/BuroZekaSekmesi.tsx`: 2 sekme (Dashboard metrikler / AI Koç insight), saglik badge, aksiyonlar listesi
  - Veri kaynakları: `finans_db`, `kazanma_db`, `skills_db`, PostgreSQL `job_history` — hata toleranslı

### Test Durumu (2026-05-21)
165 test geçiyor — test_model_router + test_ceviri + test_risk_skoru + test_muvekkil_rapor + test_celiski + test_adversarial + test_arabuluculuk_koc + test_mevzuat_zeka (20) + test_skills (24) + test_yazim_dna (22) + test_kazanma (20) + test_computable_law (22) + test_buro_zeka (16) + test_muvekkil_portal (19) + test_etebligat (22)

---

## Tamamlanan Özellik Grupları (önceki aşamalar)

### ✅ Grup A — Arama, Filtreleme & Atıf

| # | Özellik |
|---|---------|
| 1 | Esas/Karar No ile Doğrudan Arama |
| 2 | Hiyerarşik Filtreler (mahkeme/daire/tarih) |
| 3 | Tıklanabilir Mevzuat Köprüleri |
| 4 | Standart Atıf Kopyalama Butonu |
| 5 | Cümle Bazlı Kesin Atıf (Dipnot) Sistemi |
| 6 | İçtihat Geçerlilik ve Soyağacı Analizi |
| 7 | Mutlak Atıf Bağlantısı ve Halüsinasyon Filtresi |
| 8 | Çoklu Tur Bağlamsal Muhakeme Diyaloğu |

### ✅ Grup B — Belge Yönetimi & Dava Kasası

| # | Özellik |
|---|---------|
| 9 | Koleksiyonlar (Klasörleme) ve Manuel Notasyon |
| 10 | Dava Kasası (Workspace/Vault) |
| 11 | Kendi Dosyanla Soru-Cevap (Chat with Document) |
| 12 | Tablo Bazlı Analiz ve Veri Çıkarımı |
| 13 | Otomatik Kronoloji ve Zaman Çizelgesi |
| 14 | Çapraz Belge Karşılaştırma ve Tutarsızlık Tespiti |
| 15 | Karşı Taraf Dilekçesi Analizi ve Zayıflık Tespiti |

### ✅ Grup C — Dilekçe & Export Güçlendirme

| # | Özellik |
|---|---------|
| 16 | Dilekçe Stüdyosu (Entegre Metin Editörü) |
| 17 | UDF Export (UYAP Formatı) |
| 18 | Parametrik Belge ve Sözleşme Üretimi |
| 19 | Form Tabanlı Dilekçe Üretimi |
| 20 | Sözleşme İnceleme ve Risk Analizi |
| 21 | Yapay Zeka Destekli Doküman Güncelleme (sağ tık menü) |
| 22 | Bespoke AI (Üslup Öğrenme) |
| 23 | Modüler Ajan Akışları |
| 24 | Karşı Taraf Sorgusu ve İtiraz Hazırlığı |
| 25 | Kurumsal Politika ve Şablon Denetimi |

### ✅ Grup D — Takvim, Hesaplama & Küçük Araçlar

| # | Özellik |
|---|---------|
| 26 | Hukuki Hesaplama Araçları (Deterministik) |
| 27 | Dava Tarihçesi ve Zamanaşımı Alarmı (.ics export) |
| 29 | Doküman Çevirisi (TR↔EN hukuki tercüme) |
| 30 | Serbest Hukuki Soru-Cevap (Chat) Arayüzü |

### ✅ Grup E — Gelecek Vizyon

| # | Özellik | Detay |
|---|---------|-------|
| 35 | UYAP Chrome Extension | `chrome-extension/` Manifest V3, 42 test |
| 36 | Mobil Uygulama + Push Notification | `mobile/` Flutter, FCM, 10 test |
| 37 | Mobil OCR | `POST /api/mobil/ocr` pytesseract tur+eng, 5 test |
| 38 | Toplu UYAP Evrak Sorgulama | 4 endpoint, ARQ job, SSE, CSV export, 10 test |
| 39 | Büro Finans & Ön Muhasebe | `finans_db.py` SQLite, 13 endpoint, `FinansSekmesi.tsx` |
| 40 | Arabuluculuk Asistanı | `crews/arabuluculuk.py` 3 task, `ArabuluculukSekmesi.tsx`, `POST /api/arabuluculuk` |
| 41 | İcra Takip Üreteci | `crews/icra.py` 2 task, `IcraSekmesi.tsx`, `POST /api/icra`, `icra_hesap.py` |
| 42 | Mevzuat Değişiklik Radar | `radar.py`+`radar_db.py` RSS tarayıcı, `RadarSekmesi.tsx`, ARQ cron 08:00 |
| 43 | LLM Model Upgrade | `llm_analiz` → Llama 4 Maverick (GPT-4 class, %69 ucuz), `crews/llms.py` |
| 44 | Mobil HomeScreen | `home_screen.dart` BottomNavigationBar 4 sekme (Takvim/İçtihat/OCR/Profil) |
| 45 | Mobil Profil Ekranı | `profil_screen.dart`+`profil_service.dart`, `GET /api/kullanici/ben` |
| 46 | Dark/Light Mode | `ThemeContext.tsx`, `[data-theme="light"]` CSS, toggle butonu |
| 47 | Onboarding Turu | `TourOverlay.tsx`+`tour-config.ts`, sekme bazlı adım adım rehber |

## Flutter Uygulama Detayları (E36+)

- Flutter 3.41.9 kurulu: `C:\Users\umutm\Flutter\flutter\bin\flutter.bat`
- `mobile/lib/core/`: `constants.dart` (kApiBase), `api_client.dart` (Bearer + timeout)
- `mobile/lib/auth/`: `auth_service.dart` (JWT + FlutterSecureStorage), `login_screen.dart`
- `mobile/lib/home_screen.dart`: `HomeScreen` — `IndexedStack` + `BottomNavigationBar` 4 sekme (Takvim/İçtihat/OCR/Profil); login başarısında `/home` route'una yönlendirilir
- `mobile/lib/takvim/`: `takvim_service.dart`, `takvim_screen.dart`, `durusma_ekle.dart`
- `mobile/lib/ictihat/`: `ictihat_service.dart`, `ictihat_screen.dart` (STT tr-TR + `baslangicSorgu` param), `ictihat_detay.dart`
- `mobile/lib/notifications/fcm_service.dart`: `FcmService.init(jwtToken)`
- `mobile/lib/ocr/`: `ocr_service.dart`, `ocr_screen.dart` (kamera/galeri + İçtihat Ara + `onIctihatAra` callback)
- `mobile/lib/profil/`: `profil_service.dart` (`GET /api/kullanici/ben`), `profil_screen.dart` (kullanım istatistikleri + çıkış)
- Android: `RECORD_AUDIO`, `RECEIVE_BOOT_COMPLETED`, `VIBRATE` izinleri; `google-services` plugin; `applicationId = "com.jussi.app"`; `coreLibraryDesugaring` eklendi
- iOS: `NSMicrophoneUsageDescription` + `NSSpeechRecognitionUsageDescription`
