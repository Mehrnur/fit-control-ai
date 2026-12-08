import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:supabase_flutter/supabase_flutter.dart';

import 'config.dart';

class ApiException implements Exception {
  ApiException(this.status, this.body);
  final int status;
  final String body;
  @override
  String toString() => status == 0
      ? 'Bu funksiya uchun server kerak (ilova hozir oflayn rejimda).'
      : 'API $status: $body';
}

/// Talks to the FastAPI backend with the Supabase access token.
class ApiClient {
  ApiClient({http.Client? client, String? baseUrl, String? Function()? token})
      : _offline = client == null && baseUrl == null && AppConfig.offlineOnly,
        _http = client ?? http.Client(),
        _base = baseUrl ?? AppConfig.apiBaseUrl,
        _token = token ?? (() => AppConfig.offlineOnly ? null : Supabase.instance.client.auth.currentSession?.accessToken);

  final http.Client _http;
  final String _base;
  final String? Function() _token;

  /// Tests inject their own client/baseUrl, so only the default (unconfigured) client is offline.
  final bool _offline;

  void _requireServer() {
    if (_offline) throw ApiException(0, 'offline');
  }

  Map<String, String> get _headers {
    final t = _token();
    return {'Content-Type': 'application/json', if (t != null) 'Authorization': 'Bearer $t'};
  }

  Uri _u(String path, [Map<String, String?>? q]) =>
      Uri.parse('$_base$path').replace(queryParameters: q == null ? null : {for (final e in q.entries) if (e.value != null) e.key: e.value!});

  Future<dynamic> get(String path, [Map<String, String?>? q]) async {
    _requireServer();
    final r = await _http.get(_u(path, q), headers: _headers).timeout(const Duration(seconds: 15));
    return _decode(r);
  }

  Future<dynamic> post(String path, Object body) async {
    _requireServer();
    final r = await _http.post(_u(path), headers: _headers, body: jsonEncode(body)).timeout(const Duration(seconds: 30));
    return _decode(r);
  }

  Future<void> delete(String path) async {
    _requireServer();
    final r = await _http.delete(_u(path), headers: _headers).timeout(const Duration(seconds: 15));
    if (r.statusCode >= 300) throw ApiException(r.statusCode, r.body);
  }

  Future<Uint8List> download(String path, [Map<String, String?>? q]) async {
    _requireServer();
    final r = await _http.get(_u(path, q), headers: _headers).timeout(const Duration(minutes: 2));
    if (r.statusCode >= 300) throw ApiException(r.statusCode, r.body);
    return r.bodyBytes;
  }

  Future<dynamic> uploadImage(String path, Uint8List bytes, String filename, String mime) async {
    _requireServer();
    final req = http.MultipartRequest('POST', _u(path))
      ..headers.addAll({..._headers}..remove('Content-Type'))
      ..files.add(http.MultipartFile.fromBytes('image', bytes, filename: filename,
          contentType: http.MediaType.parse(mime)));
    final r = await http.Response.fromStream(await _http.send(req).timeout(const Duration(seconds: 90)));
    return _decode(r);
  }

  dynamic _decode(http.Response r) {
    if (r.statusCode >= 300) throw ApiException(r.statusCode, utf8.decode(r.bodyBytes));
    if (r.bodyBytes.isEmpty) return null;
    return jsonDecode(utf8.decode(r.bodyBytes));
  }
}
