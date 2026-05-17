// mobile/lib/auth/auth_service.dart
import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class AuthService {
  final FlutterSecureStorage _storage;
  final http.Client _httpClient;

  AuthService({
    http.Client? httpClient,
    FlutterSecureStorage? storage,
  })  : _httpClient = httpClient ?? http.Client(),
        _storage = storage ?? const FlutterSecureStorage();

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
