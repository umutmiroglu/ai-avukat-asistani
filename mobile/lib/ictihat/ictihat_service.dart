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
      final veri = jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
      final liste = veri['sonuclar'] as List? ?? [];
      return liste
          .map((e) => IctihatSonuc.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return [];
    }
  }
}
