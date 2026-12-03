import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:crypto/crypto.dart' as crypto;
import 'package:path_provider/path_provider.dart';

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
  final StreamController<Map<String, dynamic>> _events = StreamController.broadcast();
  Stream<Map<String, dynamic>> get events => _events.stream;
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

  bool sendSocket(Map<String, dynamic> event) {
    final socket = _socket;
    if (socket == null || socket.readyState != WebSocket.open) return false;
    socket.add(jsonEncode(event));
    return true;
  }

  Future<Map<String, dynamic>> uploadFile(String roomId, File file, String name) async {
    if (server == null || _session == null) throw LinkoraError('Sign in first.');
    final size = await file.length();
    if (size == 0 || size > 64 * 1024 * 1024) {
      throw LinkoraError('Choose a file between 1 byte and 64 MB.');
    }
    final safeName = name.replaceAll(RegExp(r'[\\/\r\n"]'), '_');
    final boundary = 'linkora-${messageId()}';
    final request = await _client.postUrl(Uri.parse('$server/api/rooms/$roomId/files'))
      .timeout(const Duration(seconds: 15));
    request.followRedirects = false;
    request.headers.set(HttpHeaders.cookieHeader, 'linkora_session=$_session');
    request.headers.set(HttpHeaders.contentTypeHeader, 'multipart/form-data; boundary=$boundary');
    request.write('--$boundary\r\nContent-Disposition: form-data; name="file"; filename="$safeName"\r\nContent-Type: application/octet-stream\r\n\r\n');
    await request.addStream(file.openRead());
    request.write('\r\n--$boundary--\r\n');
    final response = await request.close().timeout(const Duration(minutes: 3));
    final payload = await utf8.decoder.bind(response).join();
    dynamic decoded;
    try { decoded = jsonDecode(payload); } on FormatException {
      throw LinkoraError('Unexpected upload response.');
    }
    if (response.statusCode >= 300) {
      throw LinkoraError(decoded is Map && decoded['detail'] is String
        ? decoded['detail'] as String : 'Upload failed (${response.statusCode}).');
    }
    if (decoded is! Map) throw LinkoraError('Unexpected upload response.');
    return Map<String, dynamic>.from(decoded);
  }

  Future<File> downloadFile(String fileId, String name, String expectedHash,
      {void Function(int received, int total)? onProgress}) async {
    if (server == null || _session == null) throw LinkoraError('Sign in first.');
    if (!RegExp(r'^[a-f0-9]{32}$').hasMatch(fileId) ||
        !RegExp(r'^[a-f0-9]{64}$').hasMatch(expectedHash)) {
      throw LinkoraError('Invalid file metadata.');
    }
    final request = await _client.getUrl(Uri.parse('$server/api/files/$fileId'))
      .timeout(const Duration(seconds: 15));
    request.followRedirects = false;
    request.headers.set(HttpHeaders.cookieHeader, 'linkora_session=$_session');
    final response = await request.close().timeout(const Duration(seconds: 30));
    if (response.statusCode != 200) {
      final body = await utf8.decoder.bind(response).join();
      try {
        final detail = jsonDecode(body);
        if (detail is Map && detail['detail'] is String) {
          throw LinkoraError(detail['detail'] as String);
        }
      } on FormatException { /* Use status below. */ }
      throw LinkoraError('Download failed (${response.statusCode}).');
    }
    final serverHash = response.headers.value('X-Content-SHA256');
    if (serverHash != expectedHash) throw LinkoraError('File integrity header mismatch.');
    final root = await getApplicationDocumentsDirectory();
    final directory = Directory('${root.path}/Linkora Downloads');
    await directory.create(recursive: true);
    final safeName = name.split(RegExp(r'[\\/]')).last.replaceAll(
      RegExp(r'[\x00-\x1f]'), '_');
    final file = File('${directory.path}/$fileId-${safeName.isEmpty ? 'download' : safeName}');
    final sink = file.openWrite();
    try {
      var received = 0;
      await for (final chunk in response) {
        sink.add(chunk);
        received += chunk.length;
        onProgress?.call(received, response.contentLength);
      }
      await sink.close();
      final digest = await crypto.sha256.bind(file.openRead()).first;
      if (digest.toString() != expectedHash) throw LinkoraError('File integrity check failed.');
      return file;
    } catch (_) {
      await sink.close();
      await file.delete().catchError((Object _) => file);
      rethrow;
    }
  }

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
      socket.listen((raw) {
        try {
          final message = jsonDecode(raw as String);
          if (message is! Map) return;
          final event = Map<String, dynamic>.from(message);
          if (event['type'] == 'ping') socket.add('{"type":"ping"}');
          if (!_events.isClosed) _events.add(event);
          if (['request', 'rooms_changed', 'request_decision', 'message', 'game']
              .contains(event['type'])) {
            updates.value++;
          }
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
    _events.close();
    updates.dispose();
  }
}
