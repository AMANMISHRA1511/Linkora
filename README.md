# Linkora v0.8.0 — Account protection and casting

**Release status: development build.** This repository contains the v0.8 source and subsequent fixes. Follow the [execution checklist](docs/EXECUTION_CHECKLIST.md) and [44-section coverage audit](docs/COVERAGE_V08.md). Native installers, public backend deployment, actual A/V calls, offline radio tests, native notifications and default audited end-to-end encryption are pending. Do not treat a debug package or passing backend suite as a production release.

The [verified Android debug builds and SHA-256 checksums](docs/DEBUG_BUILDS.md) are available for development testing. The phone APK currently runs the nearby client; the TV APK requires a trusted Linkora HTTPS server.

This is the latest development build. [Current release notes](docs/V0.8_RELEASE.md) · [44-section requirements audit](docs/COVERAGE_V08.md) · [QA log](docs/V0.8_TEST_LOG.txt).

New in this release: optional authenticator codes, history pagination and reconnect catch-up, receiver-approved shared-video casting, local voice notes, measured WebRTC call diagnostics, opt-in device notifications while connected, and reliability fixes. Start the app with `python -m pip install -r requirements.txt` followed by `python run_local.py` and open `http://localhost:8000`. Use Profile > Two-factor authentication to enroll; save the one-time recovery code offline. For casting, sign into the same account on two separate devices or browser profiles, upload a supported permitted video to a room, then open Tools > Cast to TV or computer on both devices. The receiver displays a code and approves. No paid API is needed for this shared-file cast. Run `bash tests/run_v08.sh` and `python tests/live_cast_qa.py` for testing. Do not treat the browser/native features as certified: browser policy blocked actual media tests and native SDKs/devices are unavailable. All older release notes below are historical; the current audit takes precedence.

---

# Latest release: Linkora v0.7.0 — Private devices and local tools

See [release notes, setup and remaining acceptance matrix](docs/V0.7_RELEASE.md). This update adds verified direct-chat key exchange, encrypted local notes vault, permission-scoped remote slide navigation, experimental Wi-Fi Direct Android source and optional local AI/transcription integration. The desktop launcher is `python desktop/launch.py`. Full regression command: `bash tests/run_v07.sh`. Native and browser media remain unverified; no production deployment or signed builds are included. Older sections below are historical.

# Latest release: Linkora v0.6.0 - Video & Watch Together

Open Video from Home/Tools or Watch together in an approved chat/call. Includes official YouTube links, optional Data API search and eligibility-checked embeds, optional allowlisted PeerTube search/embeds, local HTML5 media, local video library, and persistent host-controlled shared-file watch sessions. See [Video setup and test report](docs/VIDEO.md). Browser playback and external APIs remain unverified; native TV casting remains pending. The previous releases below are historical.

# Latest release: Linkora v0.5.0 — Music

Open Music from Home, Tools or an active conversation. This update adds JioSaavn official link sharing, personal local audio playback, and optional authorized Jamendo catalog search and playback. See [Music setup and test status](docs/MUSIC.md). Live provider requests and browser playback remain unverified. All prior v0.4 limitations remain.

# Latest release: Linkora v0.4.0

Read [the latest release notes](docs/V0.4_RELEASE.md), [all 44 prompt sections and missing requirements](docs/COVERAGE_V04.md), and [the original prompt](docs/REQUIREMENTS.md). The earlier README sections below describe previous releases and are historical.

New in v0.4: durable notifications, scheduled messages and reminders, account recovery, message search and bookmarks, trusted-contact safety alerts, operator-only admin panel and measured server metrics; push-to-talk browser source (actual media unverified). For setup, `python -m pip install -r requirements.txt` and `python run_local.py`. Run `python tests/services_qa.py` for the new integration tests or `bash tests/run_v04.sh` for all non-browser checks. The original native/gateway/mesh limitations remain. Use test data only, not production or emergency-critical communications.

# Latest release: Linkora v0.3.0

Start with [v0.3 release notes](docs/V0.3_RELEASE.md) and [mesh setup](docs/MESH.md). This release adds tested multi-hop store-and-forward transport, two more games, session/password management, TURN credential support, and unverified network-recovery and TV viewer source. The older setup/feature documentation follows for reference. The server still uses FastAPI/SQLite. No native package or public deployment is included.

Run `bash tests/run_v03.sh` after installing the development requirements to reproduce the non-browser tests.

---

# Linkora v0.2.0 — extended development release

**Read the [0.2 release notes](docs/V0.2_RELEASE.md) first** for current capabilities, tests, and limitations. The remaining README describes the baseline web application. New source modules are in `advanced.py`, `gateway.py`, `static/advanced.js`, `static/crypto.js`, `android/` and `apple/`. See [gateway setup](docs/GATEWAY.md), [Android source](android/README.md), and [Apple source](apple/README.md).

# Linkora

**Connect Beyond Boundaries.**

Version **0.1.0 — experimental web communication core**. This is runnable source code, not a complete production release or a signed mobile application. It implements a first vertical slice of the 44-section specification in `docs/REQUIREMENTS.md`.

## What is implemented

- Original responsive consumer web interface with six navigation sections, light/dark themes and a PWA shell.
- Username/password registration without a phone number, a permanent UUID-based Linkora identity, persistent sessions, password hashing with scrypt, and sign-out.
- Five-minute numeric pairing codes with account-holder approval; 24-hour meeting invitation codes with host approval.
- Persistent direct conversations and instant meeting rooms. Room membership gates chat, downloads, game state and signaling. Text message IDs support idempotent replay.
- Live WebSocket notifications, text messaging, connection status, and a local queue for messages typed during a network interruption while the application is open. No server route means no live delivery.
- Authenticated file uploads/downloads, multiple-file selection, upload progress and server-computed SHA-256. The initial per-file limit defaults to 64 MiB. Sharing is with approved room members, not arbitrary public links.
- Browser WebRTC audio/video call implementation with small group mesh signaling, mic/camera controls, screen capture where allowed, and ICE restart/reconnect logic. Screen sharing replaces the outgoing camera feed; simultaneous remote camera and screen streams are not implemented. Shared system audio is not implemented.
- Live reactions and persistent two-player tic-tac-toe that can be opened during a call.
- Participant-consent signaling and a browser MediaRecorder implementation for local mixed recording. Recording stops on membership changes, consent withdrawal or signaling disconnection. Recordings are downloaded to the local device; encrypted recording vault is not implemented.
- SQLite database, real HTTP and WebSocket server, and reproducible Docker configuration. No randomly generated performance statistics, fake peers, simulated payments or mock backend.

**Verification:** the original 3 backend tests, live TCP integration test and 12 expanded QA groups passed after fixing a logout/session-revocation defect. Browser end-to-end execution was attempted but Chromium rejected local navigation with `ERR_BLOCKED_BY_ADMINISTRATOR`. Therefore, browser rendering, actual audio/video streams, screen sharing, the client-side offline queue, recordings, and cross-device behavior are implemented in source but remain unverified. See `docs/TEST_REPORT.md`.

**Privacy warning:** messages, file data and queued text are not end-to-end encrypted in this release. Use test content only. WebRTC's encrypted media transport does not make the entire application end-to-end encrypted or guarantee authenticated remote media identity. Do not expose this development server to the public Internet or use it for sensitive conversations without completing the security work in `docs/STATUS.md`.

## Start in VS Code (Windows)

1. Extract the ZIP and open the `linkora` folder in VS Code.
2. Install Python 3.11 or newer (3.13 used during verification). In the VS Code terminal run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_local.py
```

3. Open **http://localhost:8000**. Register two different usernames in separate browsers or a normal and private browser window. Passwords must be at least ten characters. No email, SIM or phone number is required.
4. Account A: Home → Connect device → Generate my code. Account B: Connect device → enter A's code → Send request. A: open the notification icon → Accept. Open the conversation in both clients and send a message.
5. Try the Files and Play buttons. On a supported browser, try Video and approve camera/microphone access. The other client selects Join video. Browser media testing is still pending.

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run_local.py
```

### Connect a phone without mobile data or Internet

- Keep a laptop running Linkora. Connect the laptop and phone to the same Wi-Fi network or hotspot; the router need not have an Internet connection. A hotspot may isolate clients depending on the device.
- Start the server with `python run_local.py --host 0.0.0.0` (use the virtual environment Python). The script displays a likely LAN address, or use the laptop's Wi-Fi IPv4 address from `ipconfig` / network settings.
- Permit TCP port 8000 on the local private-network firewall only. Open `http://LAPTOP-LAN-IP:8000` on each device. Do not forward the router port publicly.
- Chat and file exchange are designed to work via this local server without Internet. Actual physical LAN and Vivo T3 Pro 5G testing are still required.
- **Microphone/camera/screen capture on a phone normally require a trusted HTTPS origin.** `http://localhost` works on the device hosting the browser, but `http://192.168.x.x` is not localhost. Configure a trusted development TLS certificate for the actual host name/IP and install trust only on your own test devices, then run `python run_local.py --host 0.0.0.0 --cert /path/to/cert.pem --key /path/to/key.pem`. Do not disable browser security or certificate validation. Screen capture on mobile browsers may be unsupported; native Android MediaProjection and iOS ReplayKit are future work.
- This is a **local-server** topology, not Bluetooth, Wi-Fi Direct or multihop mesh. Two far-away offline devices cannot communicate live with no physical route. The authorized gateway transport is not implemented yet.

### Docker development deployment

```bash
docker compose up --build
```

Open http://localhost:8000. The `linkora-data` named volume persists the database and file content. Docker was not installed in the build environment, so this configuration was prepared but not executed here. Use a single process because signaling/call presence is currently in memory. A public deployment needs trusted HTTPS, short-lived TURN credentials, a proper persistent database, rate/traffic limiting, encryption design and further tests; see the status report.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q tests/test_core.py
python tests/network_qa.py
python tests/extended_qa.py
```

Browser test: start a fresh server on port 8765 using `python run_local.py --port 8765`, then set `CHROMIUM_PATH` to your local Chromium/Chrome executable and run `python tests/browser_qa.py` from another terminal. On Linux the default path is `/usr/bin/chromium`. Use a fresh test data directory and synthetic browser camera/mic flags in the supplied test. Screenshots are written to `screenshots/` when the test succeeds. Do not mistake synthetic-media test results for physical hardware testing.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `LINKORA_DATA` | `./data` | Persistent database/files directory |
| `LINKORA_MAX_FILE_MB` | `64` | Per-file upload limit in MiB |
| `LINKORA_STUN_URL` | empty | Optional operator-configured STUN server; no external dependency by default |
| `LINKORA_SECURE_COOKIE` | inferred | Set `1` behind correctly configured HTTPS termination |
| `LINKORA_DEV_DOCS` | `0` | Set `1` to expose FastAPI docs at `/api/docs` during development |

## Source layout

- `server.py` — auth, SQLite schema, rooms, meeting approvals, message/file APIs, games, WebSocket signaling and consent.
- `static/` — responsive HTML/CSS/JS interface, SVG brand mark, manifest and service worker.
- `tests/` — API, WebSocket, restart persistence and browser QA scripts.
- `docs/` — original requirements, implementation status, API/protocol, testing report and native roadmap.
- `.github/workflows/ci.yml` — syntax and backend integration checks for GitHub Actions.

The server uses FastAPI/SQLite rather than the recommended Go/PostgreSQL stack to deliver a runnable, locally testable first release with the dependencies available in the build environment. This does not replace the requested production architecture.

This source is maintained at [AMANMISHRA1511/Linkora](https://github.com/AMANMISHRA1511/Linkora). No public application server has been deployed.

Keep the data directory, environment variables, TLS keys, signing credentials and personal content out of Git.
