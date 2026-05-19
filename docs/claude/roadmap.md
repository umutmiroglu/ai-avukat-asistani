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

## Tamamlanan Özellik Grupları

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
