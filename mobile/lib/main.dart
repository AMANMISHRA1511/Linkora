import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'linkora_api.dart';

void main() => runApp(const LinkoraApp());

const navy = Color(0xff152340);
const indigo = Color(0xff555bd6);

class LinkoraApp extends StatelessWidget {
  const LinkoraApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Linkora',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(seedColor: indigo, surface: Colors.white),
      scaffoldBackgroundColor: const Color(0xfff7f8fa), useMaterial3: true,
      appBarTheme: const AppBarTheme(backgroundColor: Color(0xfff7f8fa),
        foregroundColor: navy, elevation: 0),
      cardTheme: CardThemeData(color: Colors.white, elevation: 0,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16),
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
  String? error;
  final server = TextEditingController(), username = TextEditingController();
  final display = TextEditingController(), password = TextEditingController();
  final otp = TextEditingController();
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
      setState(() { me = account; password.clear(); otp.clear(); });
      await refresh();
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    } finally { if (mounted) setState(() => busy = false); }
  }

  Future<String?> _ask(String title, String hint, {bool required = true}) async {
    final value = TextEditingController();
    final result = await showDialog<String>(context: context, builder: (ctx) => AlertDialog(
      title: Text(title), content: TextField(controller: value, autofocus: true,
        decoration: InputDecoration(labelText: hint)),
      actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
        FilledButton(onPressed: () {
          if (!required || value.text.trim().isNotEmpty) Navigator.pop(ctx, value.text.trim());
        }, child: const Text('Continue'))],
    ));
    value.dispose();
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
      _notice('Meeting code: ${result['code']}');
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
    if (mounted) setState(() { me = null; rooms = []; requests = []; error = null; });
  }

  @override
  void dispose() {
    refreshTimer?.cancel(); api.updates.removeListener(_refreshOnEvent); api.dispose();
    for (final c in [server, username, display, password, otp]) { c.dispose(); }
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
          icon: const Icon(Icons.refresh)), if (me != null) IconButton(tooltip: 'Sign out',
          onPressed: _signOut, icon: const Icon(Icons.logout))]),
      body: me == null ? _loginView() : _accountView(),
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

  Widget _accountView() => RefreshIndicator(onRefresh: refresh,
    child: ListView(padding: const EdgeInsets.all(16), children: [
      Container(decoration: BoxDecoration(color: navy, borderRadius: BorderRadius.circular(18)),
        child: Padding(padding: const EdgeInsets.all(20), child: Column(
          crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('YOUR SPACE', style: TextStyle(color: Color(0xffaebcda),
              fontWeight: FontWeight.w700, letterSpacing: 1.6, fontSize: 11)),
            const SizedBox(height: 8),
            Text('Hello, ${me!['display']}', style: const TextStyle(color: Colors.white,
              fontSize: 25, fontWeight: FontWeight.w700)),
            const SizedBox(height: 14),
            Row(children: [Expanded(child: Text('Linkora ID  ${me!['id']}',
              overflow: TextOverflow.ellipsis, style: const TextStyle(color: Color(0xffd7e0f4)))),
              IconButton(tooltip: 'Copy Linkora ID', color: Colors.white,
                onPressed: () async { await Clipboard.setData(ClipboardData(text: '${me!['id']}'));
                  _notice('Linkora ID copied'); }, icon: const Icon(Icons.copy, size: 18))]),
          ]))),
      Padding(padding: const EdgeInsets.only(top: 8, left: 4),
        child: Text('Connected server: ${api.server}',
          style: Theme.of(context).textTheme.bodySmall)),
      if (error != null) Padding(padding: const EdgeInsets.all(8), child: Text(error!,
        style: TextStyle(color: Theme.of(context).colorScheme.error))),
      const SizedBox(height: 28), const Text('Connect', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: navy)),
      const SizedBox(height: 10),
      Row(children: [Expanded(child: _actionTile(Icons.password, 'My code', _myCode)),
        const SizedBox(width: 10), Expanded(child: _actionTile(Icons.person_add_alt, 'Connect', _pair))]),
      const SizedBox(height: 10),
      Row(children: [Expanded(child: _actionTile(Icons.groups_outlined, 'New meeting', _createMeeting)),
        const SizedBox(width: 10), Expanded(child: _actionTile(Icons.login, 'Join meeting', _joinMeeting))]),
      if (requests.isNotEmpty) ...[const SizedBox(height: 16), const Text('Requests',
        style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
        ...requests.map((raw) { final request = raw as Map;
          return Card(child: ListTile(title: Text('${request['sender']} wants to connect'),
            subtitle: Text('${request['kind']} request'), trailing: Wrap(
              children: [IconButton(tooltip: 'Decline', icon: const Icon(Icons.close),
                onPressed: () => _action(() => api.post('/api/requests/${request['id']}/decision', {'accept': false}))),
                IconButton(tooltip: 'Accept', icon: const Icon(Icons.check, color: Colors.green),
                  onPressed: () => _action(() => api.post('/api/requests/${request['id']}/decision', {'accept': true}))) ])));
        })],
      const SizedBox(height: 28), const Text('Conversations and meetings',
        style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: navy)),
      if (rooms.isEmpty) const Padding(padding: EdgeInsets.all(18), child: Text('No conversations yet. Share your code or connect with someone.')),
      ...rooms.map((raw) { final room = raw as Map;
        return Card(child: ListTile(leading: CircleAvatar(child: Icon(room['kind'] == 'meeting' ? Icons.groups : Icons.chat_bubble_outline)),
          title: Text('${room['title']}'), subtitle: Text(room['last'] == null ? 'Open conversation' : '${(room['last'] as Map)['body']}'),
          trailing: const Icon(Icons.chevron_right), onTap: () => Navigator.push(context,
            MaterialPageRoute<void>(builder: (_) => ChatPage(api: api, room: room)))));
      }),
      const SizedBox(height: 18), const Text('Calls, offline radio, casting and native push need separate device verification.',
        style: TextStyle(fontSize: 12)),
    ]));

  Widget _actionTile(IconData icon, String title, VoidCallback action) =>
    Card(margin: EdgeInsets.zero, child: InkWell(onTap: action,
      borderRadius: BorderRadius.circular(16), child: Padding(
        padding: const EdgeInsets.all(16), child: Column(
          crossAxisAlignment: CrossAxisAlignment.start, children: [
            Icon(icon, color: indigo, size: 25), const SizedBox(height: 16),
            Text(title, style: const TextStyle(fontWeight: FontWeight.w600, color: navy)),
          ]))));
}

class ConnectionCodePage extends StatelessWidget {
  final String code;
  const ConnectionCodePage({super.key, required this.code});

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Your connection code')),
    body: SafeArea(child: Center(child: ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 420),
      child: Padding(padding: const EdgeInsets.all(24), child: Column(
        mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Icon(Icons.phonelink_lock_outlined, size: 56, color: indigo),
          const SizedBox(height: 24),
          Text('Connect a trusted person', textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 12),
          const Text('Share this six-digit code. The other person can request a connection, and you choose whether to approve it.',
            textAlign: TextAlign.center),
          const SizedBox(height: 28),
          Semantics(label: 'Your six-digit connection code $code',
            child: Text(code, textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 42, fontWeight: FontWeight.w700,
                letterSpacing: 8, color: navy))),
          const SizedBox(height: 16),
          const Text('Expires five minutes after creation.', textAlign: TextAlign.center),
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
  const ChatPage({super.key, required this.api, required this.room});
  @override
  State<ChatPage> createState() => _ChatPageState();
}

class _ChatPageState extends State<ChatPage> {
  final input = TextEditingController();
  final scroll = ScrollController();
  List<dynamic> messages = [];
  bool sending = false;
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

  @override
  void dispose() {
    timer?.cancel(); widget.api.updates.removeListener(_changed);
    input.dispose(); scroll.dispose(); super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text('${widget.room['title']}'), actions: [IconButton(
      tooltip: 'Refresh messages', onPressed: reload, icon: const Icon(Icons.refresh))]),
    body: Column(children: [
      if (widget.room['kind'] == 'meeting' && widget.room['code'] != null)
        Padding(padding: const EdgeInsets.all(8), child: SelectableText('Invitation code: ${widget.room['code']}')),
      if (error != null) Padding(padding: const EdgeInsets.all(8), child: Text(error!,
        style: TextStyle(color: Theme.of(context).colorScheme.error))),
      Expanded(child: ListView.builder(controller: scroll, padding: const EdgeInsets.all(12),
        itemCount: messages.length, itemBuilder: (ctx, index) {
          final m = messages[index] as Map;
          return Card(child: ListTile(title: Text('${m['display']}'),
            subtitle: Text(m['kind'] == 'file' ? 'File: ${m['file_name']} (open on web client)' : '${m['body']}'),
            dense: true));
        })),
      SafeArea(top: false, child: Padding(padding: const EdgeInsets.all(8), child: Row(children: [
        Expanded(child: TextField(controller: input, maxLines: 3, minLines: 1,
          textInputAction: TextInputAction.send, onSubmitted: (_) => send(),
          decoration: const InputDecoration(hintText: 'Write a message', border: OutlineInputBorder()))),
        IconButton(tooltip: 'Send message', onPressed: sending ? null : send,
          icon: const Icon(Icons.send, color: indigo)),
      ]))),
    ]),
  );
}
