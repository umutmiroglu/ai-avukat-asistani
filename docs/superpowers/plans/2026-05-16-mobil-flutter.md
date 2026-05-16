# Mobil Flutter App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Flutter cross-platform iOS + Android mobil uygulama: JWT login, duruşma takvimi, FCM push bildirimleri, içtihat arama (metin + sesli).

**Architecture:** `mobile/` dizininde Flutter projesi. Backend: `https://api.jussi.tr` (production) / `http://localhost:8080` (geliştirme). JWT token `flutter_secure_storage`'da saklanır. FCM token açılışta `POST /api/mobil/fcm-token`'e gönderilir. Sesli arama `speech_to_text` ile cihaz STT, tr-TR.

**Tech Stack:** Flutter 3.x, Dart, firebase_core + firebase_messaging, flutter_local_notifications, flutter_secure_storage, speech_to_text, http, intl

**Ön Koşul:** Bu plan `2026-05-16-mobil-backend.md` planının tamamlanmasını gerektirir (endpoint'ler hazır olmalı).

**Test Yaklaşımı:** Flutter testleri `flutter test` ile çalışır. Tüm servis katmanları `http.Client` mock ile test edilir. Ekran testleri manuel olarak yapılır.

---

## Dosya Haritası

```
mobile/
  pubspec.yaml                        — bağımlılıklar + Firebase config ref
  lib/
    main.dart                         — uygulama giriş noktası, FCM init, route'lar
    core/
      api_client.dart                 — base URL + Bearer header + timeout
      constants.dart                  — API_BASE sabiti
    auth/
      auth_service.dart               — JWT yönetimi (secure storage)
      login_screen.dart               — login formu
    takvim/
      takvim_service.dart             — /api/mobil/takvim CRUD çağrıları
      takvim_screen.dart              — duruşma listesi
      durusma_ekle.dart               — yeni duruşma formu
    ictihat/
      ictihat_service.dart            — /api/ictihat/ara çağrısı
      ictihat_screen.dart             — arama ekranı (metin + mikrofon)
      ictihat_detay.dart              — karar detay sayfası
    notifications/
      fcm_service.dart                — token kayıt + bildirim handler
  test/
    auth_service_test.dart
    takvim_service_test.dart
    ictihat_service_test.dart
```

---

### Task 1: Flutter Projesi Scaffold + pubspec.yaml

**Files:**
- Create: `mobile/pubspec.yaml`
- Create: `mobile/lib/core/constants.dart`
- Create: `mobile/lib/core/api_client.dart`
- Create: `mobile/lib/main.dart`

- [ ] **Step 1: Flutter scaffold**

```bash
cd C:\Users\umutm\ai-avukat-asistanı
flutter create mobile --org tr.jussi --project-name jussi_mobile --platforms ios,android
```

Beklenen çıktı: `All done! Your project is created in mobile/`

- [ ] **Step 2: `pubspec.yaml` bağımlılıklarını ayarla**

`mobile/pubspec.yaml` içindeki `dependencies:` bloğunu şununla değiştir:

```yaml
dependencies:
  flutter:
    sdk: flutter

  # Firebase
  firebase_core: ^3.0.0
  firebase_messaging: ^15.0.0

  # Bildirimler (foreground)
  flutter_local_notifications: ^17.0.0

  # Güvenli token saklama
  flutter_secure_storage: ^9.0.0

  # Sesli arama
  speech_to_text: ^7.0.0

  # HTTP
  http: ^1.2.0

  # Türkçe tarih
  intl: ^0.19.0
```

```bash
cd mobile && flutter pub get
```

Beklenen: `Got dependencies!` — hata yoksa devam et.

- [ ] **Step 3: `constants.dart` oluştur**

```dart
// mobile/lib/core/constants.dart

const String kApiBase = "https://api.jussi.tr";
```

- [ ] **Step 4: `api_client.dart` oluştur**

```dart
// mobile/lib/core/api_client.dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'constants.dart';

class ApiClient {
  final String _baseUrl;
  final String? _token;

  const ApiClient({String baseUrl = kApiBase, String? token})
      : _baseUrl = baseUrl,
        _token = token;

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (_token != null) 'Authorization': 'Bearer $_token',
      };

  Future<http.Response> get(String path) =>
      http.get(Uri.parse('$_baseUrl$path'), headers: _headers)
          .timeout(const Duration(seconds: 15));

  Future<http.Response> post(String path, Map<String, dynamic> body) =>
      http.post(
        Uri.parse('$_baseUrl$path'),
        headers: _headers,
        body: jsonEncode(body),
      ).timeout(const Duration(seconds: 15));

  Future<http.Response> put(String path, Map<String, dynamic> body) =>
      http.put(
        Uri.parse('$_baseUrl$path'),
        headers: _headers,
        body: jsonEncode(body),
      ).timeout(const Duration(seconds: 15));

  Future<http.Response> delete(String path) =>
      http.delete(Uri.parse('$_baseUrl$path'), headers: _headers)
          .timeout(const Duration(seconds: 15));
}
```

- [ ] **Step 5: `main.dart` yaz (minimal, Firebase init olmadan)**

```dart
// mobile/lib/main.dart
import 'package:flutter/material.dart';
import 'auth/login_screen.dart';
import 'takvim/takvim_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const JussiApp());
}

class JussiApp extends StatelessWidget {
  const JussiApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Jussi',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1a3a5c)),
        useMaterial3: true,
      ),
      initialRoute: '/login',
      routes: {
        '/login': (_) => const LoginScreen(),
        '/takvim': (_) => const TakvimScreen(),
      },
    );
  }
}
```

- [ ] **Step 6: `flutter analyze` çalıştır**

```bash
cd mobile && flutter analyze
```

Beklenen: Hata yoksa devam et. `info:` uyarıları kabul edilebilir.

- [ ] **Step 7: Commit**

```bash
cd ..
git add mobile/
git commit -m "feat: B36 — Flutter mobile scaffold + pubspec + api_client + constants"
```

---

### Task 2: Auth — Login + Token Yönetimi

**Files:**
- Create: `mobile/lib/auth/auth_service.dart`
- Create: `mobile/lib/auth/login_screen.dart`
- Create: `mobile/test/auth_service_test.dart`

- [ ] **Step 1: Failing test yaz**

```dart
// mobile/test/auth_service_test.dart
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jussi_mobile/auth/auth_service.dart';

void main() {
  group('AuthService', () {
    test('giris_yap — başarılı yanıtta token döner', () async {
      final mockClient = MockClient((request) async {
        expect(request.url.path, '/api/auth/login');
        return http.Response(
          jsonEncode({'access_token': 'test_jwt_token'}),
          200,
        );
      });

      final service = AuthService(httpClient: mockClient);
      final token = await service.girisYap('jussi', 'jussi2026');
      expect(token, 'test_jwt_token');
    });

    test('giris_yap — 401 yanıtında null döner', () async {
      final mockClient = MockClient((_) async =>
          http.Response('{"detail":"Hatalı şifre"}', 401));

      final service = AuthService(httpClient: mockClient);
      final token = await service.girisYap('jussi', 'yanlis');
      expect(token, isNull);
    });
  });
}
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
cd mobile && flutter test test/auth_service_test.dart
```

Beklenen: `Error: Could not resolve 'auth_service.dart'`

- [ ] **Step 3: `http/testing.dart` için `http` package mock'ını etkinleştir**

`pubspec.yaml` `dev_dependencies:` bloğuna ekle:

```yaml
dev_dependencies:
  flutter_test:
    sdk: flutter
  http: ^1.2.0   # mock için
```

```bash
flutter pub get
```

- [ ] **Step 4: `auth_service.dart` oluştur**

```dart
// mobile/lib/auth/auth_service.dart
import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class AuthService {
  static const _storage = FlutterSecureStorage();
  final http.Client _httpClient;

  AuthService({http.Client? httpClient})
      : _httpClient = httpClient ?? http.Client();

  Future<String?> girisYap(String kullanici, String sifre) async {
    try {
      final yanit = await _httpClient.post(
        Uri.parse('$kApiBase/api/auth/login'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'username': kullanici, 'password': sifre}),
      );
      if (yanit.statusCode == 200) {
        final veri = jsonDecode(yanit.body) as Map<String, dynamic>;
        final token = veri['access_token'] as String;
        await _storage.write(key: 'jwt', value: token);
        await _storage.write(key: 'kullanici', value: kullanici);
        return token;
      }
      return null;
    } catch (_) {
      return null;
    }
  }

  Future<String?> tokenGetir() => _storage.read(key: 'jwt');

  Future<String?> kullaniciGetir() => _storage.read(key: 'kullanici');

  Future<void> cikisYap() async {
    await _storage.delete(key: 'jwt');
    await _storage.delete(key: 'kullanici');
  }
}
```

- [ ] **Step 5: `login_screen.dart` oluştur**

```dart
// mobile/lib/auth/login_screen.dart
import 'package:flutter/material.dart';
import 'auth_service.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _kullaniciCtrl = TextEditingController();
  final _sifreCtrl = TextEditingController();
  final _authService = AuthService();
  bool _yukleniyor = false;
  String? _hata;

  Future<void> _girisYap() async {
    setState(() { _yukleniyor = true; _hata = null; });
    final token = await _authService.girisYap(
      _kullaniciCtrl.text.trim(),
      _sifreCtrl.text,
    );
    if (!mounted) return;
    setState(() => _yukleniyor = false);
    if (token != null) {
      Navigator.pushReplacementNamed(context, '/takvim');
    } else {
      setState(() => _hata = 'Kullanıcı adı veya şifre hatalı.');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 360),
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text('Jussi', style: Theme.of(context).textTheme.headlineMedium
                    ?.copyWith(fontWeight: FontWeight.bold)),
                const SizedBox(height: 32),
                TextField(
                  controller: _kullaniciCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Kullanıcı Adı',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 16),
                TextField(
                  controller: _sifreCtrl,
                  obscureText: true,
                  decoration: const InputDecoration(
                    labelText: 'Şifre',
                    border: OutlineInputBorder(),
                  ),
                  onSubmitted: (_) => _girisYap(),
                ),
                if (_hata != null) ...[
                  const SizedBox(height: 8),
                  Text(_hata!, style: const TextStyle(color: Colors.red)),
                ],
                const SizedBox(height: 24),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: _yukleniyor ? null : _girisYap,
                    child: _yukleniyor
                        ? const SizedBox(
                            height: 20, width: 20,
                            child: CircularProgressIndicator(strokeWidth: 2))
                        : const Text('Giriş Yap'),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
```

- [ ] **Step 6: Testleri çalıştır**

```bash
cd mobile && flutter test test/auth_service_test.dart
```

Beklenen: 2/2 PASSED

- [ ] **Step 7: Commit**

```bash
cd ..
git add mobile/lib/auth/ mobile/test/auth_service_test.dart mobile/pubspec.yaml
git commit -m "feat: B36 — Flutter auth_service + login_screen"
```

---

### Task 3: Takvim Ekranı — Duruşma Listesi + Ekle Formu

**Files:**
- Create: `mobile/lib/takvim/takvim_service.dart`
- Create: `mobile/lib/takvim/takvim_screen.dart`
- Create: `mobile/lib/takvim/durusma_ekle.dart`
- Create: `mobile/test/takvim_service_test.dart`

- [ ] **Step 1: Failing test yaz**

```dart
// mobile/test/takvim_service_test.dart
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jussi_mobile/takvim/takvim_service.dart';

void main() {
  group('TakvimService', () {
    test('listele — duruşmaları döner', () async {
      final mockClient = MockClient((_) async => http.Response(
            jsonEncode([
              {
                'id': 'abc',
                'dava_adi': 'Test Dava',
                'mahkeme': 'İstanbul 3. İş Mah.',
                'tarih': '2026-06-15T09:00:00',
                'aciklama': '',
                'kaynak': 'manuel',
              }
            ]),
            200,
          ));

      final service = TakvimService(token: 'test_token', httpClient: mockClient);
      final liste = await service.listele();
      expect(liste.length, 1);
      expect(liste.first.davaAdi, 'Test Dava');
    });

    test('ekle — yeni duruşma döner', () async {
      final mockClient = MockClient((_) async => http.Response(
            jsonEncode({
              'id': 'yeni_id',
              'dava_adi': 'Yeni Dava',
              'mahkeme': 'Mah',
              'tarih': '2026-07-01T10:00:00',
              'aciklama': '',
              'kaynak': 'manuel',
            }),
            200,
          ));

      final service = TakvimService(token: 'test_token', httpClient: mockClient);
      final d = await service.ekle(
        davaAdi: 'Yeni Dava',
        mahkeme: 'Mah',
        tarih: '2026-07-01T10:00:00',
      );
      expect(d.id, 'yeni_id');
    });

    test('sil — true döner (200)', () async {
      final mockClient = MockClient((_) async =>
          http.Response('{"durum":"silindi"}', 200));

      final service = TakvimService(token: 'test_token', httpClient: mockClient);
      final sonuc = await service.sil('abc');
      expect(sonuc, isTrue);
    });
  });
}
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
cd mobile && flutter test test/takvim_service_test.dart
```

- [ ] **Step 3: `takvim_service.dart` oluştur**

```dart
// mobile/lib/takvim/takvim_service.dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class Durusma {
  final String id;
  final String davaAdi;
  final String mahkeme;
  final String tarih;
  final String aciklama;
  final String kaynak;

  const Durusma({
    required this.id,
    required this.davaAdi,
    required this.mahkeme,
    required this.tarih,
    required this.aciklama,
    required this.kaynak,
  });

  factory Durusma.fromJson(Map<String, dynamic> j) => Durusma(
        id: j['id'] as String,
        davaAdi: j['dava_adi'] as String,
        mahkeme: j['mahkeme'] as String,
        tarih: j['tarih'] as String,
        aciklama: j['aciklama'] as String? ?? '',
        kaynak: j['kaynak'] as String? ?? 'manuel',
      );
}

class TakvimService {
  final String _token;
  final http.Client _httpClient;

  TakvimService({required String token, http.Client? httpClient})
      : _token = token,
        _httpClient = httpClient ?? http.Client();

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer $_token',
      };

  Future<List<Durusma>> listele() async {
    final r = await _httpClient.get(
      Uri.parse('$kApiBase/api/mobil/takvim'),
      headers: _headers,
    );
    if (r.statusCode != 200) return [];
    final liste = jsonDecode(r.body) as List;
    return liste.map((e) => Durusma.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Durusma?> ekle({
    required String davaAdi,
    required String mahkeme,
    required String tarih,
    String aciklama = '',
  }) async {
    final r = await _httpClient.post(
      Uri.parse('$kApiBase/api/mobil/takvim'),
      headers: _headers,
      body: jsonEncode({
        'dava_adi': davaAdi,
        'mahkeme': mahkeme,
        'tarih': tarih,
        'aciklama': aciklama,
      }),
    );
    if (r.statusCode != 200) return null;
    return Durusma.fromJson(jsonDecode(r.body) as Map<String, dynamic>);
  }

  Future<bool> sil(String id) async {
    final r = await _httpClient.delete(
      Uri.parse('$kApiBase/api/mobil/takvim/$id'),
      headers: _headers,
    );
    return r.statusCode == 200;
  }

  Future<Map<String, int>> sync() async {
    final r = await _httpClient.get(
      Uri.parse('$kApiBase/api/mobil/takvim/sync'),
      headers: _headers,
    );
    if (r.statusCode != 200) return {'aktarilan': 0, 'zaten_mevcut': 0, 'tarih_bulunamayan': 0};
    final veri = jsonDecode(r.body) as Map<String, dynamic>;
    return {
      'aktarilan': veri['aktarilan'] as int,
      'zaten_mevcut': veri['zaten_mevcut'] as int,
      'tarih_bulunamayan': veri['tarih_bulunamayan'] as int,
    };
  }
}
```

- [ ] **Step 4: `takvim_screen.dart` oluştur**

```dart
// mobile/lib/takvim/takvim_screen.dart
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../auth/auth_service.dart';
import '../ictihat/ictihat_screen.dart';
import 'takvim_service.dart';
import 'durusma_ekle.dart';

class TakvimScreen extends StatefulWidget {
  const TakvimScreen({super.key});

  @override
  State<TakvimScreen> createState() => _TakvimScreenState();
}

class _TakvimScreenState extends State<TakvimScreen> {
  List<Durusma> _durusmalar = [];
  bool _yukleniyor = true;
  TakvimService? _service;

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
    _service = TakvimService(token: token);
    final liste = await _service!.listele();
    if (mounted) setState(() { _durusmalar = liste; _yukleniyor = false; });
  }

  Future<void> _sync() async {
    final sonuc = await _service!.sync();
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('${sonuc['aktarilan']} dava aktarıldı')),
    );
    _yukle();
  }

  Future<void> _sil(Durusma d) async {
    await _service!.sil(d.id);
    _yukle();
  }

  String _tarihFormat(String iso) {
    try {
      final dt = DateTime.parse(iso);
      return DateFormat('d MMMM yyyy HH:mm', 'tr_TR').format(dt);
    } catch (_) {
      return iso;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Duruşma Takvimi'),
        actions: [
          IconButton(
            icon: const Icon(Icons.sync),
            tooltip: 'Dava Kasasından Aktar',
            onPressed: _sync,
          ),
          IconButton(
            icon: const Icon(Icons.search),
            tooltip: 'İçtihat Ara',
            onPressed: () => Navigator.push(context,
                MaterialPageRoute(builder: (_) => const IctihatScreen())),
          ),
        ],
      ),
      body: _yukleniyor
          ? const Center(child: CircularProgressIndicator())
          : _durusmalar.isEmpty
              ? const Center(child: Text('Henüz duruşma yok.'))
              : ListView.separated(
                  itemCount: _durusmalar.length,
                  separatorBuilder: (_, __) => const Divider(height: 1),
                  itemBuilder: (_, i) {
                    final d = _durusmalar[i];
                    return ListTile(
                      leading: Icon(
                        d.kaynak == 'kasam_sync' ? Icons.folder : Icons.gavel,
                        color: Theme.of(context).colorScheme.primary,
                      ),
                      title: Text(d.davaAdi),
                      subtitle: Text('${d.mahkeme}\n${_tarihFormat(d.tarih)}'),
                      isThreeLine: true,
                      trailing: IconButton(
                        icon: const Icon(Icons.delete_outline),
                        onPressed: () => _sil(d),
                      ),
                    );
                  },
                ),
      floatingActionButton: FloatingActionButton(
        child: const Icon(Icons.add),
        onPressed: () async {
          final eklendi = await Navigator.push<bool>(
            context,
            MaterialPageRoute(
              builder: (_) => DurusmaEkle(service: _service!),
            ),
          );
          if (eklendi == true) _yukle();
        },
      ),
    );
  }
}
```

- [ ] **Step 5: `durusma_ekle.dart` oluştur**

```dart
// mobile/lib/takvim/durusma_ekle.dart
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'takvim_service.dart';

class DurusmaEkle extends StatefulWidget {
  final TakvimService service;
  const DurusmaEkle({super.key, required this.service});

  @override
  State<DurusmaEkle> createState() => _DurusmaEkleState();
}

class _DurusmaEkleState extends State<DurusmaEkle> {
  final _davaCtrl = TextEditingController();
  final _mahkemeCtrl = TextEditingController();
  final _aciklamaCtrl = TextEditingController();
  DateTime? _seciliTarih;
  bool _kaydediliyor = false;

  Future<void> _tarihSec() async {
    final tarih = await showDatePicker(
      context: context,
      initialDate: DateTime.now().add(const Duration(days: 1)),
      firstDate: DateTime.now(),
      lastDate: DateTime.now().add(const Duration(days: 365 * 2)),
    );
    if (tarih == null || !mounted) return;
    final saat = await showTimePicker(
      context: context,
      initialTime: const TimeOfDay(hour: 9, minute: 0),
    );
    if (saat == null) return;
    setState(() {
      _seciliTarih = DateTime(
          tarih.year, tarih.month, tarih.day, saat.hour, saat.minute);
    });
  }

  Future<void> _kaydet() async {
    if (_davaCtrl.text.isEmpty || _mahkemeCtrl.text.isEmpty || _seciliTarih == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Tüm alanları doldurun.')),
      );
      return;
    }
    setState(() => _kaydediliyor = true);
    final iso = DateFormat("yyyy-MM-dd'T'HH:mm:ss").format(_seciliTarih!);
    final d = await widget.service.ekle(
      davaAdi: _davaCtrl.text.trim(),
      mahkeme: _mahkemeCtrl.text.trim(),
      tarih: iso,
      aciklama: _aciklamaCtrl.text.trim(),
    );
    if (!mounted) return;
    setState(() => _kaydediliyor = false);
    if (d != null) {
      Navigator.pop(context, true);
    } else {
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Kaydedilemedi.')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Yeni Duruşma')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            TextField(controller: _davaCtrl,
                decoration: const InputDecoration(
                    labelText: 'Dava Adı', border: OutlineInputBorder())),
            const SizedBox(height: 12),
            TextField(controller: _mahkemeCtrl,
                decoration: const InputDecoration(
                    labelText: 'Mahkeme', border: OutlineInputBorder())),
            const SizedBox(height: 12),
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(_seciliTarih == null
                  ? 'Tarih ve Saat Seç'
                  : DateFormat('d MMMM yyyy HH:mm', 'tr_TR').format(_seciliTarih!)),
              trailing: const Icon(Icons.calendar_today),
              onTap: _tarihSec,
            ),
            const SizedBox(height: 12),
            TextField(controller: _aciklamaCtrl,
                maxLines: 3,
                decoration: const InputDecoration(
                    labelText: 'Açıklama (opsiyonel)',
                    border: OutlineInputBorder())),
            const SizedBox(height: 24),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: _kaydediliyor ? null : _kaydet,
                child: _kaydediliyor
                    ? const CircularProgressIndicator(strokeWidth: 2)
                    : const Text('Kaydet'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
```

- [ ] **Step 6: Testleri çalıştır**

```bash
cd mobile && flutter test test/takvim_service_test.dart
```

Beklenen: 3/3 PASSED

- [ ] **Step 7: `intl` için Türkçe locale init ekle — `main.dart`'ı güncelle**

```dart
// main.dart başına ekle:
import 'package:intl/date_symbol_data_local.dart';

// main() fonksiyonunu şu şekilde güncelle:
void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('tr_TR', null);
  runApp(const JussiApp());
}
```

- [ ] **Step 8: `flutter analyze`**

```bash
cd mobile && flutter analyze
```

- [ ] **Step 9: Commit**

```bash
cd ..
git add mobile/lib/takvim/ mobile/test/takvim_service_test.dart mobile/lib/main.dart
git commit -m "feat: B36 — takvim_service + takvim_screen + durusma_ekle"
```

---

### Task 4: FCM Push Bildirimleri

**Files:**
- Create: `mobile/lib/notifications/fcm_service.dart`
- Modify: `mobile/lib/main.dart`
- Modify: `mobile/android/app/src/main/AndroidManifest.xml`

**Ön koşul:** Firebase projesi oluşturulmuş olmalı. `google-services.json` (Android) ve `GoogleService-Info.plist` (iOS) indirilmiş olmalı.

- [ ] **Step 1: Firebase config dosyalarını yerleştir**

```
mobile/android/app/google-services.json          ← Firebase Console'dan indir
mobile/ios/Runner/GoogleService-Info.plist        ← Firebase Console'dan indir
```

`mobile/android/build.gradle` içindeki `dependencies` bloğuna:
```groovy
classpath 'com.google.gms:google-services:4.4.1'
```

`mobile/android/app/build.gradle` sonuna:
```groovy
apply plugin: 'com.google.gms.google-services'
```

- [ ] **Step 2: `fcm_service.dart` oluştur**

```dart
// mobile/lib/notifications/fcm_service.dart
import 'dart:convert';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

@pragma('vm:entry-point')
Future<void> _backgroundHandler(RemoteMessage message) async {
  // Background mesaj handler — FCM tarafından çağrılır
}

class FcmService {
  static final _localNotif = FlutterLocalNotificationsPlugin();

  static Future<void> init(String jwtToken) async {
    // Local notification kanalı (Android)
    const androidKanal = AndroidNotificationChannel(
      'jussi_durusma', 'Duruşma Bildirimleri',
      importance: Importance.high,
    );
    await _localNotif
        .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin>()
        ?.createNotificationChannel(androidKanal);

    await _localNotif.initialize(
      const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
        iOS: DarwinInitializationSettings(),
      ),
    );

    FirebaseMessaging.onBackgroundMessage(_backgroundHandler);

    // Foreground bildirim gösterimi
    FirebaseMessaging.onMessage.listen((msg) {
      final bildirim = msg.notification;
      if (bildirim == null) return;
      _localNotif.show(
        bildirim.hashCode,
        bildirim.title,
        bildirim.body,
        const NotificationDetails(
          android: AndroidNotificationDetails(
            'jussi_durusma', 'Duruşma Bildirimleri',
            importance: Importance.high,
            priority: Priority.high,
          ),
        ),
      );
    });

    // Token kayıt
    await _tokenKaydet(jwtToken);

    // Token yenilenince güncelle
    FirebaseMessaging.instance.onTokenRefresh.listen(
      (yeniToken) => _tokenGonder(yeniToken, jwtToken),
    );
  }

  static Future<void> _tokenKaydet(String jwtToken) async {
    final fcmToken = await FirebaseMessaging.instance.getToken();
    if (fcmToken == null) return;
    await _tokenGonder(fcmToken, jwtToken);
  }

  static Future<void> _tokenGonder(String fcmToken, String jwtToken) async {
    try {
      await http.post(
        Uri.parse('$kApiBase/api/mobil/fcm-token'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $jwtToken',
        },
        body: jsonEncode({'token': fcmToken}),
      );
    } catch (_) {}
  }
}
```

- [ ] **Step 3: `main.dart`'ı Firebase + FCM init ile güncelle**

```dart
// mobile/lib/main.dart
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'auth/auth_service.dart';
import 'auth/login_screen.dart';
import 'notifications/fcm_service.dart';
import 'takvim/takvim_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('tr_TR', null);
  await Firebase.initializeApp();

  // Token varsa FCM'i başlat
  final token = await AuthService().tokenGetir();
  if (token != null) {
    await FcmService.init(token);
  }

  runApp(const JussiApp());
}

class JussiApp extends StatelessWidget {
  const JussiApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Jussi',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1a3a5c)),
        useMaterial3: true,
      ),
      initialRoute: '/login',
      routes: {
        '/login': (_) => const LoginScreen(),
        '/takvim': (_) => const TakvimScreen(),
      },
    );
  }
}
```

- [ ] **Step 4: `login_screen.dart`'ı FCM init ile güncelle**

`_girisYap()` metodunda `if (token != null)` bloğuna ekle:

```dart
// token != null bloğuna, Navigator.pushReplacementNamed'dan önce:
await FcmService.init(token);
```

- [ ] **Step 5: Android izinleri**

`mobile/android/app/src/main/AndroidManifest.xml` içinde `<application>` tag'inden önce:

```xml
<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED"/>
<uses-permission android:name="android.permission.VIBRATE" />
```

- [ ] **Step 6: `flutter analyze`**

```bash
cd mobile && flutter analyze
```

- [ ] **Step 7: Commit**

```bash
cd ..
git add mobile/
git commit -m "feat: B36 — FCM service + Firebase init + bildirim handler"
```

---

### Task 5: İçtihat Arama — Metin + Sesli

**Files:**
- Create: `mobile/lib/ictihat/ictihat_service.dart`
- Create: `mobile/lib/ictihat/ictihat_screen.dart`
- Create: `mobile/lib/ictihat/ictihat_detay.dart`
- Create: `mobile/test/ictihat_service_test.dart`

- [ ] **Step 1: Failing test yaz**

```dart
// mobile/test/ictihat_service_test.dart
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jussi_mobile/ictihat/ictihat_service.dart';

void main() {
  group('IctihatService', () {
    test('ara — sonuçları döner', () async {
      final mockClient = MockClient((_) async => http.Response(
            jsonEncode({
              'sonuclar': [
                {'id': '1', 'baslik': 'Yargıtay 9. HD Kararı', 'ozet': 'Kıdem tazminatı...', 'tarih': '2024-05-10'}
              ]
            }),
            200,
          ));

      final service = IctihatService(token: 'test', httpClient: mockClient);
      final sonuclar = await service.ara('kıdem tazminatı');
      expect(sonuclar.length, 1);
      expect(sonuclar.first.baslik, contains('Yargıtay'));
    });

    test('ara — hata varsa boş liste döner', () async {
      final mockClient = MockClient((_) async =>
          http.Response('{}', 500));

      final service = IctihatService(token: 'test', httpClient: mockClient);
      final sonuclar = await service.ara('test');
      expect(sonuclar, isEmpty);
    });
  });
}
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
cd mobile && flutter test test/ictihat_service_test.dart
```

- [ ] **Step 3: `ictihat_service.dart` oluştur**

```dart
// mobile/lib/ictihat/ictihat_service.dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class IctihatSonuc {
  final String id;
  final String baslik;
  final String ozet;
  final String tarih;

  const IctihatSonuc({
    required this.id,
    required this.baslik,
    required this.ozet,
    required this.tarih,
  });

  factory IctihatSonuc.fromJson(Map<String, dynamic> j) => IctihatSonuc(
        id: j['id']?.toString() ?? '',
        baslik: j['baslik'] as String? ?? '',
        ozet: j['ozet'] as String? ?? '',
        tarih: j['tarih'] as String? ?? '',
      );
}

class IctihatService {
  final String _token;
  final http.Client _httpClient;

  IctihatService({required String token, http.Client? httpClient})
      : _token = token,
        _httpClient = httpClient ?? http.Client();

  Future<List<IctihatSonuc>> ara(String sorgu) async {
    try {
      final r = await _httpClient.post(
        Uri.parse('$kApiBase/api/ictihat/ara'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $_token',
        },
        body: jsonEncode({'sorgu': sorgu}),
      ).timeout(const Duration(seconds: 20));

      if (r.statusCode != 200) return [];
      final veri = jsonDecode(r.body) as Map<String, dynamic>;
      final liste = veri['sonuclar'] as List? ?? [];
      return liste
          .map((e) => IctihatSonuc.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return [];
    }
  }
}
```

- [ ] **Step 4: `ictihat_screen.dart` oluştur**

```dart
// mobile/lib/ictihat/ictihat_screen.dart
import 'package:flutter/material.dart';
import 'package:speech_to_text/speech_to_text.dart';
import '../auth/auth_service.dart';
import 'ictihat_service.dart';
import 'ictihat_detay.dart';

class IctihatScreen extends StatefulWidget {
  const IctihatScreen({super.key});

  @override
  State<IctihatScreen> createState() => _IctihatScreenState();
}

class _IctihatScreenState extends State<IctihatScreen> {
  final _araCtrl = TextEditingController();
  final _stt = SpeechToText();
  List<IctihatSonuc> _sonuclar = [];
  bool _araniyor = false;
  bool _dinliyor = false;
  bool _sttHazir = false;
  IctihatService? _service;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    final token = await AuthService().tokenGetir();
    if (token != null) {
      _service = IctihatService(token: token);
    }
    final hazir = await _stt.initialize(
      onError: (_) => setState(() => _dinliyor = false),
      onStatus: (s) {
        if (s == 'done' || s == 'notListening') {
          setState(() => _dinliyor = false);
          if (_araCtrl.text.isNotEmpty) _ara();
        }
      },
    );
    if (mounted) setState(() => _sttHazir = hazir);
  }

  Future<void> _ara() async {
    if (_service == null || _araCtrl.text.isEmpty) return;
    setState(() { _araniyor = true; _sonuclar = []; });
    final sonuclar = await _service!.ara(_araCtrl.text.trim());
    if (mounted) setState(() { _sonuclar = sonuclar; _araniyor = false; });
  }

  Future<void> _sesliAra() async {
    if (!_sttHazir) return;
    if (_dinliyor) {
      await _stt.stop();
      setState(() => _dinliyor = false);
      return;
    }
    setState(() => _dinliyor = true);
    await _stt.listen(
      onResult: (r) {
        setState(() => _araCtrl.text = r.recognizedWords);
      },
      localeId: 'tr_TR',
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('İçtihat Ara')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _araCtrl,
                    decoration: InputDecoration(
                      hintText: 'Hukuki konu veya karar no...',
                      border: const OutlineInputBorder(),
                      suffixText: _dinliyor ? 'Dinleniyor...' : null,
                    ),
                    onSubmitted: (_) => _ara(),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton(
                  icon: Icon(_dinliyor ? Icons.mic : Icons.mic_none),
                  color: _dinliyor ? Colors.red : null,
                  tooltip: 'Sesli Ara',
                  onPressed: _sttHazir ? _sesliAra : null,
                ),
                IconButton(
                  icon: const Icon(Icons.search),
                  onPressed: _ara,
                ),
              ],
            ),
          ),
          if (_araniyor) const LinearProgressIndicator(),
          if (!_araniyor && _sonuclar.isEmpty && _araCtrl.text.isNotEmpty)
            const Padding(
              padding: EdgeInsets.all(16),
              child: Text('Sonuç bulunamadı.'),
            ),
          Expanded(
            child: ListView.separated(
              itemCount: _sonuclar.length,
              separatorBuilder: (_, __) => const Divider(height: 1),
              itemBuilder: (_, i) {
                final s = _sonuclar[i];
                return ListTile(
                  title: Text(s.baslik,
                      maxLines: 2, overflow: TextOverflow.ellipsis),
                  subtitle: Text(s.ozet,
                      maxLines: 2, overflow: TextOverflow.ellipsis),
                  trailing: Text(s.tarih,
                      style: Theme.of(context).textTheme.bodySmall),
                  onTap: () => Navigator.push(
                    context,
                    MaterialPageRoute(builder: (_) => IctihatDetay(sonuc: s)),
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
```

- [ ] **Step 5: `ictihat_detay.dart` oluştur**

```dart
// mobile/lib/ictihat/ictihat_detay.dart
import 'package:flutter/material.dart';
import 'ictihat_service.dart';

class IctihatDetay extends StatelessWidget {
  final IctihatSonuc sonuc;
  const IctihatDetay({super.key, required this.sonuc});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(sonuc.baslik, overflow: TextOverflow.ellipsis)),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(sonuc.tarih,
                style: Theme.of(context).textTheme.bodySmall
                    ?.copyWith(color: Colors.grey)),
            const SizedBox(height: 12),
            Text(sonuc.ozet, style: Theme.of(context).textTheme.bodyLarge),
          ],
        ),
      ),
    );
  }
}
```

- [ ] **Step 6: Android mikrofon izni ekle**

`mobile/android/app/src/main/AndroidManifest.xml` içinde:

```xml
<uses-permission android:name="android.permission.RECORD_AUDIO"/>
```

- [ ] **Step 7: iOS mikrofon izni ekle**

`mobile/ios/Runner/Info.plist` içinde `<dict>` tag'ına ekle:

```xml
<key>NSMicrophoneUsageDescription</key>
<string>İçtihat araması için sesinizi kullanır.</string>
<key>NSSpeechRecognitionUsageDescription</key>
<string>Sesli içtihat araması için konuşma tanıma kullanılır.</string>
```

- [ ] **Step 8: Testleri çalıştır**

```bash
cd mobile && flutter test test/ictihat_service_test.dart
```

Beklenen: 2/2 PASSED

- [ ] **Step 9: `flutter analyze`**

```bash
cd mobile && flutter analyze
```

- [ ] **Step 10: Tüm Flutter testleri**

```bash
cd mobile && flutter test
```

Beklenen: Tüm testler PASSED

- [ ] **Step 11: Commit**

```bash
cd ..
git add mobile/
git commit -m "feat: B36 — ictihat_service + içtihat arama ekranı + sesli arama"
```

---

## Manuel Test Senaryoları

Emülatör veya gerçek cihazda aşağıdaki akışları test et:

**Login:**
1. `api.jussi.tr` erişilebilir olduğunda `jussi`/`jussi2026` ile giriş yap
2. Hatalı şifre ile `"Hatalı"` mesajı görünmeli

**Takvim:**
1. Yeni duruşma ekle → listede görünmeli
2. Duruşmayı sil → listeden kalkmalı
3. Sync butonu → `"X dava aktarıldı"` toastı

**İçtihat:**
1. `"kıdem tazminatı"` yazarak ara → sonuçlar
2. Sonuca tıkla → detay ekranı
3. Mikrofon butonuna bas → `"Dinleniyor..."` görünmeli → konuş → arama tetiklenmeli

**FCM:**
1. APNs izni isteniyor mu? (iOS)
2. FCM token backend'e kaydedildi mi? (`GET /api/mobil/fcm-token` ile kontrol et)

## Geliştirme Notları

**`intl` Türkçe locale:** `pubspec.yaml`'a `flutter_localizations` ekleyip `MaterialApp`'a `localizationsDelegates` vermek gerekmeyebilir, ama `initializeDateFormatting('tr_TR', null)` zorunludur.

**Sesli arama STT kalitesi:** `speech_to_text` cihaz modeliyle değişir. `_araCtrl` düzenlenebilir bırakıldı — kullanıcı tanınan metni düzeltebilir.

**`POST /api/ictihat/ara` request formatı:** Mevcut backend endpoint'in beklediği body yapısına göre `IctihatService.ara()` içindeki `jsonEncode` güncellenebilir. Mevcut endpoint `{"sorgu": "..."}` bekliyorsa bu plan doğrudur; farklı bir format varsa `ictihat_service.dart:line ~40` güncellenir.
