// mobile/test/profil_service_test.dart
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
