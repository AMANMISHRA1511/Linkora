# Linkora v0.6.0 — Video & Watch Together

## Use the player

Open **Video** from Home or Tools, or **Video player** during a call. The new persistent panel does not end the call, close the chat or send the media to the microphone. Each participant controls their own volume. Close the player to release media resources. The browser must support the selected file's codecs.

- Local video files play with HTML5 media controls, without an external API, after the app is loaded and the user is signed in. Select a WebVTT subtitle file if needed. Playback speed, picture-in-picture and the Remote Playback picker depend on browser capability. The local video file stays on the device unless intentionally uploaded in a room. TV casting is not guaranteed, especially for blob URLs or authenticated room URLs.
- Paste official YouTube links (including short links and Shorts). No key is needed to canonicalize/share a link or open it on the official service. Search and inline embedding require an operator-configured YouTube Data API key. Search requests use the official API with embeddable/syndicated filters; eligibility is checked before embedding. Public, embeddable videos explicitly marked not Made For Kids are eligible for the privacy-enhanced official player. Unknown or ineligible status falls back to the official site. No third-party player scripts run inside the authenticated Linkora document. Ads, controls, regional restrictions and the provider's playback policies are preserved. External playback is unloaded if the app is hidden or scrolled off screen. External embeds send data to their providers; do not enable them on a children's service without appropriate privacy review.
- PeerTube public-instance search and official embedded playback require a trusted operator-approved public instance hostname, not an API key. The server does not fetch arbitrary URLs supplied by users, and redirects are disabled for metadata API calls. The operator must verify the host and its content policies, DNS and network egress; avoid private/internal destinations. Each instance controls availability and may apply its own limits. P2P is disabled in the embed parameters. No downloading or scraping provider media.
- Save a video link to your local playlist, and optionally enable recent-link history in My video library. Links are saved per account in browser storage, not encrypted or synced; clear them from the library. The app does not persist third-party metadata or media. History is opt-in.
- Share official video links into approved chats; protected rooms use the existing shared-key encryption workflow. Friends open their own copies. No automatic YouTube/PeerTube synchronized playback, provider-video PiP guarantee, external-video casting guarantee, or ad/DRM bypass is included.

## Watch Together (shared files)

1. In an approved conversation or meeting, share a supported MP4/WebM/Ogg video with permission to distribute it, using Files. The current default server upload cap is 64 MiB (configurable). Encrypted file objects and rooms with a locally enabled shared-key protection setting are not supported by this player. Shared videos are server-readable, not end-to-end encrypted.
2. Open Watch together in chat or the call toolbar; select a shared video. The starter becomes the watch host. Only one active session per room is allowed. Other approved members receive an in-app event and can explicitly open and join the session.
3. The host uses **Play for everyone**, **Pause for everyone**, or seeks with native controls and presses **Sync current position**. The others can follow the host or watch independently. Shared state uses an authenticated room ID, session ID, monotonically increasing revision and a server timestamp. Clients poll every two seconds and refresh after live WebSocket events; follower drift above 1.5 seconds is corrected. Late joiners recover the current state. Browser autoplay rules may require a tap. Exact synchronization, low latency and codec compatibility are not guaranteed.
4. The host or room owner can end the shared session. Closing the player only leaves on the local device. Watch state expires four hours after the last host update. A server restart preserves the database state.

The video stream route supports HTTP range requests and checks room membership on each request. The HTML5 player fetches from the same server; this feature can work on a reachable local LAN without internet. A disconnected client cannot receive new shared state until its route returns. Calls are independent; no media is captured or rebroadcast by the watch feature.

## Optional free API configuration

YouTube: create a Google Cloud project, enable YouTube Data API v3, and create/restrict an API key. Use its free quota; search requests consume quota and provider limits may change. No paid subscription is required by Linkora, but individual provider content can be restricted. Do not expose the key in JS or commit it. PeerTube: choose a public instance you trust, review its policies, and configure only its hostname.

PowerShell:
```powershell
$env:LINKORA_YOUTUBE_API_KEY = 'YOUR_RESTRICTED_DATA_API_KEY'
$env:LINKORA_PEERTUBE_HOSTS = 'framatube.org'
python run_local.py
```
Linux/macOS:
```sh
export LINKORA_YOUTUBE_API_KEY='YOUR_RESTRICTED_DATA_API_KEY'
export LINKORA_PEERTUBE_HOSTS='framatube.org'
python run_local.py
```
The host above is an example to verify before enabling; no instance is enabled by default. Multiple hostnames may be comma-separated. Docker Compose accepts both variables and the previous Jamendo client ID. No API keys are required for local or shared-file playback. For connected devices, use an authenticated Linkora server reachable by those devices (HTTPS for browser media permissions outside localhost).

## API routes

- `GET /api/video/config` — enabled providers; no secrets.
- `GET /api/video/search?q=...&provider=youtube` or `provider=peertube&host=...` — authorized metadata search.
- `GET /api/video/resolve?url=...` — canonical official link and eligible embed URL or reason.
- `GET /api/rooms/{room}/videos` — supported shared files.
- `GET /api/rooms/{room}/videos/{file}/stream` — authorized video stream with byte ranges.
- `GET /api/rooms/{room}/watch` — current watch state.
- `POST /api/rooms/{room}/watch` — `{file_id}` starts a session.
- `PUT /api/rooms/{room}/watch` — `{session,version,position,playing}` host-only update.
- `POST /api/rooms/{room}/watch/end` — `{session}` host/room owner ends.
- WebSocket `watch_changed` announces that authorized clients should refresh their room state.

## Test evidence and limitations

- `python tests/video_qa.py`: five integration groups passed, with actual MP4 bytes generated by ffmpeg, range requests, unauthorized/invalid media rejection, host permissions, stale revision protection, real WebSocket events, official provider metadata fixtures, and PWA checks. No real provider request was used in these tests.
- `python tests/music_qa.py`: four existing integration groups passed.
- `python -m pytest -q tests/test_core.py`: three passed.
- JavaScript syntax and Python compilation passed.
- `python tests/video_browser_qa.py`: browser navigation blocked by `ERR_BLOCKED_BY_ADMINISTRATOR`; actual decoding, user interface interaction, synchronization across real browser players, subtitles, picture-in-picture and TV playback are not certified. PeerTube DNS lookup failed in this environment; no live external search or embed playback verified. No key was provisioned.
- Native casting and native mobile/TV packages remain pending, as do all previously documented production and device-testing gaps. This is a development release, not production certification.

References: https://developers.google.com/youtube/iframe_api_reference ; https://developers.google.com/youtube/data/reference/rest/v3/search/list ; https://developers.google.com/youtube/data/guides/made_for_kids_status ; https://developers.google.com/youtube/terms/developer-policies-guide ; https://docs.joinpeertube.org/support/doc/api/embeds
