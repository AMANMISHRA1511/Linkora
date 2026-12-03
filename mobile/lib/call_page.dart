import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_webrtc/flutter_webrtc.dart';

import 'linkora_api.dart';

class CallPage extends StatefulWidget {
  const CallPage({super.key, required this.api, required this.room,
    required this.myId, required this.video});
  final LinkoraApi api;
  final Map room;
  final String myId;
  final bool video;

  @override
  State<CallPage> createState() => _CallPageState();
}

class _Peer {
  _Peer(this.connection, this.renderer);
  final RTCPeerConnection connection;
  final RTCVideoRenderer renderer;
  final List<RTCIceCandidate> pending = [];
  bool offered = false;
  String state = 'Connecting';
}

class _CallPageState extends State<CallPage> {
  final localRenderer = RTCVideoRenderer();
  final peers = <String, _Peer>{};
  StreamSubscription<Map<String, dynamic>>? events;
  Future<void> serial = Future.value();
  MediaStream? local;
  List<dynamic> iceServers = [];
  String status = 'Requesting microphone permission';
  String? error;
  bool ready = false, ending = false, muted = false, cameraOff = false;
  bool speakerOn = true;

  String get roomId => '${widget.room['id']}';

  @override
  void initState() {
    super.initState();
    events = widget.api.events.listen((event) {
      serial = serial.then((_) => _handle(event)).catchError((Object e) {
        if (mounted) setState(() { error = 'Media connection: $e'; status = 'Connection error'; });
      });
    });
    _start();
  }

  Future<void> _start() async {
    try {
      await localRenderer.initialize();
      final config = await widget.api.get('/api/config') as Map;
      iceServers = List<dynamic>.from(config['iceServers'] as List? ?? []);
      local = await navigator.mediaDevices.getUserMedia({
        'audio': {'echoCancellation': true, 'noiseSuppression': true},
        'video': widget.video ? {'facingMode': 'user', 'width': 640, 'height': 480} : false,
      });
      if (!mounted || ending) { for (final track in local!.getTracks()) { track.stop(); } return; }
      localRenderer.srcObject = local;
      await Helper.setSpeakerphoneOn(true);
      setState(() { ready = true; status = 'Connecting to room'; });
      if (!widget.api.sendSocket({'type': 'call_join', 'room_id': roomId})) {
        widget.api.connectSocket();
      }
    } catch (e) {
      if (mounted) {
        setState(() { error = 'Camera/microphone or server unavailable: $e';
          status = 'Unable to start call'; });
      }
    }
  }

  Future<void> _handle(Map<String, dynamic> event) async {
    if (!mounted || ending) return;
    if (event['type'] == 'ready' && ready) {
      await _closePeers();
      widget.api.sendSocket({'type': 'call_join', 'room_id': roomId});
      setState(() => status = 'Reconnecting to room');
    }
    if (event['type'] == 'error') {
      setState(() { error = '${event['message']}'; status = 'Call unavailable'; });
      return;
    }
    if (event['room_id'] != roomId) return;
    if (event['type'] == 'call_presence') {
      final ids = (event['participants'] as List? ?? []).map((x) => '$x').toList();
      for (final id in peers.keys.toList()) {
        if (!ids.contains(id)) await _removePeer(id);
      }
      for (final id in ids) {
        if (id == widget.myId || peers.containsKey(id)) continue;
        final peer = await _peer(id);
        if (widget.myId.compareTo(id) < 0) await _offer(id, peer);
      }
      if (mounted) {
        setState(() => status = ids.length < 2
          ? 'Waiting for someone to join this room' : 'Connecting media to ${ids.length - 1} peer(s)');
      }
    } else if (event['type'] == 'signal') {
      final id = '${event['from']}';
      if (id == widget.myId || event['signal'] is! Map) return;
      final peer = await _peer(id);
      final signal = event['signal'] as Map;
      if (signal['description'] is Map) {
        final description = signal['description'] as Map;
        final kind = '${description['type']}';
        if (kind != 'offer' && kind != 'answer') return;
        await peer.connection.setRemoteDescription(
          RTCSessionDescription('${description['sdp']}', kind));
        for (final candidate in peer.pending.toList()) {
          await peer.connection.addCandidate(candidate);
        }
        peer.pending.clear();
        if (kind == 'offer') {
          final answer = await peer.connection.createAnswer();
          await peer.connection.setLocalDescription(answer);
          _signal(id, {'description': {'type': answer.type, 'sdp': answer.sdp}});
        }
      } else if (signal['candidate'] is Map) {
        final data = signal['candidate'] as Map;
        final candidate = RTCIceCandidate('${data['candidate']}',
          data['sdpMid']?.toString(), data['sdpMLineIndex'] as int?);
        if (await peer.connection.getRemoteDescription() == null) {
          peer.pending.add(candidate);
        } else {
          await peer.connection.addCandidate(candidate);
        }
      }
    }
  }

  Future<_Peer> _peer(String id) async {
    if (peers.containsKey(id)) return peers[id]!;
    final pc = await createPeerConnection({'iceServers': iceServers},
      {'sdpSemantics': 'unified-plan'});
    final renderer = RTCVideoRenderer();
    await renderer.initialize();
    final peer = _Peer(pc, renderer);
    peers[id] = peer;
    pc.onIceCandidate = (candidate) {
      if (candidate.candidate != null) {
        _signal(id, {'candidate': {
          'candidate': candidate.candidate, 'sdpMid': candidate.sdpMid,
          'sdpMLineIndex': candidate.sdpMLineIndex,
        }});
      }
    };
    pc.onTrack = (event) {
      if (event.streams.isNotEmpty) {
        renderer.srcObject = event.streams.first;
        if (mounted) setState(() {});
      }
    };
    pc.onConnectionState = (state) {
      peer.state = state.toString().split('.').last;
      if (mounted) {
        setState(() {
          if (state == RTCPeerConnectionState.RTCPeerConnectionStateConnected) {
            status = 'Media connected';
          } else if (state == RTCPeerConnectionState.RTCPeerConnectionStateFailed) {
            status = 'No media route to this person';
          } else if (state == RTCPeerConnectionState.RTCPeerConnectionStateDisconnected) {
            status = 'Media disconnected — reconnecting';
          }
        });
      }
    };
    for (final track in local!.getTracks()) {
      await pc.addTrack(track, local!);
    }
    return peer;
  }

  Future<void> _offer(String id, _Peer peer) async {
    if (peer.offered) return;
    peer.offered = true;
    final offer = await peer.connection.createOffer();
    await peer.connection.setLocalDescription(offer);
    _signal(id, {'description': {'type': offer.type, 'sdp': offer.sdp}});
  }

  void _signal(String id, Map<String, dynamic> payload) {
    widget.api.sendSocket({'type': 'signal', 'room_id': roomId, 'to': id,
      'signal': payload});
  }

  Future<void> _removePeer(String id) async {
    final peer = peers.remove(id);
    if (peer == null) return;
    await peer.connection.close();
    await peer.connection.dispose();
    peer.renderer.srcObject = null;
    await peer.renderer.dispose();
    if (mounted) setState(() {});
  }

  Future<void> _closePeers() async {
    for (final id in peers.keys.toList()) { await _removePeer(id); }
  }

  Future<void> _end() async {
    if (ending) return;
    ending = true;
    widget.api.sendSocket({'type': 'call_leave', 'room_id': roomId});
    await events?.cancel();
    await _closePeers();
    for (final track in local?.getTracks() ?? <MediaStreamTrack>[]) { track.stop(); }
    localRenderer.srcObject = null;
    await localRenderer.dispose();
    if (mounted) Navigator.pop(context);
  }

  @override
  void dispose() {
    if (!ending) unawaited(_end());
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: const Color(0xff101e38),
    appBar: AppBar(backgroundColor: const Color(0xff101e38), foregroundColor: Colors.white,
      title: Text('${widget.room['title']}'), leading: IconButton(
        icon: const Icon(Icons.arrow_back), onPressed: _end)),
    body: SafeArea(child: Column(children: [
      Padding(padding: const EdgeInsets.all(16), child: Column(children: [
        Text(status, style: const TextStyle(color: Colors.white, fontSize: 17)),
        if (iceServers.isEmpty) const Text('No internet relay configured. Local routes may work.',
          style: TextStyle(color: Color(0xffabb8d3), fontSize: 12)),
        if (error != null) Text(error!, style: const TextStyle(color: Color(0xffffaaa9))),
      ])),
      Expanded(child: peers.isEmpty ? Center(child: Column(
        mainAxisSize: MainAxisSize.min, children: [
          const CircleAvatar(radius: 52, backgroundColor: Color(0xff5261a9),
            child: Icon(Icons.person, size: 54, color: Colors.white)),
          const SizedBox(height: 18), Text('${widget.room['title']}',
            style: const TextStyle(color: Colors.white, fontSize: 24)),
        ])) : GridView.builder(padding: const EdgeInsets.all(8),
          gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
            crossAxisCount: peers.length == 1 ? 1 : 2, childAspectRatio: 0.85),
          itemCount: peers.length, itemBuilder: (context, index) {
            final id = peers.keys.elementAt(index);
            final peer = peers[id]!;
            return Card(clipBehavior: Clip.antiAlias, color: const Color(0xff263758),
              child: Stack(children: [
                if (peer.renderer.srcObject?.getVideoTracks().isNotEmpty == true)
                  Positioned.fill(child: RTCVideoView(peer.renderer,
                    objectFit: RTCVideoViewObjectFit.RTCVideoViewObjectFitCover)),
                Positioned(left: 12, bottom: 12, child: Text('$id · ${peer.state}',
                  style: const TextStyle(color: Colors.white))),
              ]));
          })),
      if (widget.video && ready) SizedBox(height: 130, width: 110,
        child: RTCVideoView(localRenderer, mirror: true)),
      Padding(padding: const EdgeInsets.fromLTRB(8, 12, 8, 20), child: Wrap(
        alignment: WrapAlignment.center, spacing: 12, children: [
          _control(muted ? Icons.mic_off : Icons.mic, muted ? 'Unmute' : 'Mute', () {
            muted = !muted;
            for (final track in local?.getAudioTracks() ?? <MediaStreamTrack>[]) {
              track.enabled = !muted;
            }
            setState(() {});
          }),
          if (widget.video) _control(cameraOff ? Icons.videocam_off : Icons.videocam,
            cameraOff ? 'Camera on' : 'Camera off', () {
              cameraOff = !cameraOff;
              for (final track in local?.getVideoTracks() ?? <MediaStreamTrack>[]) {
                track.enabled = !cameraOff;
              }
              setState(() {});
            }),
          _control(speakerOn ? Icons.volume_up : Icons.hearing,
            speakerOn ? 'Earpiece' : 'Speaker', () async {
              speakerOn = !speakerOn;
              await Helper.setSpeakerphoneOn(speakerOn);
              if (mounted) setState(() {});
            }),
              if (widget.video) _control(Icons.flip_camera_android, 'Flip', () async {
            final tracks = local?.getVideoTracks() ?? [];
            if (tracks.isNotEmpty) await Helper.switchCamera(tracks.first);
          }),
          _control(Icons.call_end, 'End', _end, danger: true),
        ])),
    ])),
  );

  Widget _control(IconData icon, String label, VoidCallback action, {bool danger = false}) =>
    Column(mainAxisSize: MainAxisSize.min, children: [
      IconButton.filled(onPressed: action, icon: Icon(icon),
        style: IconButton.styleFrom(backgroundColor: danger ? const Color(0xffd94552)
          : const Color(0xff334666), foregroundColor: Colors.white)),
      Text(label, style: const TextStyle(color: Colors.white, fontSize: 11)),
    ]);
}
