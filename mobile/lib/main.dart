import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:file_picker/file_picker.dart';
import 'package:just_audio/just_audio.dart';
import 'package:open_filex/open_filex.dart';
import 'package:video_player/video_player.dart';
import 'linkora_api.dart';
import 'call_page.dart';

void main() => runApp(const LinkoraApp());

const navy = Color(0xff10213f);
const indigo = Color(0xff4858c9);
const canvas = Color(0xfff8f9fb);
const inkMuted = Color(0xff66748b);

class LinkoraApp extends StatelessWidget {
  const LinkoraApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Linkora',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(seedColor: indigo, surface: Colors.white),
      scaffoldBackgroundColor: canvas, useMaterial3: true,
      textTheme: const TextTheme(bodyMedium: TextStyle(color: navy),
        bodyLarge: TextStyle(color: navy)),
      filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(
        backgroundColor: indigo, foregroundColor: Colors.white,
        padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 15),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)))),
      appBarTheme: const AppBarTheme(backgroundColor: canvas,
        foregroundColor: navy, elevation: 0),
      cardTheme: CardThemeData(color: Colors.white, elevation: 0,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: Color(0xffe3e7ef)))),
      inputDecorationTheme: InputDecorationTheme(
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15)),
    ),
    darkTheme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: indigo,
        brightness: Brightness.dark), useMaterial3: true),
    home: const LinkoraHome(),
  );
}

class LinkoraHome extends StatefulWidget {
  const LinkoraHome({super.key, this.client});
  final LinkoraApi? client;
  @override
  State<LinkoraHome> createState() => _LinkoraHomeState();
}

class _LinkoraHomeState extends State<LinkoraHome> {
  late final api = widget.client ?? LinkoraApi();
  Map<String, dynamic>? me;
  List<dynamic> rooms = [], requests = [];
  bool loading = true, busy = false, registering = false;
  int selectedTab = 0;
  String? error;
  final server = TextEditingController(), username = TextEditingController();
  final display = TextEditingController(), password = TextEditingController();
  final otp = TextEditingController();
  final callSearch = TextEditingController(), callCode = TextEditingController();
  Timer? refreshTimer;

  @override
  void initState() {
    super.initState();
    api.updates.addListener(_refreshOnEvent);
    _restore();
    refreshTimer = Timer.periodic(const Duration(seconds: 25), (_) {
      if (me != null) refresh();
    });
  }

  Future<void> _restore() async {
    final ok = await api.restore();
    if (!mounted) return;
    server.text = api.server ?? LinkoraApi.previewServer;
    if (ok) {
      try { me = Map<String, dynamic>.from(await api.get('/api/me') as Map); }
      catch (_) { me = null; }
      if (me != null) await refresh();
    }
    if (mounted) setState(() => loading = false);
  }

  void _refreshOnEvent() { if (me != null) refresh(); }

  Future<void> refresh() async {
    try {
      final results = await Future.wait([api.get('/api/rooms'), api.get('/api/requests')]);
      if (!mounted || me == null) return;
      setState(() { rooms = List<dynamic>.from(results[0] as List);
        requests = List<dynamic>.from(results[1] as List); error = null; });
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    }
  }

  Future<void> _authenticate() async {
    setState(() { busy = true; error = null; });
    try {
      await api.setServer(server.text);
      final account = registering
          ? await api.register(username.text, display.text, password.text)
          : await api.login(username.text, password.text, otp: otp.text);
      if (!mounted) return;
      setState(() { me = account; selectedTab = 0; password.clear(); otp.clear(); });
      await refresh();
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    } finally { if (mounted) setState(() => busy = false); }
  }

  Future<String?> _ask(String title, String hint, {bool required = true}) async {
    var value = '';
    final result = await showDialog<String>(context: context, builder: (ctx) => AlertDialog(
      title: Text(title), content: TextField(onChanged: (next) => value = next, autofocus: true,
        decoration: InputDecoration(labelText: hint)),
      actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
        FilledButton(onPressed: () {
          if (!required || value.trim().isNotEmpty) {
            Navigator.pop(ctx, value.trim());
          }
        }, child: const Text('Continue'))],
    ));
    return result;
  }

  void _notice(String message) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _action(Future<dynamic> Function() task, {String? success}) async {
    try {
      await task();
      if (success != null) _notice(success);
      await refresh();
    } catch (e) { _notice(e.toString()); }
  }

  Future<void> _pair() async {
    final code = await _ask('Connect with a person', 'Their six-digit code');
    if (code == null) return;
    if (!RegExp(r'^\d{6}$').hasMatch(code)) { _notice('Enter exactly six digits.'); return; }
    await _action(() => api.post('/api/pair/request', {'code': code}), success: 'Connection request sent');
  }

  Future<void> _myCode() async {
    try {
      final data = await api.post('/api/pair/code') as Map;
      if (!mounted) return;
      final code = data['code']?.toString() ?? '';
      if (!RegExp(r'^\d{6}$').hasMatch(code)) {
        throw LinkoraError('Server returned an invalid connection code.');
      }
      await Navigator.push<void>(context, MaterialPageRoute(
        builder: (_) => ConnectionCodePage(code: code)));
    } catch (e) { _notice(e.toString()); }
  }

  Future<void> _createMeeting() async {
    final title = await _ask('New meeting', 'Meeting name');
    if (title == null) return;
    await _action(() async {
      final result = await api.post('/api/meetings', {'title': title}) as Map;
      if (!mounted) return;
      await Navigator.push<void>(context, MaterialPageRoute(
        builder: (_) => ConnectionCodePage(code: '${result['code']}', meeting: true)));
    });
  }

  Future<void> _joinMeeting() async {
    final code = await _ask('Join meeting', 'Six-digit invitation code');
    if (code == null) return;
    if (!RegExp(r'^\d{6}$').hasMatch(code)) { _notice('Enter exactly six digits.'); return; }
    await _action(() => api.post('/api/meetings/join', {'code': code}), success: 'Join request sent to host');
  }

  Future<void> _signOut() async {
    await api.logout();
    if (mounted) setState(() { me = null; rooms = []; requests = []; error = null; selectedTab = 0; });
  }

  @override
  void dispose() {
    refreshTimer?.cancel(); api.updates.removeListener(_refreshOnEvent); api.dispose();
    for (final c in [server, username, display, password, otp, callSearch, callCode]) { c.dispose(); }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (loading) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    return Scaffold(
      appBar: AppBar(title: const Column(crossAxisAlignment: CrossAxisAlignment.start,
        children: [Text('Linkora', style: TextStyle(fontWeight: FontWeight.w800)),
          Text('Connect Beyond Boundaries', style: TextStyle(fontSize: 11))]),
        actions: [if (me != null) IconButton(tooltip: 'Refresh', onPressed: refresh,
          icon: const Icon(Icons.refresh)), if (me != null) IconButton(tooltip: 'Profile',
          onPressed: () => Navigator.push(context, MaterialPageRoute<void>(
            builder: (_) => Scaffold(appBar: AppBar(title: const Text('Profile')),
              body: ListView(padding: const EdgeInsets.all(20), children: _profileContent())))),
          icon: const Icon(Icons.account_circle_outlined))]),
      body: me == null ? _loginView() : _accountView(),
      bottomNavigationBar: me == null ? null : NavigationBar(
        selectedIndex: selectedTab,
        onDestinationSelected: (index) => setState(() => selectedTab = index),
        backgroundColor: const Color(0xffeef1f7),
        indicatorColor: const Color(0xffdce2ff),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.chat_bubble_outline), selectedIcon: Icon(Icons.chat_bubble), label: 'Chats'),
          NavigationDestination(icon: Icon(Icons.call_outlined), selectedIcon: Icon(Icons.call), label: 'Calls'),
          NavigationDestination(icon: Icon(Icons.groups_outlined), selectedIcon: Icon(Icons.groups), label: 'Meetings'),
          NavigationDestination(icon: Icon(Icons.play_circle_outline), selectedIcon: Icon(Icons.play_circle), label: 'Media'),
        ]),
    );
  }

  Widget _loginView() => ListView(padding: const EdgeInsets.all(24), children: [
    const SizedBox(height: 18), const Icon(Icons.hub_outlined, color: indigo, size: 52),
    const SizedBox(height: 16), Text(registering ? 'Create your account' : 'Welcome back',
      style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w700)),
    const SizedBox(height: 8), const Text('Connect to your trusted Linkora server. No SIM or phone number needed.'),
    const SizedBox(height: 22), TextField(controller: server,
      keyboardType: TextInputType.url, autocorrect: false,
      decoration: const InputDecoration(labelText: 'Server HTTPS address', prefixIcon: Icon(Icons.dns_outlined), border: OutlineInputBorder())),
    const SizedBox(height: 12), TextField(controller: username, autocorrect: false,
      decoration: const InputDecoration(labelText: 'Username', prefixIcon: Icon(Icons.person_outline), border: OutlineInputBorder())),
    if (registering) ...[const SizedBox(height: 12), TextField(controller: display,
      decoration: const InputDecoration(labelText: 'Display name', prefixIcon: Icon(Icons.badge_outlined), border: OutlineInputBorder()))],
    const SizedBox(height: 12), TextField(controller: password, obscureText: true,
      decoration: const InputDecoration(labelText: 'Password (10+ characters)', prefixIcon: Icon(Icons.lock_outline), border: OutlineInputBorder())),
    if (!registering) ...[const SizedBox(height: 12), TextField(controller: otp,
      keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Authenticator code, if enabled', border: OutlineInputBorder()))],
    if (error != null) Padding(padding: const EdgeInsets.only(top: 12),
      child: Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
    const SizedBox(height: 20), FilledButton(onPressed: busy ? null : _authenticate,
      child: Padding(padding: const EdgeInsets.all(12), child: Text(busy ? 'Connecting…' : registering ? 'Create account' : 'Sign in'))),
    TextButton(onPressed: busy ? null : () => setState(() { registering = !registering; error = null; }),
      child: Text(registering ? 'Have an account? Sign in' : 'New to Linkora? Create account')),
  ]);

  Widget _accountView() => IndexedStack(index: selectedTab, children: [
    _tabScroll(_homeContent()), _tabScroll(_roomContent('chat')),
    _tabScroll(_callContent()), _tabScroll(_roomContent('meeting')),
    const MediaHub(),
  ]);

  Widget _tabScroll(List<Widget> children) => RefreshIndicator(onRefresh: refresh,
    child: ListView(padding: const EdgeInsets.fromLTRB(20, 12, 20, 36), children: [
      if (error != null) Padding(padding: const EdgeInsets.only(bottom: 12),
        child: Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
      ...children,
    ]));

  List<Widget> _homeContent() => [
    const Text('YOUR SPACE', style: TextStyle(color: indigo, fontSize: 11,
      fontWeight: FontWeight.w800, letterSpacing: 1.8)),
    const SizedBox(height: 5),
    Text('Hi, ${me!['display']}', maxLines: 1, overflow: TextOverflow.ellipsis,
      style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w800, color: navy)),
    const SizedBox(height: 18),
    Container(padding: const EdgeInsets.all(22), decoration: BoxDecoration(
      color: navy, borderRadius: BorderRadius.circular(26)), child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Row(children: [Icon(Icons.hub_outlined, size: 24, color: Color(0xffaab9ff)),
          SizedBox(width: 10), Text('PRIVATE CONNECTIONS', style: TextStyle(
            color: Color(0xffbfcaf0), fontSize: 11, letterSpacing: 1.3,
            fontWeight: FontWeight.w800))]),
        const SizedBox(height: 15),
        const Text('Start a conversation', style: TextStyle(color: Colors.white,
          fontSize: 23, fontWeight: FontWeight.w800)),
        const SizedBox(height: 4),
        const Text('Share your code or connect to someone you trust.',
          style: TextStyle(color: Color(0xffc7d1e5), height: 1.35)),
        const SizedBox(height: 16),
        Wrap(spacing: 10, runSpacing: 10, children: [
          FilledButton.icon(onPressed: _myCode, icon: const Icon(Icons.password),
            label: const Text('My code')),
          OutlinedButton.icon(onPressed: _pair, icon: const Icon(Icons.person_add_alt),
            label: const Text('Connect'), style: OutlinedButton.styleFrom(
              foregroundColor: Colors.white, side: const BorderSide(color: Color(0xff9eaccd)))),
        ]),
      ])),
    const SizedBox(height: 24), _sectionTitle('Go somewhere', 'Everything starts with your people'),
    const SizedBox(height: 12),
    Row(children: [Expanded(child: _actionTile(Icons.call_outlined, 'Calls',
      'Audio & video', () => setState(() => selectedTab = 2))), const SizedBox(width: 12),
      Expanded(child: _actionTile(Icons.play_circle_outline, 'Media',
        'Music & video', () => setState(() => selectedTab = 4)))]),
    const SizedBox(height: 12),
    Row(children: [Expanded(child: _actionTile(Icons.add_circle_outline, 'New meeting',
      'Start a room', _createMeeting)), const SizedBox(width: 12),
      Expanded(child: _actionTile(Icons.meeting_room_outlined, 'Join meeting',
        'Enter a code', _joinMeeting))]),
    if (requests.isNotEmpty) ...[const SizedBox(height: 28),
      _sectionTitle('Requests', '${requests.length} waiting for your approval'),
      const SizedBox(height: 10), ..._requestCards()],
    const SizedBox(height: 26), _sectionTitle('Recent activity', 'Your conversations and meetings'),
    const SizedBox(height: 12),
    if (rooms.isEmpty) _emptyState(Icons.forum_outlined, 'Nothing here yet',
      'Share your code to start a conversation. New messages and meetings will appear here.'),
    ...rooms.take(4).map((raw) => _roomCard(raw as Map)),
    if (rooms.length > 4) TextButton(onPressed: () => setState(() => selectedTab = 1),
      child: const Text('View conversations')),
  ];

  List<Widget> _roomContent(String kind) {
    final matching = rooms.where((raw) => (raw as Map)['kind'] == kind).toList();
    final meeting = kind == 'meeting';
    return [const SizedBox(height: 6),
      _sectionTitle(meeting ? 'Meetings' : 'Chats', meeting
        ? 'Rooms you host or have joined' : 'Private conversations with your connections'),
      const SizedBox(height: 18),
      FilledButton.icon(onPressed: meeting ? _createMeeting : _myCode,
        icon: Icon(meeting ? Icons.add : Icons.person_add_alt),
        label: Text(meeting ? 'Create meeting' : 'Connect a person')),
      if (meeting) TextButton.icon(onPressed: _joinMeeting,
        icon: const Icon(Icons.login), label: const Text('Join with code')),
      const SizedBox(height: 20),
      if (matching.isEmpty) _emptyState(meeting ? Icons.groups_outlined : Icons.chat_outlined,
        meeting ? 'No meetings yet' : 'No chats yet',
        meeting ? 'Create a meeting and share its invitation code.'
          : 'Share your connection code and approve a request to start chatting.'),
      ...matching.map((raw) => _roomCard(raw as Map)),
      if (requests.isNotEmpty) ...[const SizedBox(height: 24),
        _sectionTitle('Waiting for you', '${requests.length} pending requests'),
        ..._requestCards()],
    ];
  }

  List<Widget> _callContent() {
    final matching = rooms.where((raw) => '${(raw as Map)['title']}'
      .toLowerCase().contains(callSearch.text.trim().toLowerCase())).toList();
    return [const SizedBox(height: 6),
    _sectionTitle('Internet calls', 'Call approved Linkora contacts from this app'),
    const SizedBox(height: 16),
    TextField(controller: callSearch, onChanged: (_) => setState(() {}),
      decoration: const InputDecoration(hintText: 'Search contacts and meetings',
        prefixIcon: Icon(Icons.search), filled: true, fillColor: Colors.white)),
    const SizedBox(height: 16),
    Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('CONNECT BY CODE', style: TextStyle(fontSize: 11,
        fontWeight: FontWeight.w800, letterSpacing: 1.5, color: indigo)),
      const SizedBox(height: 5),
      const Text('Enter a temporary Linkora code. They approve the request before you can call.',
        style: TextStyle(color: inkMuted, fontSize: 13)),
      const SizedBox(height: 12),
      TextField(controller: callCode, keyboardType: TextInputType.number,
        inputFormatters: [FilteringTextInputFormatter.digitsOnly,
          LengthLimitingTextInputFormatter(6)],
        onChanged: (_) => setState(() {}),
        decoration: const InputDecoration(labelText: 'Six-digit connection code',
          prefixIcon: Icon(Icons.dialpad))),
      const SizedBox(height: 12),
      SizedBox(width: double.infinity, child: FilledButton.icon(
        onPressed: callCode.text.length == 6 ? () async {
          final code = callCode.text;
          await _action(() => api.post('/api/pair/request', {'code': code}),
            success: 'Connection request sent');
          if (mounted) callCode.clear();
        } : null,
        icon: const Icon(Icons.person_add_alt_1), label: const Text('Request connection'))),
    ]))),
    const SizedBox(height: 24),
    _sectionTitle('Your people', '${rooms.length} conversations and meetings'),
    const SizedBox(height: 10),
    if (rooms.isEmpty) _emptyState(Icons.call_outlined, 'No one to call yet',
      'Share your code or request a connection. Approved contacts appear here.'),
    if (rooms.isNotEmpty && matching.isEmpty) _emptyState(Icons.search_off,
      'No matching contacts', 'Try another name.'),
    ...matching.map((raw) {
      final room = raw as Map;
      return Card(child: ListTile(
        leading: const CircleAvatar(backgroundColor: Color(0xffe9eafd),
          child: Icon(Icons.groups_outlined, color: indigo)),
        title: Text('${room['title']}', style: const TextStyle(fontWeight: FontWeight.w700)),
        subtitle: Text(room['kind'] == 'meeting' ? 'Meeting room' : 'Direct conversation'),
        trailing: Wrap(spacing: 4, children: [
          IconButton(tooltip: 'Audio call ${room['title']}',
            icon: const Icon(Icons.call_outlined), onPressed: () => _openCall(room, false)),
          IconButton(tooltip: 'Video call ${room['title']}',
            icon: const Icon(Icons.videocam_outlined), onPressed: () => _openCall(room, true)),
        ])));
    }),
  ];
  }

  void _openCall(Map room, bool video) => Navigator.push(context,
    MaterialPageRoute<void>(builder: (_) => CallPage(api: api, room: room,
      myId: '${me!['id']}', video: video)));

  List<Widget> _profileContent() => [
    const SizedBox(height: 6), _sectionTitle('Your profile', 'Identity and server connection'),
    const SizedBox(height: 20),
    Card(child: Padding(padding: const EdgeInsets.all(20), child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
        CircleAvatar(radius: 28, backgroundColor: const Color(0xffe7e9ff),
          child: Text('${me!['display']}'.substring(0, 1).toUpperCase(),
            style: const TextStyle(color: indigo, fontSize: 24, fontWeight: FontWeight.bold))),
        const SizedBox(height: 16),
        Text('${me!['display']}', style: const TextStyle(fontSize: 21, fontWeight: FontWeight.bold)),
        Text('@${me!['username']}', style: const TextStyle(color: Color(0xff66748b))),
        const Divider(height: 32),
        const Text('LINKORA ID', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold,
          letterSpacing: 1.2, color: Color(0xff66748b))),
        const SizedBox(height: 6),
        Row(children: [Expanded(child: SelectableText('${me!['id']}')),
          IconButton(tooltip: 'Copy Linkora ID', onPressed: () async {
            await Clipboard.setData(ClipboardData(text: '${me!['id']}'));
            _notice('Linkora ID copied');
          }, icon: const Icon(Icons.copy_outlined))]),
      ]))),
    const SizedBox(height: 18),
    Card(child: ListTile(leading: const Icon(Icons.dns_outlined),
      title: const Text('Connected server'), subtitle: Text('${api.server}'))),
    const SizedBox(height: 18),
    OutlinedButton.icon(onPressed: _signOut, icon: const Icon(Icons.logout),
      label: const Text('Sign out')),
  ];

  Widget _sectionTitle(String title, String subtitle) => Column(
    crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(title, style: const TextStyle(color: navy, fontSize: 23, fontWeight: FontWeight.w800)),
      const SizedBox(height: 3),
      Text(subtitle, style: const TextStyle(color: Color(0xff66748b), fontSize: 13)),
    ]);

  Widget _emptyState(IconData icon, String title, String message) => Container(
    width: double.infinity, padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 32),
    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20),
      border: Border.all(color: const Color(0xffe3e7ef))),
    child: Column(children: [Icon(icon, size: 36, color: indigo),
      const SizedBox(height: 12), Text(title, style: const TextStyle(fontSize: 17,
        fontWeight: FontWeight.w700, color: navy)), const SizedBox(height: 6),
      Text(message, textAlign: TextAlign.center, style: const TextStyle(
        color: Color(0xff66748b), height: 1.4))]));

  Widget _roomCard(Map room) => Card(margin: const EdgeInsets.only(bottom: 10),
    child: ListTile(contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
      leading: CircleAvatar(backgroundColor: const Color(0xffe9eafd),
        child: Icon(room['kind'] == 'meeting' ? Icons.groups_outlined : Icons.chat_bubble_outline,
          color: indigo)), title: Text('${room['title']}',
        style: const TextStyle(fontWeight: FontWeight.w700)),
      subtitle: Text(room['last'] == null ? 'Open conversation' :
        (room['last'] as Map)['kind'] == 'file' ? 'Shared a file' :
        '${(room['last'] as Map)['body']}', maxLines: 1, overflow: TextOverflow.ellipsis),
      trailing: const Icon(Icons.chevron_right, color: Color(0xff8994a6)),
          onTap: () => Navigator.push(context,
        MaterialPageRoute<void>(builder: (_) => ChatPage(api: api, room: room,
          myId: '${me!['id']}')))));

  List<Widget> _requestCards() => requests.map((raw) {
    final request = raw as Map;
    return Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('${request['sender']}', style: const TextStyle(fontWeight: FontWeight.w700)),
        Text(request['kind'] == 'join' ? 'Wants to join ${request['title']}' : 'Wants to connect'),
        Row(mainAxisAlignment: MainAxisAlignment.end, children: [
          TextButton(onPressed: () => _action(() => api.post(
            '/api/requests/${request['id']}/decision', {'accept': false})),
            child: const Text('Decline')),
          FilledButton(onPressed: () => _action(() => api.post(
            '/api/requests/${request['id']}/decision', {'accept': true})),
            child: const Text('Approve')),
        ]),
      ])));
  }).toList();

  Widget _actionTile(IconData icon, String title, String subtitle, VoidCallback action) =>
    Card(margin: EdgeInsets.zero, child: InkWell(onTap: action,
      borderRadius: BorderRadius.circular(20), child: Padding(
        padding: const EdgeInsets.all(16), child: Column(
          crossAxisAlignment: CrossAxisAlignment.start, children: [
            Container(padding: const EdgeInsets.all(8), decoration: BoxDecoration(
              color: const Color(0xffeef0ff), borderRadius: BorderRadius.circular(12)),
              child: Icon(icon, color: indigo, size: 24)), const SizedBox(height: 12),
            Text(title, style: const TextStyle(fontWeight: FontWeight.w700, color: navy)),
            const SizedBox(height: 3),
            Text(subtitle, style: const TextStyle(fontSize: 12, color: Color(0xff66748b))),
          ]))));
}

class MusicPage extends StatefulWidget {
  const MusicPage({super.key});
  @override
  State<MusicPage> createState() => _MusicPageState();
}

class MediaHub extends StatefulWidget {
  const MediaHub({super.key});
  @override
  State<MediaHub> createState() => _MediaHubState();
}

class _MediaHubState extends State<MediaHub> {
  int tab = 0;
  @override
  Widget build(BuildContext context) => Column(children: [
    Padding(padding: const EdgeInsets.fromLTRB(20, 14, 20, 4), child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const Text('Media', style: TextStyle(fontSize: 28, color: navy,
        fontWeight: FontWeight.w800)),
      const Text('Your music and videos, played on this device.',
        style: TextStyle(color: inkMuted)),
      const SizedBox(height: 18),
      SegmentedButton<int>(segments: const [
        ButtonSegment(value: 0, icon: Icon(Icons.music_note), label: Text('Music')),
        ButtonSegment(value: 1, icon: Icon(Icons.movie_outlined), label: Text('Video')),
      ], selected: {tab}, onSelectionChanged: (next) => setState(() => tab = next.first)),
    ])),
    Expanded(child: IndexedStack(index: tab, children: [
      ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32),
        children: const [MusicPage()]),
      ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32),
        children: const [VideoPage()]),
    ])),
  ]);
}

class VideoPage extends StatefulWidget {
  const VideoPage({super.key});
  @override
  State<VideoPage> createState() => _VideoPageState();
}

class _VideoPageState extends State<VideoPage> {
  final files = <PlatformFile>[];
  VideoPlayerController? player;
  int current = -1;
  bool busy = false;
  String? error;

  Future<void> pickVideos() async {
    try {
      final result = await FilePicker.platform.pickFiles(type: FileType.video,
        allowMultiple: true, withData: false);
      if (!mounted || result == null) return;
      final selected = result.files.where((f) => f.path != null).toList();
      if (selected.isEmpty) throw StateError('Selected videos are not accessible.');
      setState(() { files.addAll(selected); error = null; });
      if (current == -1) await play(0);
    } catch (e) { if (mounted) setState(() => error = 'Cannot open videos: $e'); }
  }

  Future<void> play(int index) async {
    if (busy || index < 0 || index >= files.length) return;
    setState(() { busy = true; error = null; });
    final next = VideoPlayerController.file(File(files[index].path!),
      videoPlayerOptions: VideoPlayerOptions(mixWithOthers: true));
    try {
      await next.initialize();
      if (!mounted) { await next.dispose(); return; }
      final previous = player;
      setState(() { player = next; current = index; });
      await previous?.pause();
      await previous?.dispose();
      await next.play();
    } catch (e) {
      await next.dispose();
      if (mounted) setState(() => error = 'Cannot play ${files[index].name}: $e');
    } finally { if (mounted) setState(() => busy = false); }
  }

  @override
  void dispose() { player?.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const Text('Your videos', style: TextStyle(color: navy, fontSize: 23,
        fontWeight: FontWeight.w800)),
      const SizedBox(height: 4),
      const Text('Choose videos stored on this device. Playback stays inside Linkora.',
        style: TextStyle(color: inkMuted)),
      const SizedBox(height: 18),
      FilledButton.icon(onPressed: busy ? null : pickVideos,
        icon: const Icon(Icons.video_library_outlined), label: const Text('Choose video files')),
      if (error != null) Padding(padding: const EdgeInsets.only(top: 12),
        child: Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
      const SizedBox(height: 18),
      if (player == null && files.isEmpty) const Card(child: Padding(
        padding: EdgeInsets.symmetric(horizontal: 24, vertical: 35),
        child: Column(children: [Icon(Icons.smart_display_outlined, size: 48, color: indigo),
          SizedBox(height: 12), Text('No videos selected', style: TextStyle(
            color: navy, fontSize: 17, fontWeight: FontWeight.w700)),
          SizedBox(height: 5), Text('Add a video from your device to play it here.',
            textAlign: TextAlign.center, style: TextStyle(color: inkMuted))]))),
      if (player != null && player!.value.isInitialized) Card(
        clipBehavior: Clip.antiAlias, child: Column(children: [
          AspectRatio(aspectRatio: player!.value.aspectRatio,
            child: VideoPlayer(player!)),
          Padding(padding: const EdgeInsets.all(12), child: Column(children: [
            Text(files[current].name, maxLines: 1, overflow: TextOverflow.ellipsis,
              style: const TextStyle(fontWeight: FontWeight.w700)),
            VideoProgressIndicator(player!, allowScrubbing: true,
              padding: const EdgeInsets.symmetric(vertical: 12)),
            ValueListenableBuilder<VideoPlayerValue>(valueListenable: player!,
              builder: (context, value, _) => Row(
                mainAxisAlignment: MainAxisAlignment.center, children: [
                  IconButton(tooltip: 'Previous video', onPressed: current > 0 && !busy
                    ? () => play(current - 1) : null, icon: const Icon(Icons.skip_previous)),
                  IconButton(tooltip: value.isPlaying ? 'Pause video' : 'Play video',
                    onPressed: () => value.isPlaying ? player!.pause() : player!.play(),
                    icon: Icon(value.isPlaying ? Icons.pause_circle_filled
                      : Icons.play_circle_fill, size: 42, color: indigo)),
                  IconButton(tooltip: 'Next video',
                    onPressed: current + 1 < files.length && !busy
                      ? () => play(current + 1) : null, icon: const Icon(Icons.skip_next)),
                ])),
          ])),
        ])),
      ...List.generate(files.length, (i) => Card(child: ListTile(
        leading: const Icon(Icons.movie_outlined, color: indigo),
        title: Text(files[i].name, maxLines: 1, overflow: TextOverflow.ellipsis),
        selected: i == current, onTap: busy ? null : () => play(i)))),
    ]);
}

class _MusicPageState extends State<MusicPage> {
  final player = AudioPlayer();
  final tracks = <PlatformFile>[];
  int current = -1;
  String? error;
  bool loadingTrack = false;

  Future<void> addFiles() async {
    try {
      final picked = await FilePicker.platform.pickFiles(type: FileType.audio,
        allowMultiple: true, withData: false);
      if (!mounted || picked == null) return;
      final playable = picked.files.where((file) => file.path != null).toList();
      if (playable.isEmpty) {
        setState(() => error = 'The selected files are not accessible on this device.');
        return;
      }
      setState(() { tracks.addAll(playable); error = null; });
      if (current == -1) await play(0);
    } catch (e) { if (mounted) setState(() => error = 'Could not open audio files: $e'); }
  }

  Future<void> play(int index) async {
    if (index < 0 || index >= tracks.length || loadingTrack) return;
    setState(() { loadingTrack = true; error = null; });
    try {
      await player.stop();
      await player.setFilePath(tracks[index].path!);
      unawaited(player.play());
      if (mounted) setState(() => current = index);
    } catch (e) { if (mounted) setState(() => error = 'Could not play ${tracks[index].name}: $e'); }
    finally { if (mounted) setState(() => loadingTrack = false); }
  }

  @override
  void dispose() { player.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const Text('Your music', style: TextStyle(color: navy, fontSize: 23,
        fontWeight: FontWeight.w800)),
      const SizedBox(height: 4),
      const Text('Play audio files stored on this device.',
        style: TextStyle(color: Color(0xff66748b))),
      const SizedBox(height: 18),
      FilledButton.icon(onPressed: addFiles, icon: const Icon(Icons.library_music_outlined),
        label: const Text('Choose audio files')),
      if (error != null) Padding(padding: const EdgeInsets.symmetric(vertical: 12),
        child: Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
      const SizedBox(height: 18),
      if (current >= 0) Card(child: Padding(padding: const EdgeInsets.all(18),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('NOW PLAYING', style: TextStyle(color: indigo,
            fontSize: 11, letterSpacing: 1.2, fontWeight: FontWeight.bold)),
          const SizedBox(height: 8),
          Text(tracks[current].name, maxLines: 2, overflow: TextOverflow.ellipsis,
            style: const TextStyle(fontSize: 17, fontWeight: FontWeight.bold)),
          StreamBuilder<Duration>(stream: player.positionStream,
            builder: (context, snapshot) {
              final duration = player.duration ?? Duration.zero;
              final seconds = duration.inSeconds.toDouble();
              final position = snapshot.data?.inSeconds.toDouble() ?? 0;
              return Slider(value: position.clamp(0, seconds), max: seconds > 0 ? seconds : 1,
                onChanged: seconds > 0 ? (value) => player.seek(
                  Duration(seconds: value.round())) : null);
            }),
          Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            IconButton(tooltip: 'Previous track', onPressed: current > 0 ? () => play(current - 1) : null,
              icon: const Icon(Icons.skip_previous)),
            StreamBuilder<PlayerState>(stream: player.playerStateStream,
              builder: (context, snapshot) => IconButton(
                tooltip: snapshot.data?.playing == true ? 'Pause' : 'Play',
                onPressed: loadingTrack ? null : () => snapshot.data?.playing == true
                  ? player.pause() : player.play(),
                icon: Icon(snapshot.data?.playing == true ? Icons.pause_circle_filled
                  : Icons.play_circle_fill, size: 42, color: indigo))),
            IconButton(tooltip: 'Next track',
              onPressed: current + 1 < tracks.length ? () => play(current + 1) : null,
              icon: const Icon(Icons.skip_next)),
          ]),
        ]))),
      if (tracks.isEmpty) Container(padding: const EdgeInsets.all(32),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(18)),
        child: const Column(children: [Icon(Icons.music_note_outlined, size: 42, color: indigo),
          SizedBox(height: 12), Text('No tracks selected', style: TextStyle(fontWeight: FontWeight.bold)),
          SizedBox(height: 5), Text('Choose your own music to start listening.',
            textAlign: TextAlign.center)])),
      ...List.generate(tracks.length, (i) => Card(child: ListTile(
        leading: Icon(i == current ? Icons.graphic_eq : Icons.music_note_outlined,
          color: indigo), title: Text(tracks[i].name, maxLines: 1,
          overflow: TextOverflow.ellipsis), selected: i == current,
        onTap: loadingTrack ? null : () => play(i)))),
    ]);
}

class ConnectionCodePage extends StatelessWidget {
  final String code;
  final bool meeting;
  const ConnectionCodePage({super.key, required this.code, this.meeting = false});

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(meeting ? 'Meeting invitation' : 'Your connection code')),
    body: SafeArea(child: Center(child: ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 420),
      child: Padding(padding: const EdgeInsets.all(24), child: Column(
        mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Icon(Icons.phonelink_lock_outlined, size: 56, color: indigo),
          const SizedBox(height: 24),
          Text(meeting ? 'Invite people to your meeting' : 'Connect a trusted person', textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 12),
          Text(meeting ? 'Share this invitation code. You approve each person who requests to join.'
            : 'Share this six-digit code. The other person can request a connection, and you choose whether to approve it.',
            textAlign: TextAlign.center),
          const SizedBox(height: 28),
          Semantics(label: 'Your six-digit connection code $code',
            child: Text(code, textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 42, fontWeight: FontWeight.w700,
                letterSpacing: 8, color: navy))),
          const SizedBox(height: 16),
          Text(meeting ? 'Invitation expires after 24 hours.' : 'Expires five minutes after creation.',
            textAlign: TextAlign.center),
          const SizedBox(height: 28),
          FilledButton.icon(onPressed: () async {
            await Clipboard.setData(ClipboardData(text: code));
            if (context.mounted) {
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(content: Text('Code copied')));
            }
          }, icon: const Icon(Icons.copy), label: const Text('Copy code')),
        ],
      )),
    ))),
  );
}

class ChatPage extends StatefulWidget {
  final LinkoraApi api;
  final Map room;
  final String? myId;
  const ChatPage({super.key, required this.api, required this.room, this.myId});
  @override
  State<ChatPage> createState() => _ChatPageState();
}

class _ChatPageState extends State<ChatPage> {
  final input = TextEditingController();
  final scroll = ScrollController();
  List<dynamic> messages = [];
  bool sending = false;
  bool uploading = false;
  String? downloadingId;
  double? downloadProgress;
  String? error;
  Timer? timer;

  String get path => '/api/rooms/${widget.room['id']}/messages';
  @override
  void initState() {
    super.initState();
    widget.api.updates.addListener(_changed);
    timer = Timer.periodic(const Duration(seconds: 20), (_) => reload());
    reload();
  }
  void _changed() => reload();
  Future<void> reload() async {
    try {
      final latest = await widget.api.get(path) as List;
      if (mounted) setState(() { messages = latest; error = null; });
    } catch (e) { if (mounted) setState(() => error = e.toString()); }
  }

  Future<void> send() async {
    final body = input.text.trim();
    if (body.isEmpty || sending) return;
    setState(() => sending = true);
    try {
      await widget.api.post(path, {'body': body, 'client_id': LinkoraApi.messageId()});
      if (mounted) input.clear();
      await reload();
      if (scroll.hasClients) {
        scroll.animateTo(scroll.position.maxScrollExtent,
          duration: const Duration(milliseconds: 220), curve: Curves.easeOut);
      }
    } catch (e) { if (mounted) setState(() => error = e.toString()); }
    finally { if (mounted) setState(() => sending = false); }
  }

  Future<void> attachFile() async {
    if (uploading) return;
    try {
      final picked = await FilePicker.platform.pickFiles(type: FileType.any,
        withData: false);
      if (!mounted || picked == null || picked.files.isEmpty) return;
      final choice = picked.files.single;
      if (choice.path == null) throw LinkoraError('File is not accessible on this device.');
      setState(() { uploading = true; error = null; });
      await widget.api.uploadFile('${widget.room['id']}', File(choice.path!), choice.name);
      await reload();
    } catch (e) { if (mounted) setState(() => error = e.toString()); }
    finally { if (mounted) setState(() => uploading = false); }
  }

  Future<void> download(Map message) async {
    if (downloadingId != null) return;
    setState(() { downloadingId = '${message['id']}'; downloadProgress = null; error = null; });
    try {
      final file = await widget.api.downloadFile('${message['file_id']}',
        '${message['file_name']}', '${message['sha256']}', onProgress: (received, total) {
          if (mounted && total > 0) setState(() => downloadProgress = received / total);
        });
      if (!mounted) return;
      final result = await OpenFilex.open(file.path);
      if (!mounted) return;
      if (result.type != ResultType.done) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(
          'Saved to Linkora Downloads. ${result.message}')));
      }
    } catch (e) { if (mounted) setState(() => error = e.toString()); }
    finally { if (mounted) setState(() { downloadingId = null; downloadProgress = null; }); }
  }

  @override
  void dispose() {
    timer?.cancel(); widget.api.updates.removeListener(_changed);
    input.dispose(); scroll.dispose(); super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text('${widget.room['title']}'), actions: [
      if (widget.myId != null) IconButton(tooltip: 'Audio call',
        onPressed: () => Navigator.push(context, MaterialPageRoute<void>(
          builder: (_) => CallPage(api: widget.api, room: widget.room,
            myId: widget.myId!, video: false))), icon: const Icon(Icons.call_outlined)),
      if (widget.myId != null) IconButton(tooltip: 'Video call',
        onPressed: () => Navigator.push(context, MaterialPageRoute<void>(
          builder: (_) => CallPage(api: widget.api, room: widget.room,
            myId: widget.myId!, video: true))), icon: const Icon(Icons.videocam_outlined)),
      IconButton(tooltip: 'Play tic-tac-toe', onPressed: () => Navigator.push(context,
        MaterialPageRoute<void>(builder: (_) => GamePage(api: widget.api, room: widget.room))),
        icon: const Icon(Icons.grid_3x3)),
      IconButton(tooltip: 'Refresh messages', onPressed: reload, icon: const Icon(Icons.refresh))]),
    body: Column(children: [
      if (widget.room['kind'] == 'meeting' && widget.room['code'] != null)
        Padding(padding: const EdgeInsets.all(8), child: SelectableText('Invitation code: ${widget.room['code']}')),
      if (error != null) Padding(padding: const EdgeInsets.all(8), child: Text(error!,
        style: TextStyle(color: Theme.of(context).colorScheme.error))),
      Expanded(child: ListView.builder(controller: scroll, padding: const EdgeInsets.all(12),
        itemCount: messages.length, itemBuilder: (ctx, index) {
          final m = messages[index] as Map;
          final isFile = m['kind'] == 'file';
          return Card(child: ListTile(title: Text('${m['display']}'),
            subtitle: Text(isFile ? '${m['file_name']} · ${m['file_size']} bytes' : '${m['body']}'),
            leading: isFile ? const Icon(Icons.insert_drive_file_outlined, color: indigo) : null,
            trailing: isFile ? downloadingId == '${m['id']}'
              ? SizedBox(width: 24, height: 24, child: CircularProgressIndicator(value: downloadProgress))
              : const Icon(Icons.download_outlined) : null,
            onTap: isFile ? () => download(m) : null, dense: true));
        })),
      SafeArea(top: false, child: Padding(padding: const EdgeInsets.all(8), child: Row(children: [
        Expanded(child: TextField(controller: input, maxLines: 3, minLines: 1,
          textInputAction: TextInputAction.send, onSubmitted: (_) => send(),
          decoration: const InputDecoration(hintText: 'Write a message', border: OutlineInputBorder()))),
        IconButton(tooltip: 'Attach file', onPressed: uploading ? null : attachFile,
          icon: Icon(uploading ? Icons.hourglass_top : Icons.attach_file, color: indigo)),
        IconButton(tooltip: 'Send message', onPressed: sending ? null : send,
          icon: const Icon(Icons.send, color: indigo)),
      ]))),
    ]),
  );
}

class GamePage extends StatefulWidget {
  const GamePage({super.key, required this.api, required this.room});
  final LinkoraApi api;
  final Map room;
  @override
  State<GamePage> createState() => _GamePageState();
}

class _GamePageState extends State<GamePage> {
  Map? game;
  String? error;
  bool busy = false;
  Timer? timer;

  String get path => '/api/rooms/${widget.room['id']}/game';

  @override
  void initState() {
    super.initState();
    widget.api.updates.addListener(load);
    timer = Timer.periodic(const Duration(seconds: 15), (_) => load());
    load();
  }

  Future<void> load() async {
    try {
      final response = await widget.api.get(path);
      if (mounted) setState(() { game = response is Map ? response : null; error = null; });
    } catch (e) { if (mounted) setState(() => error = e.toString()); }
  }

  Future<void> play([int? cell]) async {
    if (busy) return;
    setState(() { busy = true; error = null; });
    try {
      final response = await widget.api.post(cell == null ? path : '$path/move',
        cell == null ? null : {'cell': cell});
      if (mounted) setState(() => game = response as Map);
    } catch (e) { if (mounted) setState(() => error = e.toString()); }
    finally { if (mounted) setState(() => busy = false); }
  }

  @override
  void dispose() {
    timer?.cancel(); widget.api.updates.removeListener(load); super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final board = '${game?['board'] ?? '.........'}';
    final winner = '${game?['winner'] ?? ''}';
    return Scaffold(appBar: AppBar(title: const Text('Tic-tac-toe')),
      body: SafeArea(child: Center(child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 320), child: ListView(
          padding: const EdgeInsets.all(24), children: [
            Text('${widget.room['title']}', textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold)),
            const SizedBox(height: 10),
            Text(game == null ? 'Start a game with another room member.'
              : winner.isNotEmpty ? (winner == 'draw' ? 'Draw' : '$winner wins')
              : '${game!['turn']} to play', textAlign: TextAlign.center),
            const SizedBox(height: 24),
            for (var row = 0; row < 3; row++) Row(children: [
              for (var col = 0; col < 3; col++) Expanded(child: Padding(
                padding: const EdgeInsets.all(4), child: AspectRatio(aspectRatio: 1,
                  child: OutlinedButton(onPressed: game != null && winner.isEmpty &&
                    board[row * 3 + col] == '.' && !busy ? () => play(row * 3 + col) : null,
                    child: Text(board[row * 3 + col] == '.' ? '' : board[row * 3 + col],
                      style: const TextStyle(fontSize: 34, fontWeight: FontWeight.bold))))))]),
            const SizedBox(height: 20),
            if (game == null || winner.isNotEmpty)
              FilledButton(onPressed: busy ? null : () => play(),
                child: Text(game == null ? 'Start game' : 'New game')),
            if (error != null) Padding(padding: const EdgeInsets.only(top: 12),
              child: Text(error!, textAlign: TextAlign.center,
                style: TextStyle(color: Theme.of(context).colorScheme.error))),
          ]))))) ;
  }
}
