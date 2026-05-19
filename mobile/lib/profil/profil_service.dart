// mobile/lib/profil/profil_service.dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class ProfilService {
  final String _token;
  final http.Client _httpClient;

  ProfilService({required String token, http.Client? httpClient})
      : _token = token,
        _httpClient = httpClient ?? http.Client();

  Future<Map<String, dynamic>> bilgiGetir() async {
    try {
      final yanit = await _httpClient
          .get(
            Uri.parse('$kApiBase/api/kullanici/ben'),
            headers: {'Authorization': 'Bearer $_token'},
          )
          .timeout(const Duration(seconds: 20));
      if (yanit.statusCode == 200) {
        return jsonDecode(utf8.decode(yanit.bodyBytes)) as Map<String, dynamic>;
      }
      return {};
    } catch (_) {
      return {};
    }
  }
}
