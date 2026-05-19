# Flutter HomeScreen Navigasyon Shell — Implementasyon Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `mobile/` Flutter uygulamasına 4 sekme (Takvim / İçtihat / OCR / Profil) içeren `HomeScreen` ekle; OCR→İçtihat `didUpdateWidget` tab-switch akışını ve istatistikli Profil ekranını tamamla.

**Architecture:** `HomeScreen` bir `IndexedStack` + `BottomNavigationBar` shell'i. `_ictihatSorgu` state'i `OcrScreen`'den callback ile güncellenir; `IctihatScreen` `didUpdateWidget`'ta prop değişimini algılayıp aramayı yeniden tetikler. `ProfilScreen` `GET /api/kullanici/ben` endpoint'inden kullanıcı + kullanım verisini çeker.

**Tech Stack:** Flutter 3.x, Dart, `http` + `http/testing` (mock), `flutter_secure_storage`, `MaterialApp` named routes.

---

## Dosya Haritası

| Eylem | Dosya | Sorumluluk |
|-------|-------|-----------|
| Oluştur | `mobile/lib/profil/profil_service.dart` | `GET /api/kullanici/ben` HTTP çağrısı |
| Oluştur | `mobile/lib/profil/profil_screen.dart` | Kullanıcı bilgisi + istatistik + çıkış |
| Oluştur | `mobile/lib/home_screen.dart` | IndexedStack + BottomNavigationBar shell |
| Oluştur | `mobile/test/profil_service_test.dart` | ProfilService unit testleri |
| Değiştir | `mobile/lib/ictihat/ictihat_screen.dart` | `didUpdateWidget` override ekle |
| Değiştir | `mobile/lib/ocr/ocr_screen.dart` | `onIctihatAra` callback parametresi ekle |
| Değiştir | `mobile/lib/main.dart` | `/home` route ekle |
| Değiştir | `mobile/lib/auth/login_screen.dart` | `/takvim` → `/home` yönlendirme |
| Değiştir | `mobile/lib/takvim/takvim_screen.dart` | AppBar OCR + İçtihat ikonları kaldır |

---

## Task 1: ProfilService — TDD ile HTTP katmanı

**Files:**
- Create: `mobile/lib/profil/profil_service.dart`
- Create: `mobile/test/profil_service_test.dart`

- [ ] **Step 1: Failing testi yaz**

`mobile/test/profil_service_test.dart`:

```dart
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jussi_mobile/profil/profil_service.dart';

void main() {
  group('ProfilService', () {
    test('bilgiGetir — kullanıcı bilgilerini döner', () async {
      final mockClient = MockClient((_) async => http.Response.bytes(
            utf8.encode(jsonEncode({
              'username': 'emre',
              'email': 'emre@test.com',
              'tier': 'solo_pro',
              'aylik_kullanim': 12,
              'aylik_limit': 150,
              'olusturma_tarihi': '2026-01-01',
            })),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          ));

      final service = ProfilService(token: 'test-token', httpClient: mockClient);
      final bilgi = await service.bilgiGetir();

      expect(bilgi['username'], 'emre');
      expect(bilgi['tier'], 'solo_pro');
      expect(bilgi['aylik_kullanim'], 12);
      expect(bilgi['aylik_limit'], 150);
    });

    test('bilgiGetir — hata durumunda boş map döner', () async {
      final mockClient = MockClient((_) async => http.Response('{}', 500));

      final service = ProfilService(token: 'test-token', httpClient: mockClient);
      final bilgi = await service.bilgiGetir();

      expect(bilgi, isEmpty);
    });
  });
}
```

- [ ] **Step 2: Testin fail ettiğini doğrula**

```bash
cd mobile && flutter test test/profil_service_test.dart
```

Beklenen: `Error: Could not find package 'jussi_mobile/profil/profil_service.dart'`

- [ ] **Step 3: ProfilService implementasyonunu yaz**

`mobile/lib/profil/profil_service.dart`:

```dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class ProfilService {
  final String token;
  final http.Client _httpClient;

  ProfilService({required this.token, http.Client? httpClient})
      : _httpClient = httpClient ?? http.Client();

  Future<Map<String, dynamic>> bilgiGetir() async {
    try {
      final yanit = await _httpClient.get(
        Uri.parse('$kApiBase/api/kullanici/ben'),
        headers: {'Authorization': 'Bearer $token'},
      );
      if (yanit.statusCode == 200) {
        return jsonDecode(utf8.decode(yanit.bodyBytes)) as Map<String, dynamic>;
      }
      return {};
    } catch (_) {
      return {};
    }
  }
}
```

- [ ] **Step 4: Testlerin geçtiğini doğrula**

```bash
cd mobile && flutter test test/profil_service_test.dart
```

Beklenen: `All tests passed!`

- [ ] **Step 5: Commit**

```bash
git add mobile/lib/profil/profil_service.dart mobile/test/profil_service_test.dart
git commit -m "feat(mobile): ProfilService — GET /api/kullanici/ben"
```

---

## Task 2: ProfilScreen — Kullanıcı bilgisi + istatistik + çıkış

**Files:**
- Create: `mobile/lib/profil/profil_screen.dart`

- [ ] **Step 1: ProfilScreen dosyasını oluştur**

`mobile/lib/profil/profil_screen.dart`:

```dart
import 'package:flutter/material.dart';
import '../auth/auth_service.dart';
import 'profil_service.dart';

class ProfilScreen extends StatefulWidget {
  const ProfilScreen({super.key});

  @override
  State<ProfilScreen> createState() => _ProfilScreenState();
}

class _ProfilScreenState extends State<ProfilScreen> {
  Map<String, dynamic>? _bilgi;
  bool _yukleniyor = true;

  @override
  void initState() {
    super.initState();
    _yukle();
  }

  Future<void> _yukle() async {
    final token = await AuthService().tokenGetir();
    if (token == null) {
      if (mounted) Navigator.pushReplacementNamed(context, '/login');
      return;
    }
    final bilgi = await ProfilService(token: token).bilgiGetir();
    if (mounted) setState(() { _bilgi = bilgi; _yukleniyor = false; });
  }

  Future<void> _cikis() async {
    await AuthService().cikisYap();
    if (mounted) Navigator.pushReplacementNamed(context, '/login');
  }

  @override
  Widget build(BuildContext context) {
    if (_yukleniyor) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    final bilgi = _bilgi!;
    final kullanim = (bilgi['aylik_kullanim'] as num?)?.toInt() ?? 0;
    final limit = (bilgi['aylik_limit'] as num?)?.toInt() ?? 5;
    final kalan = limit - kullanim;

    return Scaffold(
      appBar: AppBar(title: const Text('Profil')),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                CircleAvatar(
                  radius: 28,
                  child: const Icon(Icons.person, size: 32),
                ),
                const SizedBox(width: 16),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      bilgi['username'] ?? '',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    const SizedBox(height: 4),
                    Chip(
                      label: Text(bilgi['tier'] ?? ''),
                      padding: EdgeInsets.zero,
                      visualDensity: VisualDensity.compact,
                    ),
                  ],
                ),
              ],
            ),
            const SizedBox(height: 32),
            Row(
              children: [
                _StatKart(deger: kullanim.toString(), etiket: 'Bu ay'),
                const SizedBox(width: 8),
                _StatKart(deger: limit.toString(), etiket: 'Limit'),
                const SizedBox(width: 8),
                _StatKart(deger: kalan.toString(), etiket: 'Kalan'),
              ],
            ),
            const Spacer(),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: Colors.red.shade700,
                ),
                icon: const Icon(Icons.logout),
                label: const Text('Çıkış Yap'),
                onPressed: _cikis,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _StatKart extends StatelessWidget {
  final String deger;
  final String etiket;

  const _StatKart({required this.deger, required this.etiket});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Card(
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 8),
          child: Column(
            children: [
              Text(
                deger,
                style: Theme.of(context)
                    .textTheme
                    .headlineMedium
                    ?.copyWith(fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 4),
              Text(etiket, style: Theme.of(context).textTheme.bodySmall),
            ],
          ),
        ),
      ),
    );
  }
}
```

- [ ] **Step 2: Derlemeyi doğrula**

```bash
cd mobile && flutter analyze lib/profil/
```

Beklenen: `No issues found!`

- [ ] **Step 3: Commit**

```bash
git add mobile/lib/profil/profil_screen.dart
git commit -m "feat(mobile): ProfilScreen — kullanıcı bilgisi + istatistik + çıkış"
```

---

## Task 3: IctihatScreen — `didUpdateWidget` ekle

**Files:**
- Modify: `mobile/lib/ictihat/ictihat_screen.dart`

- [ ] **Step 1: `didUpdateWidget` override'ını ekle**

`_IctihatScreenState` sınıfına `initState`'in hemen altına şu metodu ekle:

```dart
@override
void didUpdateWidget(IctihatScreen oldWidget) {
  super.didUpdateWidget(oldWidget);
  if (widget.baslangicSorgu != oldWidget.baslangicSorgu &&
      widget.baslangicSorgu != null &&
      widget.baslangicSorgu!.isNotEmpty) {
    _araCtrl.text = widget.baslangicSorgu!;
    _ara();
  }
}
```

Eklenecek yer: `initState()` metodunun kapanış `}` satırından hemen sonra, `_init()` metodundan önce.

- [ ] **Step 2: Mevcut testlerin hâlâ geçtiğini doğrula**

```bash
cd mobile && flutter test test/ictihat_service_test.dart
```

Beklenen: `All tests passed!`

- [ ] **Step 3: Commit**

```bash
git add mobile/lib/ictihat/ictihat_screen.dart
git commit -m "feat(mobile): IctihatScreen didUpdateWidget — tab-switch sonrası otomatik arama"
```

---

## Task 4: OcrScreen — `onIctihatAra` callback parametresi

**Files:**
- Modify: `mobile/lib/ocr/ocr_screen.dart`

- [ ] **Step 1: Widget sınıfına callback parametresi ekle**

`OcrScreen` sınıf tanımını değiştir:

```dart
class OcrScreen extends StatefulWidget {
  final void Function(String sorgu)? onIctihatAra;

  const OcrScreen({super.key, this.onIctihatAra});

  @override
  State<OcrScreen> createState() => _OcrScreenState();
}
```

- [ ] **Step 2: `_ictihatAra()` metodunu callback kullanacak şekilde güncelle**

Mevcut `_ictihatAra()` metodunu tamamen şununla değiştir:

```dart
void _ictihatAra() {
  final sorgu = _metinCtrl.text.trim();
  if (sorgu.isEmpty) return;
  widget.onIctihatAra?.call(sorgu);
}
```

`import '../ictihat/ictihat_screen.dart';` satırını dosyanın başından sil (artık kullanılmıyor).

- [ ] **Step 3: Mevcut testlerin geçtiğini doğrula**

```bash
cd mobile && flutter test test/ocr_service_test.dart
```

Beklenen: `All tests passed!`

- [ ] **Step 4: Commit**

```bash
git add mobile/lib/ocr/ocr_screen.dart
git commit -m "feat(mobile): OcrScreen onIctihatAra callback — Navigator.push kaldırıldı"
```

---

## Task 5: HomeScreen — IndexedStack + BottomNavigationBar shell

**Files:**
- Create: `mobile/lib/home_screen.dart`

- [ ] **Step 1: HomeScreen dosyasını oluştur**

`mobile/lib/home_screen.dart`:

```dart
import 'package:flutter/material.dart';
import 'takvim/takvim_screen.dart';
import 'ictihat/ictihat_screen.dart';
import 'ocr/ocr_screen.dart';
import 'profil/profil_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _selectedIndex = 0;
  String? _ictihatSorgu;

  void _handleIctihatAra(String sorgu) {
    setState(() {
      _selectedIndex = 1;
      _ictihatSorgu = sorgu;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(
        index: _selectedIndex,
        children: [
          const TakvimScreen(),
          IctihatScreen(baslangicSorgu: _ictihatSorgu),
          OcrScreen(onIctihatAra: _handleIctihatAra),
          const ProfilScreen(),
        ],
      ),
      bottomNavigationBar: BottomNavigationBar(
        type: BottomNavigationBarType.fixed,
        currentIndex: _selectedIndex,
        onTap: (i) => setState(() => _selectedIndex = i),
        items: const [
          BottomNavigationBarItem(
            icon: Icon(Icons.calendar_today),
            label: 'Takvim',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.gavel),
            label: 'İçtihat',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.document_scanner),
            label: 'OCR',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.person),
            label: 'Profil',
          ),
        ],
      ),
    );
  }
}
```

- [ ] **Step 2: Derlemeyi doğrula**

```bash
cd mobile && flutter analyze lib/home_screen.dart
```

Beklenen: `No issues found!`

- [ ] **Step 3: Commit**

```bash
git add mobile/lib/home_screen.dart
git commit -m "feat(mobile): HomeScreen — IndexedStack + BottomNavigationBar 4 sekme"
```

---

## Task 6: main.dart + LoginScreen — Route güncellemeleri

**Files:**
- Modify: `mobile/lib/main.dart`
- Modify: `mobile/lib/auth/login_screen.dart`

- [ ] **Step 1: main.dart'a `/home` route ekle**

`main.dart`'ta `routes` map'ini şu şekilde güncelle:

```dart
import 'home_screen.dart'; // dosyanın başına ekle

// routes içinde:
routes: {
  '/login': (_) => const LoginScreen(),
  '/home': (_) => const HomeScreen(),
},
```

`'/takvim': (_) => const TakvimScreen()` satırını sil ve `import 'takvim/takvim_screen.dart';` import'unu da sil (artık kullanılmıyor).

- [ ] **Step 2: LoginScreen yönlendirmesini güncelle**

`mobile/lib/auth/login_screen.dart`'ta:

```dart
// ESKİ:
Navigator.pushReplacementNamed(context, '/takvim');

// YENİ:
Navigator.pushReplacementNamed(context, '/home');
```

- [ ] **Step 3: Derlemeyi doğrula**

```bash
cd mobile && flutter analyze lib/
```

Beklenen: `No issues found!`

- [ ] **Step 4: Commit**

```bash
git add mobile/lib/main.dart mobile/lib/auth/login_screen.dart
git commit -m "feat(mobile): /home route eklendi, login /takvim → /home yönlendirildi"
```

---

## Task 7: TakvimScreen — AppBar OCR + İçtihat ikonlarını kaldır

**Files:**
- Modify: `mobile/lib/takvim/takvim_screen.dart`

- [ ] **Step 1: AppBar `actions` listesini temizle**

`TakvimScreen`'in `build()` metodunda `AppBar`'ı güncelle. `actions` parametresinin tamamını kaldır — sadece `sync` butonu kalacak:

```dart
AppBar(
  title: const Text('Duruşma Takvimi'),
  actions: [
    IconButton(
      icon: const Icon(Icons.sync),
      tooltip: 'Dava Kasasından Aktar',
      onPressed: _sync,
    ),
  ],
),
```

Kaldırılan iki `IconButton` (`document_scanner` ve `search`) ve ilgili importları temizle:

```dart
// Bu iki import'u sil (başka yerde kullanılmıyorsa):
import '../ictihat/ictihat_screen.dart';
import '../ocr/ocr_screen.dart';
```

- [ ] **Step 2: Mevcut testlerin geçtiğini doğrula**

```bash
cd mobile && flutter test test/takvim_service_test.dart
```

Beklenen: `All tests passed!`

- [ ] **Step 3: Commit**

```bash
git add mobile/lib/takvim/takvim_screen.dart
git commit -m "chore(mobile): TakvimScreen AppBar OCR+İçtihat ikonları kaldırıldı (BottomNav'a taşındı)"
```

---

## Task 8: Son doğrulama

- [ ] **Step 1: Tüm testleri çalıştır**

```bash
cd mobile && flutter test
```

Beklenen: Tüm testler pass — özellikle `takvim_service_test`, `ictihat_service_test`, `ocr_service_test`, `auth_service_test`, `profil_service_test`.

- [ ] **Step 2: Statik analizi çalıştır**

```bash
cd mobile && flutter analyze
```

Beklenen: `No issues found!`

- [ ] **Step 3: Manuel test kontrol listesi (Windows'ta Android emülatör/cihaz)**

```
[ ] Uygulama açılınca Login ekranı geliyor
[ ] Giriş yapınca Takvim sekmesi (index 0) açılıyor
[ ] Alt 4 sekme görünüyor: Takvim · İçtihat · OCR · Profil
[ ] Sekmeler arası geçişte ekranlar durumunu koruyor (Takvim listesi yeniden yüklenmiyor)
[ ] OCR sekmesinde görsel seç → metin çıkar → "İçtihat Ara" butonu İçtihat sekmesine geçiyor ve arama başlıyor
[ ] Profil sekmesinde kullanıcı adı, tier, bu ay/limit/kalan görünüyor
[ ] "Çıkış Yap" → Login ekranına dönüyor
[ ] TakvimScreen'in AppBar'ında sadece sync ikonu var
```

- [ ] **Step 4: Final commit (gerekirse)**

Eğer Task 8 sırasında küçük düzeltmeler yapıldıysa:

```bash
git add -p
git commit -m "fix(mobile): son doğrulama sonrası küçük düzeltmeler"
```
