# Self-Servis Web Beta — Tasarım Dokümanı

**Tarih:** 2026-07-07
**Durum:** Onaylandı (brainstorming) → plan aşamasına geçiliyor
**Amaç:** "İlk 10 kullanıcı" hedefinin önündeki huni darboğazını kaldırmak.

## Problem

Bugünkü edinim hunisi: landing'deki "BETA'YA BAŞVUR" butonu `mailto:info@jussi.tr`
açıyor → hesap admin endpoint'iyle manuel açılıyor → avukat imzasız `.msi` indirip
Windows Defender uyarısını aşmak zorunda. Self-servis kayıt yok, tarayıcıdan
deneme imkânı yok.

## Çözüm Özeti

Avukat `jussi.tr` → kayıt formu → e-posta doğrulama → **tarayıcıda çalışan tam
uygulama** ile 14 gün ücretsiz deneme. Landing'in mevcut vaadi ("14 gün ücretsiz
deneyin. Kredi kartı gerekmez.") birebir karşılanır.

Kullanıcı kararları (brainstorming):
- Odak: lansman & ilk kullanıcılar
- Darboğaz çözümü: self-servis web beta (kayıt + tarayıcı uygulaması)
- Kapsam: **tam uygulama** (27 sekme) + tier limitleri ile maliyet kontrolü
- Deneme modeli: **14 gün tam deneme**, süre sonunda stajyer kotasına düşüş
- Barındırma: **tek origin** — statik build FastAPI'den servis edilir
- Build dağıtımı: **Docker multi-stage** (Node builder aşaması)

## Bölüm 1 — Backend: Kayıt + Deneme Modeli

### 1.1 Veri modeli (`db.py`)
- `users` tablosuna idempotent migration (mevcut `ALTER TABLE ... try/except`
  kalıbıyla): `email TEXT UNIQUE`, `deneme_bitis TIMESTAMPTZ NULL`.
- Yeni tier değeri: `deneme`. `app.py` tier-limit sözlüğüne `deneme: 25`
  (dava/ay; 14 günlük pencerede fiilî tavan).

### 1.2 Kayıt akışı (`auth.py` + yeni `services/eposta.py`)
- `POST /api/auth/kayit` — e-posta + şifre. 6 haneli doğrulama kodu üretilir,
  Redis'e 15 dk TTL ile yazılır, e-postayla gönderilir. Kullanıcı adı = e-posta.
- `POST /api/auth/dogrula` — e-posta + kod. Doğruysa: hesap oluşturulur
  (`tier='deneme'`, `deneme_bitis = now() + 14 gün`), JWT dönülür → otomatik
  giriş. Kayıttan uygulamaya geçiş saniyeler içinde.
- **Şifre sıfırlama v1'e dahil:** `POST /api/auth/sifre-sifirla-istek`
  (kod e-postayla) + `POST /api/auth/sifre-sifirla` (kod + yeni şifre). Aynı
  kod-gönderme altyapısını kullanır.
- `services/eposta.py`: tek `gonder(alici, konu, govde)` fonksiyonu.
  `EPOSTA_API_KEY` env tanımlıysa Brevo API'sine POST (ücretsiz 300 mail/gün);
  tanımlı değilse kod `logger.info` ile loglanır (yerel geliştirme çalışır).
  E-posta şablonu v1'de düz metin.
- Kötüye kullanım: kayıt/doğrulama/sıfırlama endpoint'leri mevcut
  `RateLimitMiddleware`'e eklenir (IP başına saatlik sınır). Tek kullanımlık
  e-posta domain engeli v1'de YOK (YAGNI).

### 1.3 Deneme bitişi — tembel düşürme (cron yok)
- JWT payload'una `deneme_bitis` alanı eklenir.
- `require_auth_info`: `tier == "deneme"` ve süre geçmişse istek **stajyer**
  olarak işlenir; bir sonraki login'de DB'deki tier kalıcı olarak `stajyer`
  yapılır.
- Paddle'a dokunulmaz — abonelik alınırsa webhook tier'ı zaten yükseltiyor.

### 1.4 Testler
`tests/test_kayit.py`: kayıt/doğrulama mutlu yol, mükerrer e-posta, yanlış/süresi
geçmiş kod, süresi dolmuş denemenin stajyer'e düşmesi, şifre sıfırlama akışı.

## Bölüm 2 — Frontend + Servis

### 2.1 Depolama soyutlaması (`desktop/src/storage.ts` — yeni)
- Ortam tespiti: `"__TAURI_INTERNALS__" in window`.
- Tauri → mevcut plugin-store (`auth.bin`); web → `localStorage`.
- `AuthContext.tsx` üç dinamik import yerine yalnızca bu modülü çağırır.
  Diğer sekmeler değişmez.

### 2.2 Router (`App.tsx`)
- Aynı ortam tespitiyle: Tauri'de `MemoryRouter` (mevcut), web'de
  `BrowserRouter` + `basename="/app"` (`/app/kayit` URL'i çalışmalı; Vite
  `base` ayarı da `/app/` yapılır).
- Backend'de SPA fallback: `/app` altındaki bilinmeyen yollar → `index.html`.

### 2.3 Kayıt ekranı (`desktop/src/KayitPage.tsx` — yeni)
- İki adımlı tek sayfa: (1) e-posta + şifre + şifre tekrar + KVKK aydınlatma
  onay kutusu → (2) 6 haneli kod girişi → otomatik giriş.
- Mevcut `OnboardingModal` ilk girişte zaten açılıyor; dokunulmaz.
- `LoginPage`'e iki bağlantı: "Hesabınız yok mu? 14 gün ücretsiz deneyin" ve
  "Şifremi unuttum".
- Görsel dil: Midnight Counsel login stili aynen.

### 2.4 Build ve servis
- `Dockerfile` multi-stage: `node:20-alpine` builder aşaması `desktop/`'ta
  `npm ci && npm run build` çalıştırır; final Python imajı yalnızca `dist/`
  çıktısını kopyalar.
- `.dockerignore`: `desktop/` kaynak dosyaları build bağlamına dahil edilir
  (node_modules hariç).
- `app.py`: `app.mount("/app", StaticFiles(...))` + SPA fallback route.
  Aynı origin → CORS/SSE/indirme akışlarında sıfır değişiklik.
- `app.jussi.tr` subdomain'i sonraya (VPS reverse proxy işi).

### 2.5 Landing (`landing/index.html`)
- İki CTA ("HESAP OLUŞTUR" nav, "BETA'YA BAŞVUR" sayfa 12) mailto yerine
  kayıt URL'ine bağlanır (`https://api.jussi.tr/app/kayit`).

## Kapsam Dışı

- Paddle/ödeme akışında değişiklik yok.
- EV kod imzalama ertelenir (web beta .msi engelini by-pass eder).
- HTML e-posta şablonu, tek kullanımlık e-posta engeli, CDN — sonraki iterasyon.
- Tauri desktop davranışı değişmez.
- VPS deploy'u ayrı iş (kullanıcı kararı: "vps işi sonra").

## Riskler

- **Docker build süresi:** Node aşaması VPS build'ini uzatır; geçmişte Docker
  build sorunları yaşandı (bkz. deployment.md). Azaltım: builder aşaması
  npm cache'i katmanlar; sorun çıkarsa "build'i commit'le" yedek planına
  dönülebilir (tek satırlık Dockerfile değişikliği).
- **E-posta teslimatı:** Brevo ücretsiz kotası ve spam klasörü riski. Azaltım:
  beta ölçeğinde yeterli; SPF/DKIM ayarı deploy sırasında yapılır.
- **Web'de keşfedilmemiş Tauri varsayımları:** storage dışında bilinen bağımlılık
  yok (grep ile doğrulandı) ama tarayıcıda smoke test şart — plan aşamasında
  27 sekme web smoke kontrolü yer almalı.
