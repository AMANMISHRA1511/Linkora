import 'dart:async';

import 'package:flutter/material.dart';
import 'package:just_audio/just_audio.dart';
import 'package:video_player/video_player.dart';
import 'package:url_launcher/url_launcher.dart';

import 'linkora_api.dart';

const _navy = Color(0xff10213f);
const _indigo = Color(0xff4858c9);
const _muted = Color(0xff66748b);

class MediaHub extends StatefulWidget {
  const MediaHub({super.key, required this.api});
  final LinkoraApi api;
  @override
  State<MediaHub> createState() => _MediaHubState();
}

class _MediaHubState extends State<MediaHub> {
  int tab = 0;
  @override
  Widget build(BuildContext context) => Column(children: [
    Padding(padding: const EdgeInsets.fromLTRB(20, 14, 20, 6), child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const Text('Discover', style: TextStyle(fontSize: 28, color: _navy,
        fontWeight: FontWeight.w800)),
      const Text('Real music and videos from their providers.',
        style: TextStyle(color: _muted)),
      const SizedBox(height: 18),
      SegmentedButton<int>(segments: const [
        ButtonSegment(value: 0, icon: Icon(Icons.music_note), label: Text('Music')),
        ButtonSegment(value: 1, icon: Icon(Icons.movie_outlined), label: Text('Video')),
      ], selected: {tab}, onSelectionChanged: (v) => setState(() => tab = v.first)),
    ])),
    Expanded(child: IndexedStack(index: tab, children: [
      _MusicSearch(api: widget.api), _VideoSearch(api: widget.api),
    ])),
  ]);
}

class _MusicSearch extends StatefulWidget {
  const _MusicSearch({required this.api});
  final LinkoraApi api;
  @override
  State<_MusicSearch> createState() => _MusicSearchState();
}

class _MusicSearchState extends State<_MusicSearch> {
  final query = TextEditingController();
  final jioLink = TextEditingController();
  final player = AudioPlayer();
  List<dynamic> tracks = [];
  int current = -1;
  bool searching = false;
  String? error;

  Future<void> search() async {
    final q = query.text.trim();
    if (q.isEmpty || searching) return;
    setState(() { searching = true; error = null; tracks = []; current = -1; });
    await player.stop();
    try {
      final result = await widget.api.get('/api/music/search?q=${Uri.encodeQueryComponent(q)}') as Map;
      if (mounted) setState(() => tracks = List<dynamic>.from(result['tracks'] as List));
    } catch (e) { if (mounted) setState(() => error = '$e'); }
    finally { if (mounted) setState(() => searching = false); }
  }

  Future<void> play(int index) async {
    if (index < 0 || index >= tracks.length) return;
    final track = tracks[index] as Map;
    final uri = Uri.tryParse('${track['audio']}');
    if (uri?.scheme != 'https') return;
    try {
      await player.setUrl(uri.toString());
      if (mounted) setState(() { current = index; error = null; });
      unawaited(player.play());
    } catch (e) { if (mounted) setState(() => error = 'Could not play this song: $e'); }
  }

  Future<void> openJioSaavn() async {
    final uri = Uri.tryParse(jioLink.text.trim());
    if (uri == null || uri.scheme != 'https' ||
        !{'jiosaavn.com', 'www.jiosaavn.com'}.contains(uri.host.toLowerCase()) ||
        uri.userInfo.isNotEmpty) {
      setState(() => error = 'Paste an official https://www.jiosaavn.com song or playlist link.');
      return;
    }
    try {
      if (!await launchUrl(uri, mode: LaunchMode.externalApplication) && mounted) {
        setState(() => error = 'No app or browser can open this JioSaavn link.');
      }
    } catch (e) { if (mounted) setState(() => error = 'Could not open JioSaavn: $e'); }
  }

  @override
  void dispose() { query.dispose(); jioLink.dispose(); player.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) => ListView(
    padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
    Card(color: const Color(0xff15243f), child: Padding(padding: const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('JioSaavn links', style: TextStyle(color: Colors.white,
          fontSize: 17, fontWeight: FontWeight.w800)),
        const SizedBox(height: 4),
        const Text('Open an official song or playlist link in JioSaavn. Catalog search and in-app streaming require provider authorization.',
          style: TextStyle(color: Color(0xffbbc9e3), fontSize: 12)),
        const SizedBox(height: 12),
        TextField(controller: jioLink, keyboardType: TextInputType.url,
          style: const TextStyle(color: Colors.white),
          decoration: const InputDecoration(hintText: 'https://www.jiosaavn.com/song/…',
            hintStyle: TextStyle(color: Color(0xffa2afc8)),
            prefixIcon: Icon(Icons.link, color: Color(0xffbbc9e3)))),
        const SizedBox(height: 8),
        Align(alignment: Alignment.centerRight, child: TextButton.icon(
          onPressed: openJioSaavn, icon: const Icon(Icons.open_in_new),
          label: const Text('Open official link'))),
      ]))),
    const SizedBox(height: 17),
    const Text('Jamendo music', style: TextStyle(color: _navy, fontSize: 22,
      fontWeight: FontWeight.w800)),
    const SizedBox(height: 5),
    const Text('Search the licensed Jamendo catalog. Songs load from the live API.',
      style: TextStyle(color: _muted)),
    const SizedBox(height: 16),
    TextField(controller: query, textInputAction: TextInputAction.search,
      onSubmitted: (_) => search(),
      decoration: InputDecoration(hintText: 'Song, artist or genre',
        prefixIcon: const Icon(Icons.search), suffixIcon: IconButton(
          tooltip: 'Search music', onPressed: search, icon: const Icon(Icons.arrow_forward)))),
    if (searching) const LinearProgressIndicator(),
    if (error != null) Padding(padding: const EdgeInsets.symmetric(vertical: 16),
      child: Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
    if (current >= 0) Card(child: Padding(padding: const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('NOW PLAYING · JAMENDO', style: TextStyle(fontSize: 11,
          color: _indigo, fontWeight: FontWeight.w800, letterSpacing: 1)),
        const SizedBox(height: 8),
        Text('${(tracks[current] as Map)['title']}', maxLines: 2,
          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 17)),
        StreamBuilder<Duration>(stream: player.positionStream, builder: (context, snapshot) {
          final duration = player.duration ?? Duration.zero;
          final seconds = duration.inSeconds.toDouble();
          return Slider(value: (snapshot.data?.inSeconds.toDouble() ?? 0).clamp(0, seconds),
            max: seconds > 0 ? seconds : 1, onChanged: seconds > 0
              ? (v) => player.seek(Duration(seconds: v.round())) : null);
        }),
        Row(mainAxisAlignment: MainAxisAlignment.center, children: [
          IconButton(tooltip: 'Previous song', onPressed: current > 0
            ? () => play(current - 1) : null, icon: const Icon(Icons.skip_previous)),
          StreamBuilder<PlayerState>(stream: player.playerStateStream,
            builder: (context, snapshot) => IconButton(
              tooltip: snapshot.data?.playing == true ? 'Pause song' : 'Play song',
              onPressed: () => snapshot.data?.playing == true ? player.pause() : player.play(),
              icon: Icon(snapshot.data?.playing == true ? Icons.pause_circle_filled
                : Icons.play_circle_fill, color: _indigo, size: 42))),
          IconButton(tooltip: 'Next song', onPressed: current + 1 < tracks.length
            ? () => play(current + 1) : null, icon: const Icon(Icons.skip_next)),
        ]),
      ]))),
    if (!searching && tracks.isEmpty && error == null) const _Empty(
      icon: Icons.library_music_outlined, title: 'Find your next track',
      detail: 'Search to load real songs. No sample catalog is shown.'),
    ...List.generate(tracks.length, (i) {
      final track = tracks[i] as Map;
      return Card(child: ListTile(
        leading: const Icon(Icons.music_note, color: _indigo),
        title: Text('${track['title']}', maxLines: 1, overflow: TextOverflow.ellipsis),
        subtitle: Text('${track['artist']} · Jamendo'),
        selected: i == current, trailing: const Icon(Icons.play_arrow),
        onTap: () => play(i)));
    }),
  ]);
}

class _VideoSearch extends StatefulWidget {
  const _VideoSearch({required this.api});
  final LinkoraApi api;
  @override
  State<_VideoSearch> createState() => _VideoSearchState();
}

class _VideoSearchState extends State<_VideoSearch> {
  final query = TextEditingController();
  List<dynamic> hosts = [], videos = [];
  String? host, error;
  VideoPlayerController? player;
  int current = -1;
  bool searching = false;

  @override
  void initState() { super.initState(); _config(); }

  Future<void> _config() async {
    try {
      final data = await widget.api.get('/api/video/config') as Map;
      if (mounted) {
        setState(() {
          hosts = List<dynamic>.from(data['peertube_hosts'] as List);
          host = hosts.isEmpty ? null : '${hosts.first}';
        });
      }
    } catch (e) { if (mounted) setState(() => error = '$e'); }
  }

  Future<void> search() async {
    final q = query.text.trim();
    if (q.isEmpty || host == null || searching) return;
    final old = player;
    setState(() { searching = true; error = null; videos = []; player = null; current = -1; });
    await old?.dispose();
    try {
      final data = await widget.api.get('/api/video/search?provider=peertube&host=$host&q=${Uri.encodeQueryComponent(q)}') as Map;
      if (mounted) setState(() => videos = List<dynamic>.from(data['videos'] as List));
    } catch (e) { if (mounted) setState(() => error = '$e'); }
    finally { if (mounted) setState(() => searching = false); }
  }

  Future<void> play(int index) async {
    final video = videos[index] as Map;
    if (video['stream'] == null) {
      try {
        final details = await widget.api.get('/api/video/playback?host=$host&id=${video['id']}') as Map;
        video['stream'] = details['stream'];
      } catch (e) { if (mounted) setState(() => error = '$e'); return; }
    }
    final stream = Uri.tryParse('${video['stream']}');
    if (stream?.scheme != 'https') {
      final page = Uri.tryParse('${video['url']}');
      if (page?.scheme == 'https' && !await launchUrl(page!, mode: LaunchMode.externalApplication)) {
        if (mounted) setState(() => error = 'Could not open the official video page.');
      }
      return;
    }
    final next = VideoPlayerController.networkUrl(stream!,
      videoPlayerOptions: VideoPlayerOptions(mixWithOthers: true));
    try {
      await next.initialize();
      if (!mounted) { await next.dispose(); return; }
      final old = player;
      setState(() { player = next; current = index; error = null; });
      await old?.pause();
      await old?.dispose();
      await next.play();
    } catch (e) {
      await next.dispose();
      if (mounted) setState(() => error = 'Video stream unavailable: $e');
    }
  }

  @override
  void dispose() { query.dispose(); player?.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) => ListView(
    padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
    const Text('PeerTube videos', style: TextStyle(color: _navy,
      fontWeight: FontWeight.w800, fontSize: 22)),
    const SizedBox(height: 5),
    const Text('Search videos hosted by a configured PeerTube instance.',
      style: TextStyle(color: _muted)),
    if (hosts.length > 1) DropdownButton<String>(value: host,
      items: hosts.map((v) => DropdownMenuItem(value: '$v', child: Text('$v'))).toList(),
      onChanged: (v) {
        final old = player;
        setState(() { host = v; videos = []; player = null; current = -1; });
        old?.dispose();
      }),
    const SizedBox(height: 16),
    TextField(controller: query, textInputAction: TextInputAction.search,
      onSubmitted: (_) => search(),
      decoration: InputDecoration(hintText: 'Search videos',
        prefixIcon: const Icon(Icons.search), suffixIcon: IconButton(
          tooltip: 'Search videos', onPressed: host == null ? null : search,
          icon: const Icon(Icons.arrow_forward)))),
    if (searching) const LinearProgressIndicator(),
    if (host == null && error == null) const _Empty(icon: Icons.movie_outlined,
      title: 'Video provider unavailable',
      detail: 'The server operator has not configured a PeerTube instance.'),
    if (error != null) Padding(padding: const EdgeInsets.symmetric(vertical: 16),
      child: Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
    if (player != null && player!.value.isInitialized) Card(
      clipBehavior: Clip.antiAlias, child: Column(children: [
        AspectRatio(aspectRatio: player!.value.aspectRatio, child: VideoPlayer(player!)),
        Padding(padding: const EdgeInsets.all(12), child: Column(children: [
          Text('${(videos[current] as Map)['title']}', maxLines: 2,
            style: const TextStyle(fontWeight: FontWeight.w700)),
          VideoProgressIndicator(player!, allowScrubbing: true,
            padding: const EdgeInsets.symmetric(vertical: 12)),
          ValueListenableBuilder<VideoPlayerValue>(valueListenable: player!,
            builder: (context, value, _) => IconButton(
              tooltip: value.isPlaying ? 'Pause video' : 'Play video',
              onPressed: () => value.isPlaying ? player!.pause() : player!.play(),
              icon: Icon(value.isPlaying ? Icons.pause_circle_filled
                : Icons.play_circle_fill, color: _indigo, size: 42))),
        ])),
      ])),
    if (!searching && videos.isEmpty && host != null && error == null)
      const _Empty(icon: Icons.play_circle_outline, title: 'Find a video',
        detail: 'Search to fetch live results from PeerTube.'),
    ...List.generate(videos.length, (i) {
      final row = videos[i] as Map;
      return Card(child: ListTile(
        leading: const Icon(Icons.smart_display_outlined, color: _indigo),
        title: Text('${row['title']}', maxLines: 2, overflow: TextOverflow.ellipsis),
        subtitle: Text('${row['channel']} · ${row['provider']}'),
        trailing: Icon(row['stream'] == null ? Icons.open_in_new : Icons.play_arrow),
        onTap: () => play(i)));
    }),
  ]);
}

class _Empty extends StatelessWidget {
  const _Empty({required this.icon, required this.title, required this.detail});
  final IconData icon;
  final String title, detail;
  @override
  Widget build(BuildContext context) => Card(child: Padding(
    padding: const EdgeInsets.symmetric(vertical: 32, horizontal: 24),
    child: Column(children: [Icon(icon, color: _indigo, size: 42),
      const SizedBox(height: 12), Text(title, style: const TextStyle(
        fontSize: 17, color: _navy, fontWeight: FontWeight.w700)),
      const SizedBox(height: 5), Text(detail, textAlign: TextAlign.center,
        style: const TextStyle(color: _muted))])));
}
