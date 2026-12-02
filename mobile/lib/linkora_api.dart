import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class LinkoraError implements Exception {
  final String message;
  LinkoraError(this.message);
  @override
  String toString() => message;
}

class LinkoraApi {
  static const previewServer = 'https://linkora-preview-api.onrender.com';
  static const _storage = FlutterSecureStorage();
  static const _serverKey = 'linkora_server';
  static const _sessionKey = 'linkora_session';
  final HttpClient _client = HttpClient()..connectionTimeout = const Duration(seconds: 12);
  final ValueNotifier<int> updates = ValueNotifier(0);
  String? server;
  String? _session;
  WebSocket? _socket;
  Timer? _reconnect;
  bool _closed = false;

  bool get signedIn => _session != null;

  Future<bool> restore() async {
    server = await _storage.read(key: _serverKey);
    _session = await _storage.read(key: _sessionKey);
    if (server == null || _session == null) return false;
    try {
      await get('/api/me');
      connectSocket();
      return true;
    } catch (_) {
      await _storage.delete(key: _sessionKey);
      _session = null;
      return false;
    }
  }

  static String validateServer(String raw) {
    final u = Uri.tryParse(raw.trim());
    if (u == null || u.host.isEmpty || u.userInfo.isNotEmpty || u.hasQuery ||
        u.hasFragment || (u.path.isNotEmpty && u.path != '/')) {
      throw LinkoraError('Enter a server origin such as https://example.com');
    }
    final local = u.host == 'localhost' || u.host == '127.0.0.1' || u.host == '10.0.2.2';
    if (u.scheme != 'https' && !(local && u.scheme == 'http')) {
      throw LinkoraError('Use HTTPS. HTTP is allowed only for local development.');
    }
    return u.origin;
  }

  Future<void> setServer(String raw) async {
    final next = validateServer(raw);
    if (server != next) {
      await logout(localOnly: true);
      server = next;
      await _storage.write(key: _serverKey, value: next);
    }
  }

  Future<dynamic> get(String path) => _request('GET', path);
  Future<dynamic> post(String path, [Map<String, dynamic>? body]) => _request('POST', path, body);

  Future<dynamic> _request(String method, String path, [Map<String, dynamic>? body]) async {
    if (server == null) throw LinkoraError('Set your trusted Linkora server first.');
    try {
      final request = await _client.openUrl(method, Uri.parse('$server$path'))
          .timeout(const Duration(seconds: 15));
      request.followRedirects = false;
      request.headers.set(HttpHeaders.acceptHeader, 'application/json');
      if (_session != null) request.headers.set(HttpHeaders.cookieHeader, 'linkora_session=$_session');
      if (body != null) {
        request.headers.contentType = ContentType.json;
        request.write(jsonEncode(body));
      }
      final response = await request.close().timeout(const Duration(seconds: 25));
      final text = await utf8.decoder.bind(response).join();
      final data = text.isEmpty ? null : jsonDecode(text);
      if (response.statusCode >= 300) {
        final detail = data is Map ? data['detail'] : null;
        throw LinkoraError(detail is String ? detail : 'Server error ${response.statusCode}');
      }
      for (final cookie in response.cookies) {
        if (cookie.name == 'linkora_session' && cookie.value.isNotEmpty) {
          _session = cookie.value;
          await _storage.write(key: _sessionKey, value: _session);
        }
      }
      return data;
    } on LinkoraError {
      rethrow;
    } on SocketException {
      throw LinkoraError('Server unreachable. Check the address and connection.');
    } on TimeoutException {
      throw LinkoraError('Server did not respond. Try again.');
    } on HandshakeException {
      throw LinkoraError('Could not verify the server certificate.');
    } on FormatException {
      throw LinkoraError('Unexpected server response.');
    }
  }

  Future<Map<String, dynamic>> login(String name, String password, {String? otp}) async {
    final data = await post('/api/login', {
      'username': name.trim(), 'password': password,
      if (otp != null && otp.isNotEmpty) 'otp': otp.trim(),
    });
    connectSocket();
    return Map<String, dynamic>.from(data as Map);
  }

  Future<Map<String, dynamic>> register(String name, String display, String password) async {
    final data = await post('/api/register', {
      'username': name.trim(), 'display': display.trim(), 'password': password,
    });
    connectSocket();
    return Map<String, dynamic>.from(data as Map);
  }

  void connectSocket() {
    _reconnect?.cancel();
    _socket?.close();
    if (_closed || _session == null || server == null) return;
    final endpoint = Uri.parse(server!).replace(scheme: server!.startsWith('https:') ? 'wss' : 'ws', path: '/ws');
    WebSocket.connect(endpoint.toString(), headers: {HttpHeaders.cookieHeader: 'linkora_session=$_session'})
        .then((socket) {
      if (_closed || _session == null) { socket.close(); return; }
      _socket = socket;
      socket.listen((event) {
        try {
          final message = jsonDecode(event as String);
          if (message is Map && message['type'] == 'ping') socket.add('{"type":"ping"}');
          updates.value++;
        } catch (_) { /* Ignore malformed events; the next refresh is authoritative. */ }
      }, onDone: _scheduleReconnect, onError: (_) => _scheduleReconnect());
    }).catchError((Object _) { _scheduleReconnect(); return null; });
  }

  void _scheduleReconnect() {
    if (_closed || _session == null) return;
    _reconnect?.cancel();
    _reconnect = Timer(const Duration(seconds: 4), connectSocket);
  }

  Future<void> logout({bool localOnly = false}) async {
    if (!localOnly && _session != null) {
      try { await post('/api/logout'); } catch (_) { /* Always clear this device. */ }
    }
    _reconnect?.cancel();
    await _socket?.close();
    _socket = null;
    _session = null;
    await _storage.delete(key: _sessionKey);
    updates.value++;
  }

  static String messageId() {
    final random = Random.secure();
    return base64Url.encode(List.generate(18, (_) => random.nextInt(256)));
  }

  void dispose() {
    _closed = true;
    _reconnect?.cancel();
    _socket?.close();
    _client.close(force: true);
    updates.dispose();
  }
}
