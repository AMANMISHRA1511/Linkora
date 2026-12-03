import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:file_picker/file_picker.dart';
import 'package:open_filex/open_filex.dart';
import 'package:share_plus/share_plus.dart';
import 'package:flutter_native_contact_picker/flutter_native_contact_picker.dart';
import 'package:url_launcher/url_launcher.dart';
import 'linkora_api.dart';
import 'call_page.dart';
import 'media_page.dart';
import 'more_page.dart';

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
  StreamSubscription<Map<String, dynamic>>? incomingEvents;
  bool incomingOpen = false;

  @override
  void initState() {
    super.initState();
    api.updates.addListener(_refreshOnEvent);
    incomingEvents = api.events.listen(_onSocketEvent);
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

  void _onSocketEvent(Map<String, dynamic> event) {
    if (event['type'] != 'call_invite' || me == null || incomingOpen ||
        ModalRoute.of(context)?.isCurrent != true) {
      return;
    }
    final roomId = event['room_id']?.toString();
    final caller = event['from']?.toString();
    if (roomId == null || caller == null || caller == me!['id']) return;
    incomingOpen = true;
    unawaited(_showIncomingCall(event, roomId, caller));
  }

  Future<void> _showIncomingCall(Map<String, dynamic> event, String roomId,
      String caller) async {
    try {
      var room = rooms.cast<Map>().where((r) => r['id'] == roomId).firstOrNull;
      if (room == null) {
        await refresh();
        room = rooms.cast<Map>().where((r) => r['id'] == roomId).firstOrNull;
      }
      if (!mounted || room == null || ModalRoute.of(context)?.isCurrent != true) return;
      final selectedRoom = room;
      final video = event['video'] == true;
      final accepted = await showDialog<bool>(context: context, barrierDismissible: false,
        builder: (ctx) => AlertDialog(
          icon: Icon(video ? Icons.videocam_outlined : Icons.call_outlined,
            color: indigo, size: 32),
          title: Text(video ? 'Incoming video call' : 'Incoming audio call'),
          content: Text('${event['display']} is calling in ${selectedRoom['title']}.'),
          actions: [TextButton(onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Decline')),
            FilledButton(onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Answer'))]));
      if (!mounted) return;
      if (accepted == true) {
        _openCall(selectedRoom, video, ring: false);
      } else {
        api.sendSocket({'type': 'call_decline', 'room_id': roomId, 'to': caller});
      }
    } finally { incomingOpen = false; }
  }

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

  Future<void> _connectUsername() async {
    final handle = await _ask('Find someone on Linkora', 'Their exact username');
    if (handle == null) return;
    if (!RegExp(r'^[a-z0-9_]{3,32}$').hasMatch(handle.toLowerCase())) {
      _notice('Enter a valid Linkora username.'); return;
    }
    await _action(() => api.post('/api/pair/username', {'username': handle.toLowerCase()}),
      success: 'Connection request sent. They must approve it before you can chat or call.');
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

  static const inviteUrl = 'https://github.com/AMANMISHRA1511/Linkora/releases';
  static const inviteText = 'Try Linkora with me. Download the current Android development preview from $inviteUrl and create your own account. Tell me your Linkora username so I can connect with you.';

  Future<void> _referFriend() async {
    try {
      final box = context.findRenderObject() as RenderBox?;
      await SharePlus.instance.share(ShareParams(text: inviteText,
        subject: 'Join me on Linkora',
        sharePositionOrigin: box == null ? null :
          box.localToGlobal(Offset.zero) & box.size));
    } catch (e) { _notice('Could not open sharing: $e'); }
  }

  Future<void> _inviteContact() async {
    try {
      final contact = await FlutterNativeContactPicker().selectPhoneNumber();
      final number = contact?.selectedPhoneNumber;
      if (number == null || number.trim().isEmpty) return;
      final uri = Uri(scheme: 'sms', path: number,
        queryParameters: {'body': inviteText});
      if (!await launchUrl(uri, mode: LaunchMode.externalApplication)) {
        _notice('No SMS app is available. Use Refer a friend to share the link.');
      }
    } catch (e) { _notice('Could not open contacts: $e'); }
  }

  Future<void> _signOut() async {
    await api.logout();
    if (mounted) setState(() { me = null; rooms = []; requests = []; error = null; selectedTab = 0; });
  }

  @override
  void dispose() {
    refreshTimer?.cancel(); incomingEvents?.cancel();
    api.updates.removeListener(_refreshOnEvent); api.dispose();
    for (final c in [server, username, display, password, otp, callSearch, callCode]) { c.dispose(); }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (loading) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    if (me == null) return Scaffold(body: _loginView());
    return Scaffold(
      appBar: AppBar(backgroundColor: selectedTab == 0 ? const Color(0xff0b142b) : canvas,
        foregroundColor: selectedTab == 0 ? Colors.white : navy,
        title: Row(children: [ClipRRect(borderRadius: BorderRadius.circular(9),
          child: Image.asset('assets/brand/linkora_icon.png', width: 32, height: 32)),
          const SizedBox(width: 9), const Column(crossAxisAlignment: CrossAxisAlignment.start,
        children: [Text('Linkora', style: TextStyle(fontWeight: FontWeight.w800)),
          Text('Connect Beyond Boundaries', style: TextStyle(fontSize: 11))])]),
        actions: [if (me != null) IconButton(tooltip: 'Refresh', onPressed: refresh,
          icon: const Icon(Icons.refresh)), if (me != null) IconButton(tooltip: 'Profile',
          onPressed: () => Navigator.push(context, MaterialPageRoute<void>(
            builder: (_) => Scaffold(appBar: AppBar(title: const Text('Profile')),
              body: ListView(padding: const EdgeInsets.all(20), children: _profileContent())))),
          icon: const Icon(Icons.account_circle_outlined))]),
      body: _accountView(),
      bottomNavigationBar: Theme(data: Theme.of(context).copyWith(
        navigationBarTheme: NavigationBarThemeData(
          backgroundColor: const Color(0xff101c36),
          indicatorColor: const Color(0xff384581),
          iconTheme: WidgetStateProperty.resolveWith((states) => IconThemeData(
            color: states.contains(WidgetState.selected) ? Colors.white :
              const Color(0xffaebbd5))),
          labelTextStyle: WidgetStateProperty.all(const TextStyle(
            color: Colors.white, fontSize: 11)))), child: NavigationBar(
        selectedIndex: selectedTab,
        onDestinationSelected: (index) => setState(() => selectedTab = index),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.chat_bubble_outline), selectedIcon: Icon(Icons.chat_bubble), label: 'Chats'),
          NavigationDestination(icon: Icon(Icons.call_outlined), selectedIcon: Icon(Icons.call), label: 'Calls'),
          NavigationDestination(icon: Icon(Icons.groups_outlined), selectedIcon: Icon(Icons.groups), label: 'Meetings'),
          NavigationDestination(icon: Icon(Icons.grid_view_outlined), selectedIcon: Icon(Icons.grid_view), label: 'More'),
        ])),
    );
  }

  Widget _loginView() => AnnotatedRegion<SystemUiOverlayStyle>(
    value: SystemUiOverlayStyle.light, child: Container(color: const Color(0xff091229),
      child: SafeArea(child: Center(child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 460),
        child: ListView(padding: const EdgeInsets.fromLTRB(28, 28, 28, 32), children: [
          Row(children: [ClipRRect(borderRadius: BorderRadius.circular(14),
            child: Image.asset('assets/brand/linkora_icon.png', width: 48, height: 48)),
            const SizedBox(width: 12), const Column(crossAxisAlignment: CrossAxisAlignment.start,
              children: [Text('Linkora', style: TextStyle(color: Colors.white, fontSize: 26,
                fontWeight: FontWeight.w800, letterSpacing: -.5)),
                Text('Connect Beyond Boundaries', style: TextStyle(
                  color: Color(0xffaab9d6), fontSize: 11))])]),
          const SizedBox(height: 55),
          Text(registering ? 'Your space starts here.' : 'Good to have you back.',
            style: const TextStyle(color: Colors.white, fontSize: 34, height: 1.1,
              fontWeight: FontWeight.w800)),
          const SizedBox(height: 11),
          Text(registering ? 'Create a Linkora account to message and call over the internet. A phone number is optional.'
            : 'Sign in to your conversations, calls and shared spaces.',
            style: const TextStyle(color: Color(0xffb9c5dd), fontSize: 15, height: 1.5)),
          const SizedBox(height: 34),
          _authField(username, 'Username', Icons.person_outline),
          if (registering) ...[const SizedBox(height: 14),
            _authField(display, 'Your name', Icons.badge_outlined)],
          const SizedBox(height: 14),
          _authField(password, 'Password (10+ characters)', Icons.lock_outline,
            hidden: true),
          if (!registering) ...[const SizedBox(height: 14),
            _authField(otp, 'Authenticator code (only if enabled)',
              Icons.verified_user_outlined, number: true)],
          if (error != null) Padding(padding: const EdgeInsets.only(top: 16),
            child: Text(error!, style: const TextStyle(color: Color(0xffff9ca5)))),
          const SizedBox(height: 24),
          SizedBox(height: 54, child: FilledButton(
            onPressed: busy ? null : _authenticate,
            style: FilledButton.styleFrom(backgroundColor: const Color(0xff5164dc)),
            child: Text(busy ? 'Connecting…' : registering ? 'Create account' : 'Sign in',
              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)))),
          const SizedBox(height: 14),
          TextButton(onPressed: busy ? null : () => setState(() {
            registering = !registering; error = null;
          }), child: Text(registering ? 'Already have an account? Sign in'
            : 'New here? Create an account',
            style: const TextStyle(color: Color(0xffb5c1ff)))),
          const SizedBox(height: 25),
          const Divider(color: Color(0xff34435e)),
          Theme(data: Theme.of(context).copyWith(dividerColor: Colors.transparent,
            iconTheme: const IconThemeData(color: Color(0xffaab9d6))),
            child: ExpansionTile(tilePadding: EdgeInsets.zero,
              title: const Text('Server settings', style: TextStyle(
                color: Color(0xffb9c5dd), fontSize: 13)),
              subtitle: Text(server.text, maxLines: 1, overflow: TextOverflow.ellipsis,
                style: const TextStyle(color: Color(0xff7f91b6), fontSize: 11)),
              children: [_authField(server, 'Trusted server HTTPS address',
                Icons.dns_outlined)])),
          const SizedBox(height: 16),
          const Text('No SIM is needed for internet access over Wi-Fi. Offline communication requires a compatible local route.',
            style: TextStyle(color: Color(0xff8394b5), fontSize: 12, height: 1.4)),
        ]))))));

  Widget _authField(TextEditingController controller, String label, IconData icon,
      {bool hidden = false, bool number = false}) => TextField(
    controller: controller, obscureText: hidden, autocorrect: false,
    keyboardType: number ? TextInputType.number : TextInputType.text,
    style: const TextStyle(color: Colors.white),
    decoration: InputDecoration(labelText: label,
      labelStyle: const TextStyle(color: Color(0xffb1bed7)),
      prefixIcon: Icon(icon, color: const Color(0xff9baef0)),
      filled: true, fillColor: const Color(0xff182641),
      enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: Color(0xff354663))),
      focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: Color(0xff8695ff), width: 1.5))));

  Widget _accountView() => IndexedStack(index: selectedTab, children: [
    _homeScreen(), _tabScroll(_roomContent('chat')),
    _tabScroll(_callContent()), _tabScroll(_roomContent('meeting')),
    MorePage(api: api, rooms: rooms,
      openChats: () => setState(() => selectedTab = 1),
      openCalls: () => setState(() => selectedTab = 2),
      openMeetings: () => setState(() => selectedTab = 3),
      openMedia: _openMedia, connect: _connectUsername,
      invite: _referFriend, inviteContact: _inviteContact,
      connectCode: _pair),
  ]);

  void _openMedia() => Navigator.push(context,
    MaterialPageRoute<void>(builder: (_) => Scaffold(
      appBar: AppBar(title: const Text('Discover')),
      body: MediaHub(api: api))));

  Widget _tabScroll(List<Widget> children) => RefreshIndicator(onRefresh: refresh,
    child: ListView(padding: const EdgeInsets.fromLTRB(20, 12, 20, 36), children: [
      if (error != null) Padding(padding: const EdgeInsets.only(bottom: 12),
        child: Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
      ...children,
    ]));

  Widget _homeScreen() => ColoredBox(color: const Color(0xff0b142b),
    child: RefreshIndicator(onRefresh: refresh, child: ListView(
      padding: const EdgeInsets.fromLTRB(20, 22, 20, 32), children: _homeContent())));

  List<Widget> _homeContent() => [
    if (error != null) Padding(padding: const EdgeInsets.only(bottom: 12),
      child: Text(error!, style: const TextStyle(color: Color(0xffff9ca5)))),
    const Text('YOUR SPACE', style: TextStyle(color: Color(0xffaebcff), fontSize: 11,
      fontWeight: FontWeight.w800, letterSpacing: 1.8)),
    const SizedBox(height: 5),
    Text('Hi, ${me!['display']}', maxLines: 1, overflow: TextOverflow.ellipsis,
      style: const TextStyle(fontSize: 29, fontWeight: FontWeight.w800, color: Colors.white)),
    const SizedBox(height: 5),
    const Text('Connect beyond boundaries.',
      style: TextStyle(color: Color(0xffaebbd4), fontSize: 14)),
    const SizedBox(height: 18),
    Container(padding: const EdgeInsets.all(18), decoration: BoxDecoration(
      color: const Color(0xff182b55), borderRadius: BorderRadius.circular(22),
      border: Border.all(color: const Color(0xff384e82))), child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('FIND YOUR PEOPLE', style: TextStyle(color: Color(0xffb9c7fa),
          fontSize: 11, fontWeight: FontWeight.w800, letterSpacing: 1.5)),
        const SizedBox(height: 7),
        const Text('Start with a username', style: TextStyle(color: Colors.white,
          fontSize: 21, fontWeight: FontWeight.w800)),
        const SizedBox(height: 5),
        const Text('No code needed. Your contact approves the request.',
          style: TextStyle(color: Color(0xffc7d1e5), fontSize: 13)),
        const SizedBox(height: 13),
        Wrap(spacing: 8, runSpacing: 4, children: [
          FilledButton.icon(onPressed: _connectUsername,
            icon: const Icon(Icons.person_search_outlined), label: const Text('Find username')),
          TextButton.icon(onPressed: _myCode, icon: const Icon(Icons.password),
            label: const Text('My code'), style: TextButton.styleFrom(
              foregroundColor: const Color(0xffc7d1e5))),
        ]),
      ])),
    const SizedBox(height: 23), _darkHeading('Quick actions',
      'Your conversations and spaces'),
    const SizedBox(height: 12),
    Row(children: [Expanded(child: _compactAction(Icons.chat_bubble_outline, 'New chat',
      () => setState(() => selectedTab = 1))),
      Expanded(child: _compactAction(Icons.call_outlined, 'Call',
        () => setState(() => selectedTab = 2))),
      Expanded(child: _compactAction(Icons.videocam_outlined, 'Meet',
        () => setState(() => selectedTab = 3))),
      Expanded(child: _compactAction(Icons.play_circle_outline, 'Media', _openMedia))]),
    const SizedBox(height: 17),
    Container(decoration: BoxDecoration(color: const Color(0xff142d3d),
      borderRadius: BorderRadius.circular(16)), child: ListTile(
      leading: const Icon(Icons.ios_share, color: Color(0xff75d8ca)),
      title: const Text('Bring a friend to Linkora', style: TextStyle(
        color: Colors.white, fontWeight: FontWeight.w700)),
      subtitle: const Text('Invite using your contacts or share an app link',
        style: TextStyle(color: Color(0xffb9ced3), fontSize: 12)),
      trailing: const Icon(Icons.chevron_right, color: Color(0xff75d8ca)),
      onTap: _inviteContact)),
    if (requests.isNotEmpty) ...[const SizedBox(height: 28),
      _darkHeading('Requests', '${requests.length} waiting for your approval'),
      const SizedBox(height: 10), ..._requestCards()],
    const SizedBox(height: 26), _darkHeading('Recent activity',
      'Only your real conversations and meetings'),
    const SizedBox(height: 12),
    if (rooms.isEmpty) Container(padding: const EdgeInsets.all(22),
      decoration: BoxDecoration(color: const Color(0xff17233c),
        borderRadius: BorderRadius.circular(18)),
      child: const Row(children: [Icon(Icons.forum_outlined,
        color: Color(0xffaebcff)), SizedBox(width: 16),
        Expanded(child: Text('No conversations yet. Connect with a username or share your code.',
          style: TextStyle(color: Color(0xffc6d0e4), height: 1.4)))])),
    ...rooms.take(4).map((raw) => _roomCard(raw as Map)),
    if (rooms.length > 4) TextButton(onPressed: () => setState(() => selectedTab = 1),
      child: const Text('View conversations',
        style: TextStyle(color: Color(0xffb9c4ff)))),
  ];

  Widget _compactAction(IconData icon, String title, VoidCallback action) =>
    Material(color: const Color(0xff1a2947), borderRadius: BorderRadius.circular(15),
      child: InkWell(onTap: action, borderRadius: BorderRadius.circular(15),
        child: SizedBox(height: 88, child: Column(mainAxisAlignment: MainAxisAlignment.center,
          children: [Icon(icon, color: const Color(0xffaebcff), size: 27),
            const SizedBox(height: 8), Text(title, style: const TextStyle(
              color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700))]))));

  Widget _darkHeading(String title, String subtitle) => Column(
    crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(title, style: const TextStyle(fontSize: 20, color: Colors.white,
        fontWeight: FontWeight.w800)),
      const SizedBox(height: 3),
      Text(subtitle, style: const TextStyle(color: Color(0xff9eaccb), fontSize: 13)),
    ]);

  List<Widget> _roomContent(String kind) {
    final matching = rooms.where((raw) => (raw as Map)['kind'] == kind).toList();
    final meeting = kind == 'meeting';
    return [const SizedBox(height: 6),
      _sectionTitle(meeting ? 'Meetings' : 'Chats', meeting
        ? 'Rooms you host or have joined' : 'Private conversations with your connections'),
      const SizedBox(height: 18),
      FilledButton.icon(onPressed: meeting ? _createMeeting : _connectUsername,
        icon: Icon(meeting ? Icons.add : Icons.person_add_alt),
        label: Text(meeting ? 'Create meeting' : 'Connect a person')),
      if (meeting) TextButton.icon(onPressed: _joinMeeting,
        icon: const Icon(Icons.login), label: const Text('Join with code')),
      const SizedBox(height: 20),
      if (matching.isEmpty) _emptyState(meeting ? Icons.groups_outlined : Icons.chat_outlined,
        meeting ? 'No meetings yet' : 'No chats yet',
        meeting ? 'Create a meeting and share its invitation code.'
          : 'Find someone by username or share your code. They approve the request first.'),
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
    const SizedBox(height: 7),
    const Text('For view-only assistance, open a contact’s menu. The owner must start screen sharing with system consent.',
      style: TextStyle(color: inkMuted, fontSize: 12)),
    const SizedBox(height: 16),
    TextField(controller: callSearch, onChanged: (_) => setState(() {}),
      decoration: const InputDecoration(hintText: 'Search contacts and meetings',
        prefixIcon: Icon(Icons.search), filled: true, fillColor: Colors.white)),
    const SizedBox(height: 16),
    OutlinedButton.icon(onPressed: _connectUsername,
      icon: const Icon(Icons.person_search_outlined),
      label: const Text('Connect by username')),
    const SizedBox(height: 12),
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
          PopupMenuButton<String>(tooltip: 'More call options',
            onSelected: (choice) { if (choice == 'assist') _openCall(room, true, assistance: true); },
            itemBuilder: (_) => const [PopupMenuItem(value: 'assist',
              child: Text('View-only remote assistance'))]),
        ])));
    }),
  ];
  }

  void _openCall(Map room, bool video, {bool assistance = false, bool ring = true}) => Navigator.push(context,
    MaterialPageRoute<void>(builder: (_) => CallPage(api: api, room: room,
      myId: '${me!['id']}', video: video, assistance: assistance, ring: ring)));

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
    Card(child: ExpansionTile(leading: const Icon(Icons.dns_outlined),
      title: const Text('Connection details'),
      children: [Padding(padding: const EdgeInsets.fromLTRB(18, 0, 18, 16),
        child: Text('${api.server}', style: const TextStyle(color: inkMuted)))])),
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
