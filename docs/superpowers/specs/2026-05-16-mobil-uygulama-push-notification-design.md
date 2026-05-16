# Mobil Uygulama + Push Notification — Tasarım Dokümanı

**Tarih:** 2026-05-16  
**Durum:** Onaylandı  
**Özellik:** Grup E #36 — Mobil Uygulama ve Push Notification

---

## Özet

Flutter (iOS + Android) mobil uygulama: duruşma takvimi + FCM push bildirimleri + sesli içtihat arama. Mevcut FastAPI backend'e minimal eklemelerle entegre olur.

---

## Kapsam

- Flutter cross-platform app (iOS + Android)
- Duruşma takvimi: manuel giriş + Dava Kasası sync
- Push bildirimler: 24 saat + 1 saat öncesi (FCM)
- İçtihat Arama: metin + sesli (speech_to_text, tr-TR)
- JWT auth (mevcut /api/auth/login)

**Kapsam dışı:** Dilekçe Oluşturucu, Dava Kasası tam port, offline mode, Dilekçe Kontrolü.

---

## Mimari

```
Flutter App (iOS + Android)
  ├── Auth — JWT login (mevcut /api/auth/login)
  ├── Takvim Ekranı — duruşma listesi + ekle + Kasadan sync
  ├── İçtihat Arama — metin + mikrofon → sonuç listesi + detay
  └── FCM token kayıt — uygulama açılışında backend'e push

FastAPI (api.jussi.tr) — yeni eklemeler:
  ├── durusmalar tablosu (dava_kasasi_db.py)
  ├── fcm_tokenlar tablosu (dava_kasasi_db.py)
  ├── POST /api/mobil/fcm-token
  ├── GET/POST/PUT/DELETE /api/mobil/takvim
  ├── GET /api/mobil/takvim/sync
  └── APScheduler (jobs.py) — dakikada bir bildirim kontrolü

Firebase Cloud Messaging
  └── firebase-admin (Python) → FCM → cihaz bildirimi
```

---

## Flutter Uygulama Yapısı

```
mobile/
  pubspec.yaml
  lib/
    main.dart                   — app entry, FCM init, route tanımları
    auth/
      login_screen.dart         — JWT login formu
      auth_service.dart         — token yönetimi (flutter_secure_storage)
    takvim/
      takvim_screen.dart        — duruşma listesi (bugün/yaklaşan/geçmiş)
      durusma_ekle.dart         — tarih/saat/mahkeme/dava adı formu
      takvim_service.dart       — /api/mobil/takvim CRUD
    ictihat/
      ictihat_screen.dart       — arama + mikrofon + sonuç listesi
      ictihat_detay.dart        — karar detay sayfası
      ictihat_service.dart      — /api/ictihat/ara çağrısı
    notifications/
      fcm_service.dart          — token kayıt, bildirim handler
    core/
      api_client.dart           — base URL + Bearer header + timeout
      constants.dart            — API_BASE = "https://api.jussi.tr"
```

**Flutter paketleri:**
| Paket | Amaç |
|-------|------|
| `firebase_core` + `firebase_messaging` | FCM push bildirimleri |
| `flutter_local_notifications` | Foreground bildirim gösterimi |
| `flutter_secure_storage` | JWT token güvenli saklama |
| `speech_to_text` | Cihaz STT (Google/Siri), tr-TR, ücretsiz |
| `http` | API çağrıları |
| `intl` | Türkçe tarih formatı |

---

## Backend Değişiklikleri

### Yeni Tablolar (`dava_kasasi_db.py`)

```sql
CREATE TABLE IF NOT EXISTS durusmalar (
    id           TEXT PRIMARY KEY,
    kullanici    TEXT NOT NULL,
    dava_adi     TEXT NOT NULL,
    mahkeme      TEXT NOT NULL,
    tarih        TEXT NOT NULL,   -- ISO 8601: "2026-06-15T09:00:00"
    aciklama     TEXT DEFAULT '',
    kaynak       TEXT DEFAULT 'manuel',  -- 'manuel' | 'kasam_sync'
    bildirim_1g  INTEGER DEFAULT 0,      -- 24 saat bildirimi gönderildi mi
    bildirim_1s  INTEGER DEFAULT 0,      -- 1 saat bildirimi gönderildi mi
    olusturuldu  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fcm_tokenlar (
    kullanici    TEXT PRIMARY KEY,
    token        TEXT NOT NULL,
    guncellendi  TEXT NOT NULL
);
```

### Yeni Endpoint'ler (`app.py`)

```
POST   /api/mobil/fcm-token          — {"token": "..."} → fcm_tokenlar'a yaz
GET    /api/mobil/takvim             — kullanıcı duruşmalarını listele (tarih sıralı)
POST   /api/mobil/takvim             — yeni duruşma ekle
PUT    /api/mobil/takvim/{id}        — güncelle
DELETE /api/mobil/takvim/{id}        — sil
GET    /api/mobil/takvim/sync        — Dava Kasası davalarını aktar
```

Tüm endpoint'ler `Depends(require_auth)` ile korunur.

### Bildirim Servisi (`notifications.py` — yeni dosya)

```python
import firebase_admin
from firebase_admin import credentials, messaging
import os

_app = None

def _get_app():
    global _app
    if _app is None:
        cred = credentials.Certificate(os.getenv("FIREBASE_KEY_PATH"))
        _app = firebase_admin.initialize_app(cred)
    return _app

def bildirim_gonder(fcm_token: str, baslik: str, mesaj: str) -> bool:
    _get_app()
    try:
        messaging.send(messaging.Message(
            notification=messaging.Notification(title=baslik, body=mesaj),
            token=fcm_token,
        ))
        return True
    except Exception:
        return False
```

### Bildirim Scheduler (`jobs.py`'e eklenir)

Mevcut ARQ altyapısına periyodik job olarak eklenir (`cron`-style, dakikada bir):
1. `durusmalar` tablosunu tarar
2. `tarih - şimdi` farkı 23-25 saat arasında ve `bildirim_1g = 0` → 24 saat bildirimi gönder, flag'i 1 yap
3. `tarih - şimdi` farkı 50-70 dakika arasında ve `bildirim_1s = 0` → 1 saat bildirimi gönder, flag'i 1 yap
4. `fcm_tokenlar`'dan kullanıcının token'ını çek → `bildirim_gonder()` çağır

> ARQ'nun `cron_jobs` özelliği kullanılır (`WorkerSettings`'e eklenir) — ayrı bir APScheduler kurulumu gerekmez.

**Bildirim metinleri:**
- 24 saat: `"Yarın duruşmanız var"` / `"İstanbul 3. İş Mah. — 09:00"`
- 1 saat: `"Duruşmanıza 1 saat kaldı"` / `"İstanbul 3. İş Mah. — 09:00"`

---

## FCM Entegrasyonu

**Kurulum:**
1. Firebase Console → yeni proje → `serviceAccountKey.json` indir
2. VPS `.env`'e: `FIREBASE_KEY_PATH=/path/to/serviceAccountKey.json`
3. `pip install firebase-admin` → requirements.txt'e ekle

**Flutter tarafı (`fcm_service.dart`):**
- Uygulama açılışında `FirebaseMessaging.instance.getToken()` → `POST /api/mobil/fcm-token`
- `onTokenRefresh` stream: token değişince backend'e güncelleme
- Foreground: `FirebaseMessaging.onMessage` → `flutter_local_notifications` ile göster
- Background/tıklama: takvim ekranı açılır (deeplink)

---

## Sesli İçtihat Arama

**Akış:**
```
Mikrofon butonu basılır
  → speech_to_text dinlemeye başlar (tr-TR)
  → Konuşma bitince metin arama kutusuna yazılır
  → POST /api/ictihat/ara otomatik tetiklenir
  → Sonuçlar liste görünümünde gösterilir
  → Karar tıklanır → ictihat_detay.dart
```

**İzinler:**
- Android: `RECORD_AUDIO` (AndroidManifest.xml)
- iOS: `NSMicrophoneUsageDescription` (Info.plist)

**UX notu:** STT kalitesi cihaz modeline bağlıdır. Metin kutusu düzenlenebilir bırakılır, "Metni düzenleyebilirsiniz" ipucu gösterilir.

---

## Dava Kasası Sync

**`GET /api/mobil/takvim/sync` mantığı:**
1. `davalar` tablosundan kullanıcının davalarını çek
2. Her davanın `aciklama` alanında ISO 8601 tarih regex ile ara
3. **Tarih bulunursa:** `durusmalar` tablosuna `kaynak='kasam_sync'` ile eklenir
4. **Tarih bulunamazsa:** kayıt oluşturulmaz (`tarih_bulunamayan` sayacı artar) — `tarih NOT NULL` kısıtı nedeniyle boş eklenemez; kullanıcı takvimden manuel girer
5. Duplicate kontrol: aynı `dava_adi + tarih` kombinasyonu atlanır
6. Yanıt: `{"aktarilan": 3, "zaten_mevcut": 1, "tarih_bulunamayan": 2}`

**Mobil UI:**
- Takvim ekranı sağ üst: `🔄` sync butonu
- Kasadan gelen duruşmalar listede `📁` ikonu ile ayrışır
- Sync sonrası toast: "3 dava aktarıldı"

---

## Geliştirme Sırası

1. Flutter scaffold — `mobile/` dizini, pubspec.yaml, Firebase kurulum
2. Auth — login_screen + auth_service + api_client
3. Backend tablolar + CRUD endpoint'ler
4. Takvim ekranı (manuel giriş)
5. FCM — notifications.py + APScheduler + fcm_service.dart
6. Dava Kasası sync endpoint + Flutter UI
7. İçtihat arama (metin)
8. Sesli arama (speech_to_text)
9. Uçtan uca test: duruşma ekle → bildirim al → içtihat ara

---

## Gereksinimler

- Flutter SDK (3.x+)
- Firebase projesi + serviceAccountKey.json
- Apple Developer hesabı ($99/yıl) — iOS build + APNs için
- Google Play Developer hesabı ($25 tek seferlik)
- `FIREBASE_KEY_PATH` env değişkeni VPS'e eklenmeli
