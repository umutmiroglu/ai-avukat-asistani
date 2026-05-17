// mobile/lib/takvim/takvim_service.dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/constants.dart';

class Durusma {
  final String id;
  final String davaAdi;
  final String mahkeme;
  final String tarih;
  final String aciklama;
  final String kaynak;

  const Durusma({
    required this.id,
    required this.davaAdi,
    required this.mahkeme,
    required this.tarih,
    required this.aciklama,
    required this.kaynak,
  });

  factory Durusma.fromJson(Map<String, dynamic> j) => Durusma(
        id: j['id'] as String,
        davaAdi: j['dava_adi'] as String,
        mahkeme: j['mahkeme'] as String,
        tarih: j['tarih'] as String,
        aciklama: j['aciklama'] as String? ?? '',
        kaynak: j['kaynak'] as String? ?? 'manuel',
      );
}

class TakvimService {
  final String _token;
  final http.Client _httpClient;

  TakvimService({required String token, http.Client? httpClient})
      : _token = token,
        _httpClient = httpClient ?? http.Client();

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer $_token',
      };

  Future<List<Durusma>> listele() async {
    final r = await _httpClient.get(
      Uri.parse('$kApiBase/api/mobil/takvim'),
      headers: _headers,
    );
    if (r.statusCode != 200) return [];
    final liste = jsonDecode(r.body) as List;
    return liste.map((e) => Durusma.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Durusma?> ekle({
    required String davaAdi,
    required String mahkeme,
    required String tarih,
    String aciklama = '',
  }) async {
    final r = await _httpClient.post(
      Uri.parse('$kApiBase/api/mobil/takvim'),
      headers: _headers,
      body: jsonEncode({
        'dava_adi': davaAdi,
        'mahkeme': mahkeme,
        'tarih': tarih,
        'aciklama': aciklama,
      }),
    );
    if (r.statusCode != 200) return null;
    return Durusma.fromJson(jsonDecode(r.body) as Map<String, dynamic>);
  }

  Future<bool> sil(String id) async {
    final r = await _httpClient.delete(
      Uri.parse('$kApiBase/api/mobil/takvim/$id'),
      headers: _headers,
    );
    return r.statusCode == 200;
  }

  Future<Map<String, int>> sync() async {
    final r = await _httpClient.get(
      Uri.parse('$kApiBase/api/mobil/takvim/sync'),
      headers: _headers,
    );
    if (r.statusCode != 200) {
      return {'aktarilan': 0, 'zaten_mevcut': 0, 'tarih_bulunamayan': 0};
    }
    final veri = jsonDecode(r.body) as Map<String, dynamic>;
    return {
      'aktarilan': veri['aktarilan'] as int,
      'zaten_mevcut': veri['zaten_mevcut'] as int,
      'tarih_bulunamayan': veri['tarih_bulunamayan'] as int,
    };
  }
}
