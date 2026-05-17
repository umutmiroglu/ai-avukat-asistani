// mobile/test/auth_service_test.dart
import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jussi_mobile/auth/auth_service.dart';

/// In-memory stub — avoids MissingPluginException in headless test runner.
class _FakeStorage extends Fake implements FlutterSecureStorage {
  final Map<String, String> _data = {};

  @override
  Future<void> write({
    required String key,
    required String? value,
    IOSOptions? iOptions,
    AndroidOptions? aOptions,
    LinuxOptions? lOptions,
    WebOptions? webOptions,
    MacOsOptions? mOptions,
    WindowsOptions? wOptions,
  }) async {
    if (value != null) _data[key] = value;
  }

  @override
  Future<String?> read({
    required String key,
    IOSOptions? iOptions,
    AndroidOptions? aOptions,
    LinuxOptions? lOptions,
    WebOptions? webOptions,
    MacOsOptions? mOptions,
    WindowsOptions? wOptions,
  }) async =>
      _data[key];

  @override
  Future<void> delete({
    required String key,
    IOSOptions? iOptions,
    AndroidOptions? aOptions,
    LinuxOptions? lOptions,
    WebOptions? webOptions,
    MacOsOptions? mOptions,
    WindowsOptions? wOptions,
  }) async {
    _data.remove(key);
  }
}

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

      final service = AuthService(
        httpClient: mockClient,
        storage: _FakeStorage(),
      );
      final token = await service.girisYap('jussi', 'jussi2026');
      expect(token, 'test_jwt_token');
    });

    test('giris_yap — 401 yanıtında null döner', () async {
      final mockClient = MockClient((_) async =>
          http.Response('{"detail":"Hatalı şifre"}', 401));

      final service = AuthService(
        httpClient: mockClient,
        storage: _FakeStorage(),
      );
      final token = await service.girisYap('jussi', 'yanlis');
      expect(token, isNull);
    });
  });
}
