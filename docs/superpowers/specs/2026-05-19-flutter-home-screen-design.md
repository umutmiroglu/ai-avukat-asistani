# Flutter HomeScreen — Navigasyon Shell Tasarımı

**Tarih:** 2026-05-19  
**Kapsam:** `mobile/` Flutter uygulaması — E36 navigasyon tamamlama

---

## Sorun

`main.dart`'ta yalnızca `/login` ve `/takvim` route'ları tanımlı. Login sonrası doğrudan `TakvimScreen`'e atlıyor; `IctihatScreen` ve `OcrScreen` yalnızca `TakvimScreen`'in AppBar action butonlarıyla erişilebilir durumda. Ortak bir navigasyon çerçevesi yok.

---

## Tasarım Kararları

### 1. Sekme Yapısı — 4 sekme

| Sıra | Sekme | İkon | Widget |
|------|-------|------|--------|
| 0 | Takvim | `Icons.calendar_today` | `TakvimScreen` |
| 1 | İçtihat | `Icons.gavel` | `IctihatScreen` |
| 2 | OCR | `Icons.document_scanner` | `OcrScreen` |
| 3 | Profil | `Icons.person` | `ProfilScreen` (yeni) |

### 2. OCR → İçtihat Geçişi — `didUpdateWidget` + callback

OCR ekranı metni çıkarıp "İçtihat Ara"ya basınca:
1. `OcrScreen`'deki `onIctihatAra(String sorgu)` callback'i tetiklenir
2. `HomeScreen` `_selectedIndex = 1` ve `_ictihatSorgu = sorgu` olarak güncellenir
3. `IctihatScreen` `didUpdateWidget`'ta prop değişimini algılar, `_ara()` çağırır

Widget yeniden oluşmaz; geçiş pürüzsüzdür.

### 3. Profil Sekmesi — İstatistikli

`GET /api/kullanici/ben` endpoint'inden çekilen verilerle:
- Kullanıcı adı + tier badge (stajyer / solo_pro / buro_*)
- Bu ay kullanılan dava sayısı + limit + kalan
- Çıkış Yap butonu → token sil → `/login`'e yönlendir

---

## Mimari

```
HomeScreen (StatefulWidget)
  ├─ state: _selectedIndex (int), _ictihatSorgu (String?)
  ├─ _handleIctihatAra(String sorgu) → _selectedIndex=1, _ictihatSorgu=sorgu
  │
  ├─ body: IndexedStack(index: _selectedIndex)
  │   ├─ [0] TakvimScreen()
  │   ├─ [1] IctihatScreen(baslangicSorgu: _ictihatSorgu)
  │   ├─ [2] OcrScreen(onIctihatAra: _handleIctihatAra)
  │   └─ [3] ProfilScreen()
  │
  └─ bottomNavigationBar: BottomNavigationBar (4 item)
```

**Neden `IndexedStack`?** Sekmeler arası geçişte widget ağacı canlı kalır; TakvimScreen'in duruşma listesi her sekme değişiminde yeniden yüklenmez.

---

## Etkilenen Dosyalar

### Yeni dosyalar

| Dosya | İçerik |
|-------|--------|
| `mobile/lib/home_screen.dart` | `HomeScreen` — IndexedStack + BottomNavigationBar |
| `mobile/lib/profil/profil_screen.dart` | `ProfilScreen` — kullanıcı bilgisi + istatistik + çıkış |
| `mobile/lib/profil/profil_service.dart` | `GET /api/kullanici/ben` API çağrısı |

### Değişen dosyalar

| Dosya | Değişiklik |
|-------|-----------|
| `mobile/lib/main.dart` | `/home → HomeScreen` route eklenir; login yönlendirmesi `/takvim` → `/home` |
| `mobile/lib/auth/login_screen.dart` | `pushReplacementNamed('/takvim')` → `/home` |
| `mobile/lib/ictihat/ictihat_screen.dart` | `didUpdateWidget` override eklenir |
| `mobile/lib/ocr/ocr_screen.dart` | `onIctihatAra` callback parametresi eklenir; `Navigator.push(IctihatScreen)` kaldırılır |
| `mobile/lib/takvim/takvim_screen.dart` | AppBar'daki OCR ve İçtihat action ikonları kaldırılır |

---

## Profil Servisi

```dart
// profil_service.dart
class ProfilService {
  final String token;
  Future<Map<String, dynamic>> bilgiGetir(); // GET /api/kullanici/ben
}
```

Response shape (mevcut backend — `app.py:657`):
```json
{
  "username": "emre",
  "email": "",
  "tier": "solo_pro",
  "aylik_kullanim": 12,
  "aylik_limit": 150,
  "olusturma_tarihi": ""
}
```

---

## Renk / Tema

`main.dart`'taki `ThemeData(colorScheme: ColorScheme.fromSeed(...))` korunur. `BottomNavigationBar` için:
- Seçili sekme: `colorScheme.primary` (lacivert)
- Seçilmemiş: varsayılan gri
- `type: BottomNavigationBarType.fixed` (4 sekme için etiketler her zaman görünsün)

---

## Kapsam Dışı

- State management kütüphanesi (Provider, Riverpod) — bu ölçekte gereksiz
- Deep link / push notification ile sekme açma — mevcut FCM akışı değiştirilmez
- Profil ekranında plan yükseltme / Paddle entegrasyonu

---

## Başarı Kriterleri

1. Login → HomeScreen (Takvim sekmesi varsayılan)
2. 4 sekme arası geçiş çalışıyor, ekranlar canlı kalıyor
3. OCR → "İçtihat Ara" → İçtihat sekmesine geçiş + otomatik arama
4. Profil → kullanıcı adı, tier, bu ay kullanım, çıkış
5. `flutter test` geçiyor (mevcut testler bozulmaz)
