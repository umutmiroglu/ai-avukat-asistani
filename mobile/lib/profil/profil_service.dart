// mobile/lib/profil/profil_service.dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class ProfilService {
  final String token;
  final http.Client _httpClient;

  ProfilService({required this.token, http.Client? httpClient})
      : _httpClient = httpClient ?? http.Client();

  Future<Map<String, dynamic>> bilgiGetir() async {
    try {
      final yanit = await _httpClient.get(
        Uri.parse('$kApiBase/api/kullanici/ben'),
        headers: {'Authorization': 'Bearer $token'},
      );
      if (yanit.statusCode == 200) {
        return jsonDecode(utf8.decode(yanit.bodyBytes)) as Map<String, dynamic>;
      }
      return {};
    } catch (_) {
      return {};
    }
  }
}
