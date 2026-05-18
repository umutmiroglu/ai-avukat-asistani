// mobile/lib/ocr/ocr_service.dart
import 'dart:convert';
import 'dart:typed_data';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class OcrService {
  final String _token;
  final http.Client _httpClient;

  OcrService({required String token, http.Client? httpClient})
      : _token = token,
        _httpClient = httpClient ?? http.Client();

  Future<String?> gorseldenMetinCikar(
    Uint8List gorselBytes, {
    required String dosyaAdi,
    required String mimeType,
  }) async {
    try {
      final uri = Uri.parse('$kApiBase/api/mobil/ocr');
      final istek = http.MultipartRequest('POST', uri)
        ..headers['Authorization'] = 'Bearer $_token'
        ..files.add(http.MultipartFile.fromBytes(
          'dosya',
          gorselBytes,
          filename: dosyaAdi,
        ));

      final akisCevap = await _httpClient.send(istek).timeout(
            const Duration(seconds: 30),
          );
      final cevap = await http.Response.fromStream(akisCevap);
      if (cevap.statusCode != 200) return null;
      final veri = jsonDecode(utf8.decode(cevap.bodyBytes)) as Map<String, dynamic>;
      return veri['metin'] as String?;
    } catch (_) {
      return null;
    }
  }
}
