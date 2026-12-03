# Linkora execution checklist

## Current v0.14 acceptance (2026-12-03)

The 44-section master requirement audit is in [COVERAGE_V08.md](COVERAGE_V08.md). It records the original baseline; the live release status below takes precedence for the Flutter client. Concept images are design references, not evidence of implemented features or actual people/devices.

| Requirement | Status | Evidence / next gate |
|---|---|---|
| Internet messaging without a six-digit code | Implemented in source, automated API test passed locally | Exact username sends a pending request; recipient approval creates chat access. Run GitHub CI and deployed two-account acceptance. |
| Login and registration design | Automated checks passed | Branded dark screen, main server field moved to optional settings. Flutter widget tests, Android and iOS simulator builds passed for v0.13; physical usability still pending. |
| Home navigation and styling | v0.14 source pushed; CI pending | Dark navy branded home; quick actions route to real Chats, Calls, Meetings and Media, with file/game actions explicitly routed through existing chats. Empty activity stays empty. |
| Internet audio/video | WebRTC UI and signaling source | STUN configured; no TURN, independent-device stream or locked-screen call test. Do not claim a working call. |
| Incoming call flow | v0.14 source under CI | WebSocket ring invite, foreground answer/decline dialog and decline signal for approved rooms; local server socket test passed. Background/locked-screen push and actual media unverified. |
| Android screen sharing | Consent flow and foreground service source | Android build previously passed; physical projection in a two-phone call unverified. |
| Remote assistance | View-only entry | Remote touch and keyboard not implemented; owner must authorize screen capture. |
| Music/video API | PeerTube live search and real video bytes verified; Jamendo requires user's registered client ID | Actual app playback and music stream still unverified. Unofficial JioSaavn endpoints prohibited; official links only. |
| No-SIM access | Internet over Wi-Fi requires no SIM | No native offline peer path in Flutter. Wi-Fi without internet, Bluetooth/Wi-Fi Direct, mesh/gateway media pending physical implementation. |
| Backend persistence | Preview Render backend deployed, ephemeral SQLite | Production PostgreSQL/object storage migration and restart persistence missing. |
| v0.13 Android/iOS and emulator | Development preview passed | Flutter builds run 47106757342 and Android 35 emulator run 47109184008; release v0.13.0-preview.1. |
| v0.14 Android/iOS builds | Pending CI run | Flutter workflow on commit a5b4307a9ac7704781b5a9f2dda919490dcd205d. |
| Production/Uptodown | Blocked | Physical calls, offline routes, secure persistence, notifications, signing and release acceptance missing. |


Last updated: 2026-12-03. Source baseline: v0.8.0. The requirement-by-requirement 44-section matrix is [COVERAGE_V08.md](COVERAGE_V08.md); statuses here track acceptance work. A passing API test does not establish that device media, security, or release acceptance passed.

| Item | Status | Evidence or next gate |
|---|---|---|
| Extract and inspect existing ZIP and all 44 master-prompt sections | Completed | Archive integrity checked; source and `REQUIREMENTS.md` inspected; prior 44-row audit retained. |
| Reproduce core backend transport | Completed | Fresh `network_qa.py` and `extended_qa.py`: pass, including persistent HTTP, WebSocket, and concurrent transfers. |
| Docker image startup | Completed for CI | Dockerfile copies `auth2fa.py` and `casting.py`; GitHub Actions run `46943484180` built the image and checked live HTTP health. |
| Current FastAPI startup compatibility | Completed for tested versions | Router event-handler registration runs with local FastAPI 0.141.1; CI image pins 0.128.2. |
| Full v0.8 regression | Completed for automated suite | GitHub Actions run `46943484180` passed the backend, WebSocket, transport, static, cast and container checks. Physical/device tests remain separate. |
| Public source repository | Completed | `AMANMISHRA1511/Linkora`, main at initial imported source commit; no secrets or data files added. |
| Native Android APK and AAB | Debug packages built; full client pending | GitHub Actions run `46944017306` uploaded version 0.8.0 debug phone APK/AAB. Existing Java radio client is partial; installation and physical QA pending. |
| Flutter Android and iOS client | v0.9.1 Android debug built; iOS simulator blocked by runner capacity | New icon added and extracted from Android APK. Flutter analysis and debug APK passed in Actions runs `46959467071` and `46965263385`; the latest build pre-fills the verified Render preview origin and has no seeded user data. Android emulator install/launch passed separately; physical installation and iOS build remain unverified. Production signing pending. |
| Android emulator installation and launch | Completed for smoke scope | GitHub Actions runs `46962424773` and `46966583238` passed on Android 35 emulator: APK installed, launch intent dispatched, process alive after 10 seconds, UI hierarchy captured, and no app process crash found in logcat. This does not exercise login or native media. |
| Android TV APK and casting | Debug package built; protocol pending | Run `46944017306` uploaded a debug TV APK. No Google Cast/mirroring or physical TV verification. |
| iOS and desktop installers | Pending | Partial source only; Xcode provisioning and target device verification needed. |
| Real WebRTC audio/video, TURN and SFU | Pending | Signaling and fixture logic tested; actual media and public TURN/SFU unverified. |
| Bluetooth, Wi-Fi Direct, mesh and gateway media | Pending | JVM/transport tests do not establish radio functionality or video relay. |
| FCM/APNs native notifications | Pending | Only page-connected browser alert source; locked-device tests pending. |
| Default audited E2EE, recovery and multi-device security | Pending | Optional crypto primitives and TOTP tests exist; default E2EE and independent audit missing. |
| Go/PostgreSQL/Redis migration and durable object storage | Pending | FastAPI and SQLite still back this version. Do not run public production on ephemeral data. |
| Model inference, provider playback and device casting | Pending | Prior AI/provider tests used fixtures; run real inference/playback and device checks. |
| Render preview backend | Live; functional preview tests passed | `https://linkora-preview-api.onrender.com/api/health` returned 200. Fresh deployed tests on 2026-12-03 passed registration/session, pairing approval, message round trip, WebSocket ping and push, meeting join approval, file upload/download SHA-256, and logout revocation. The free instance uses ephemeral SQLite; data can disappear on restart and this is not production. |
| Netlify and Render production deployment | Blocked on production architecture | A static frontend on a separate origin will fail current same-origin cookie/API model. A Render free filesystem will not preserve SQLite reliably; complete persistence, security and media infrastructure first. |
| Uptodown publication | Pending | Signed release APK, persistent backend storage, physical installation and core feature acceptance are missing. Console access verified; do not submit the debug package as a full release. |
| Production release | Blocked | All acceptance criteria in the user request, especially actual devices/media, security, persistence and native packages, must pass. |

## Next execution order

1. Implement persistent production database and storage with migrations, then run concurrent and restart tests.
2. Build the integrated Android client and TV receiver; verify installation and real devices.
3. Deploy media relay and perform actual multi-user A/V, offline and gateway tests.
4. Enable public services only after authentication, encryption, privacy and persistence gates pass.
