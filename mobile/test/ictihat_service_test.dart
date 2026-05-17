// mobile/test/ictihat_service_test.dart
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jussi_mobile/ictihat/ictihat_service.dart';

void main() {
  group('IctihatService', () {
    test('ara — sonuçları döner', () async {
      final mockClient = MockClient((_) async => http.Response.bytes(
            utf8.encode(jsonEncode({
              'sonuclar': [
                {
                  'id': '1',
                  'baslik': 'Yargıtay 9. HD Kararı',
                  'ozet': 'Kıdem tazminatı...',
                  'tarih': '2024-05-10'
                }
              ]
            })),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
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
