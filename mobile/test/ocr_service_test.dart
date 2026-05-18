// mobile/test/ocr_service_test.dart
import 'dart:convert';
import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:jussi_mobile/ocr/ocr_service.dart';

void main() {
  group('OcrService', () {
    test('gorseldenMetinCikar — başarılı yanıtta metin döner', () async {
      final mockClient = MockClient((request) async {
        return http.Response.bytes(
          utf8.encode(jsonEncode({'metin': 'Yargıtay kararı test'})),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      });

      final service = OcrService(token: 'test', httpClient: mockClient);
      final metin = await service.gorseldenMetinCikar(
        Uint8List.fromList([1, 2, 3]),
        dosyaAdi: 'test.jpg',
        mimeType: 'image/jpeg',
      );
      expect(metin, 'Yargıtay kararı test');
    });

    test('gorseldenMetinCikar — hata varsa null döner', () async {
      final mockClient = MockClient((_) async =>
          http.Response('{"detail":"OCR hatası"}', 500));

      final service = OcrService(token: 'test', httpClient: mockClient);
      final metin = await service.gorseldenMetinCikar(
        Uint8List.fromList([1, 2, 3]),
        dosyaAdi: 'test.jpg',
        mimeType: 'image/jpeg',
      );
      expect(metin, isNull);
    });
  });
}
