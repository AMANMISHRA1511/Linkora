import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/material.dart';

import 'linkora_api.dart';

class MorePage extends StatefulWidget {
  const MorePage({super.key, required this.api, required this.rooms,
    required this.openChats, required this.openCalls, required this.openMeetings,
    required this.openMedia, required this.connect, required this.invite,
    required this.inviteContact, required this.connectCode});

  final LinkoraApi api;
  final List<dynamic> rooms;
  final VoidCallback openChats, openCalls, openMeetings, openMedia, connect;
  final VoidCallback invite, inviteContact, connectCode;

  @override
  State<MorePage> createState() => _MorePageState();
}

class _MorePageState extends State<MorePage> {
  StreamSubscription<List<ConnectivityResult>>? subscription;
  List<ConnectivityResult>? transports;
  bool? serverReachable;

  @override
  void initState() {
    super.initState();
    unawaited(_check());
    subscription = Connectivity().onConnectivityChanged.listen((value) {
      if (mounted) setState(() => transports = value);
      unawaited(_checkServer());
    }, onError: (Object _) {
      if (mounted) setState(() => transports = null);
    });
  }

  Future<void> _check() async {
    try {
      final value = await Connectivity().checkConnectivity();
      if (mounted) setState(() => transports = value);
    } catch (_) {
      if (mounted) setState(() => transports = null);
    }
    await _checkServer();
  }

  Future<void> _checkServer() async {
    try {
      await widget.api.get('/api/health');
      if (mounted) setState(() => serverReachable = true);
    } catch (_) {
      if (mounted) setState(() => serverReachable = false);
    }
  }

  @override
  void dispose() {
    subscription?.cancel();
    super.dispose();
  }

  String get transportLabel {
    final value = transports;
    if (value == null) return 'Checking device network';
    if (value.contains(ConnectivityResult.wifi)) return 'Wi-Fi connected';
    if (value.contains(ConnectivityResult.mobile)) return 'Mobile data connected';
    if (value.contains(ConnectivityResult.ethernet)) return 'Ethernet connected';
    if (value.contains(ConnectivityResult.bluetooth)) return 'Bluetooth network transport';
    if (value.contains(ConnectivityResult.vpn)) return 'VPN connected';
    if (value.contains(ConnectivityResult.none)) return 'No active network';
    return 'Other network transport';
  }

  Widget section(String title) => Padding(padding: const EdgeInsets.fromLTRB(2, 22, 2, 10),
    child: Text(title, style: const TextStyle(color: Color(0xffe9edff),
      fontSize: 17, fontWeight: FontWeight.w800)));

  Widget item(IconData icon, String title, String detail, VoidCallback? action,
      {String? badge}) => Card(color: const Color(0xff192743),
    margin: const EdgeInsets.only(bottom: 9),
    child: ListTile(onTap: action, contentPadding: const EdgeInsets.symmetric(
      horizontal: 14, vertical: 5),
      leading: Container(width: 43, height: 43, decoration: BoxDecoration(
        color: const Color(0xff293b65), borderRadius: BorderRadius.circular(12)),
        child: Icon(icon, color: const Color(0xffbac5ff))),
      title: Text(title, style: const TextStyle(color: Colors.white,
        fontSize: 15, fontWeight: FontWeight.w700)),
      subtitle: Text(detail, style: const TextStyle(color: Color(0xffa8b7d4), fontSize: 12)),
      trailing: badge == null ? Icon(action == null ? Icons.lock_outline : Icons.chevron_right,
        color: const Color(0xffb4c0db)) : Text(badge,
        style: const TextStyle(color: Color(0xffb5c6ff), fontSize: 11))));

  @override
  Widget build(BuildContext context) => ColoredBox(color: const Color(0xff0b142b),
    child: RefreshIndicator(onRefresh: _check,
      child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
        const Text('Explore Linkora', style: TextStyle(color: Colors.white,
          fontWeight: FontWeight.w800, fontSize: 27)),
        const SizedBox(height: 4),
        const Text('Your connections and tools, with honest availability.',
          style: TextStyle(color: Color(0xffa8b7d4))),
        section('Connect'),
        item(Icons.person_add_alt_1_outlined, 'Find by username',
          'Request a connection without a code', widget.connect),
        item(Icons.password_outlined, 'Use a connection code',
          'Optional six-digit code for a trusted person', widget.connectCode),
        item(Icons.contacts_outlined, 'Invite from contacts',
          'Choose one person on your device', widget.inviteContact),
        item(Icons.ios_share_outlined, 'Refer a friend',
          'Share the APK release link', widget.invite),
        item(Icons.devices_outlined, 'Connected people',
          '${widget.rooms.where((r) => (r as Map)['kind'] == 'chat').length} approved chats',
          widget.openChats),
        section('Sharing and media'),
        item(Icons.attach_file, 'Send files', 'Select an approved conversation', widget.openChats),
        item(Icons.screen_share_outlined, 'Share screen',
          'Open a call; the owner must approve screen capture', widget.openCalls),
        item(Icons.support_agent_outlined, 'Remote assistance',
          'View-only session with the owner’s consent', widget.openCalls),
        item(Icons.music_note_outlined, 'Music and video',
          'Search available licensed providers', widget.openMedia),
        item(Icons.sports_esports_outlined, 'Play together',
          'Tic-tac-toe in an approved chat', widget.openChats),
        item(Icons.cast_outlined, 'TV casting',
          'Native receiver integration is pending', null, badge: 'Pending'),
        section('Network'),
        item(Icons.wifi_outlined, transportLabel,
          serverReachable == null ? 'Checking Linkora server…' :
          serverReachable! ? 'Linkora server reachable' : 'Linkora server unreachable', _check),
        item(Icons.bluetooth_outlined, 'Bluetooth nearby',
          'Peer communication is not available in this build', null, badge: 'Pending'),
        item(Icons.wifi_tethering_outlined, 'Wi-Fi Direct / offline mesh',
          'Peer routing is not available in this build', null, badge: 'Pending'),
        const Padding(padding: EdgeInsets.only(top: 4), child: Text(
          'A Wi-Fi icon indicates a network connection, not an offline Linkora route.',
          style: TextStyle(color: Color(0xff8f9fbd), fontSize: 12))),
        section('Meetings'),
        item(Icons.groups_outlined, 'Your meetings',
          'Create or join an approved room', widget.openMeetings),
      ])));
}
