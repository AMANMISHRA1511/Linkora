import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:linkora_flutter/linkora_api.dart';
import 'package:linkora_flutter/main.dart';

class _CodeApi extends LinkoraApi {
  _CodeApi() { server = LinkoraApi.previewServer; }

  @override
  Future<bool> restore() async => true;

  @override
  Future<dynamic> get(String path) async {
    if (path == '/api/me') {
      return {'id': 'person-1', 'username': 'person1', 'display': 'Tester'};
    }
    if (path == '/api/rooms' || path == '/api/requests') return <dynamic>[];
    if (path == '/api/rooms/room-1/game') return null;
    if (path == '/api/rooms/room-1/messages') return <dynamic>[];
    if (path == '/api/video/config') return {'peertube_hosts': ['framatube.org']};
    throw StateError('Unexpected GET $path');
  }

  @override
  Future<dynamic> post(String path, [Map<String, dynamic>? body]) async {
    if (path == '/api/pair/code') return {'code': '123456'};
    if (path == '/api/pair/username') return {'status': 'pending', 'request_id': 'req-1'};
    if (path == '/api/rooms/room-1/game') {
      return {
        'board': '.........', 'turn': 'X', 'winner': '', 'x': 'person-1', 'o': 'person-2',
      };
    }
    throw StateError('Unexpected POST $path');
  }
}

class _GuestApi extends LinkoraApi {
  @override
  Future<bool> restore() async => false;
}

class _InviteApi extends _CodeApi {
  final incoming = StreamController<Map<String, dynamic>>.broadcast();
  Map<String, dynamic>? declined;
  @override
  Stream<Map<String, dynamic>> get events => incoming.stream;
  @override
  Future<dynamic> get(String path) async {
    if (path == '/api/rooms') {
      return <dynamic>[
        {'id': 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'title': 'Riya', 'kind': 'chat'}];
    }
    return super.get(path);
  }
  @override
  bool sendSocket(Map<String, dynamic> event) {
    declined = event;
    return true;
  }
}

void main() {
  testWidgets('Incoming call asks for consent and decline signals caller', (tester) async {
    final api = _InviteApi();
    await tester.pumpWidget(MaterialApp(home: LinkoraHome(client: api)));
    await tester.pumpAndSettle();
    api.incoming.add({'type': 'call_invite',
      'room_id': 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'from': 'person-2',
      'display': 'Riya', 'video': true});
    await tester.pumpAndSettle();
    expect(find.text('Incoming video call'), findsOneWidget);
    await tester.tap(find.text('Decline'));
    await tester.pumpAndSettle();
    expect(api.declined?['type'], 'call_decline');
    expect(tester.takeException(), isNull);
    await api.incoming.close();
  });

  testWidgets('Login and registration keep the server address in settings', (tester) async {
    await tester.pumpWidget(MaterialApp(home: LinkoraHome(client: _GuestApi())));
    await tester.pumpAndSettle();
    expect(find.text('Good to have you back.'), findsOneWidget);
    expect(find.text('Sign in'), findsOneWidget);
    expect(find.text('Trusted server HTTPS address'), findsNothing);
    await tester.scrollUntilVisible(find.text('New here? Create an account'), 180,
      scrollable: find.byType(Scrollable).first);
    await tester.tap(find.text('New here? Create an account'));
    await tester.pumpAndSettle();
    await tester.drag(find.byType(ListView).first, const Offset(0, 500));
    await tester.pumpAndSettle();
    expect(find.text('Your space starts here.'), findsOneWidget);
    expect(find.text('Your name'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Server settings'), 180,
      scrollable: find.byType(Scrollable).first);
    await tester.ensureVisible(find.text('Server settings'));
    await tester.pumpAndSettle();
    expect(find.text('Server settings'), findsOneWidget);
    await tester.tap(find.text('Server settings'));
    await tester.pumpAndSettle();
    expect(find.text('Trusted server HTTPS address'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('My code screen opens and closes without a framework error', (tester) async {
    await tester.pumpWidget(MaterialApp(home: LinkoraHome(client: _CodeApi())));
    await tester.pumpAndSettle();
    expect(find.text('My code'), findsOneWidget);
    expect(find.text('Quick actions'), findsOneWidget);

    await tester.tap(find.text('My code'));
    await tester.pumpAndSettle();
    expect(find.text('123456'), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  testWidgets('Connect prompt closes without a disposed text field', (tester) async {
    await tester.pumpWidget(MaterialApp(home: LinkoraHome(client: _CodeApi())));
    await tester.pumpAndSettle();
    await tester.tap(find.text('More').last);
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Use a connection code'));
    await tester.tap(find.text('Use a connection code'));
    await tester.pumpAndSettle();
    expect(find.text('Their six-digit code'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  testWidgets('Username connection sends an approval request without a code', (tester) async {
    await tester.pumpWidget(MaterialApp(home: LinkoraHome(client: _CodeApi())));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Find username'));
    await tester.pumpAndSettle();
    expect(find.text('Their exact username'), findsOneWidget);
    await tester.enterText(find.byType(TextField).last, 'person2');
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Connection request sent'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Navigation switches among real chat, meeting and profile screens', (tester) async {
    await tester.pumpWidget(MaterialApp(home: LinkoraHome(client: _CodeApi())));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Chats').last);
    await tester.pumpAndSettle();
    expect(find.text('No chats yet'), findsOneWidget);
    await tester.tap(find.text('Meetings').last);
    await tester.pumpAndSettle();
    expect(find.text('No meetings yet'), findsOneWidget);
    await tester.tap(find.text('Calls').last);
    await tester.pumpAndSettle();
    expect(find.text('Internet calls'), findsOneWidget);
    expect(find.text('Six-digit connection code'), findsOneWidget);
    expect(find.text('Connect by username'), findsOneWidget);
    await tester.tap(find.text('More').last);
    await tester.pumpAndSettle();
    expect(find.text('Invite from contacts'), findsOneWidget);
    expect(find.text('Refer a friend'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Music and video'), 180,
      scrollable: find.byType(Scrollable).last);
    await tester.drag(find.byType(Scrollable).last, const Offset(0, -220));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Music and video'));
    await tester.pumpAndSettle();
    expect(find.text('JioSaavn links'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Find your next track'), 180,
      scrollable: find.byType(Scrollable).last);
    expect(find.text('Find your next track'), findsOneWidget);
    await tester.tap(find.text('Video').last);
    await tester.pumpAndSettle();
    expect(find.text('Find a video'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Profile'));
    await tester.pumpAndSettle();
    expect(find.text('LINKORA ID'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Game screen starts a backend game and renders its board', (tester) async {
    await tester.pumpWidget(MaterialApp(home: GamePage(api: _CodeApi(),
      room: {'id': 'room-1', 'title': 'Friends'})));
    await tester.pumpAndSettle();
    expect(find.text('Start game'), findsOneWidget);
    await tester.ensureVisible(find.text('Start game'));
    await tester.tap(find.text('Start game'));
    await tester.pumpAndSettle();
    expect(find.text('X to play'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Chat exposes a real file attachment action', (tester) async {
    await tester.pumpWidget(MaterialApp(home: ChatPage(api: _CodeApi(),
      room: {'id': 'room-1', 'title': 'Friends', 'kind': 'chat'},
      myId: 'person-1')));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Attach file'), findsOneWidget);
    expect(find.byTooltip('Play tic-tac-toe'), findsOneWidget);
    expect(find.byTooltip('Audio call'), findsOneWidget);
    expect(find.byTooltip('Video call'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
