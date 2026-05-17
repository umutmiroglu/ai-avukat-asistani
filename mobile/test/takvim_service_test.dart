// mobile/test/takvim_service_test.dart
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jussi_mobile/takvim/takvim_service.dart';

http.Response _utf8Response(String body, int statusCode) {
  return http.Response.bytes(utf8.encode(body), statusCode,
      headers: {'content-type': 'application/json; charset=utf-8'});
}

void main() {
  group('TakvimService', () {
    test('listele — duruşmaları döner', () async {
      final mockClient = MockClient((_) async => _utf8Response(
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
      final mockClient = MockClient((_) async => _utf8Response(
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
      expect(d?.id, 'yeni_id');
    });

    test('sil — true döner (200)', () async {
      final mockClient = MockClient((_) async =>
          _utf8Response('{"durum":"silindi"}', 200));

      final service = TakvimService(token: 'test_token', httpClient: mockClient);
      final sonuc = await service.sil('abc');
      expect(sonuc, isTrue);
    });
  });
}
