// mobile/lib/core/api_client.dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'constants.dart';

class ApiClient {
  final String _baseUrl;
  final String? _token;

  const ApiClient({String baseUrl = kApiBase, String? token})
      : _baseUrl = baseUrl,
        _token = token;

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (_token != null) 'Authorization': 'Bearer $_token',
      };

  Future<http.Response> get(String path) =>
      http.get(Uri.parse('$_baseUrl$path'), headers: _headers)
          .timeout(const Duration(seconds: 15));

  Future<http.Response> post(String path, Map<String, dynamic> body) =>
      http.post(
        Uri.parse('$_baseUrl$path'),
        headers: _headers,
        body: jsonEncode(body),
      ).timeout(const Duration(seconds: 15));

  Future<http.Response> put(String path, Map<String, dynamic> body) =>
      http.put(
        Uri.parse('$_baseUrl$path'),
        headers: _headers,
        body: jsonEncode(body),
      ).timeout(const Duration(seconds: 15));

  Future<http.Response> delete(String path) =>
      http.delete(Uri.parse('$_baseUrl$path'), headers: _headers)
          .timeout(const Duration(seconds: 15));
}
