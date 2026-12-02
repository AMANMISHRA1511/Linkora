# Linkora execution checklist

Last updated: 2026-12-03. Source baseline: v0.8.0. The requirement-by-requirement 44-section matrix is [COVERAGE_V08.md](COVERAGE_V08.md); statuses here track acceptance work. A passing API test does not establish that device media, security, or release acceptance passed.

| Item | Status | Evidence or next gate |
|---|---|---|
| Extract and inspect existing ZIP and all 44 master-prompt sections | Completed | Archive integrity checked; source and `REQUIREMENTS.md` inspected; prior 44-row audit retained. |
| Reproduce core backend transport | Completed | Fresh `network_qa.py` and `extended_qa.py`: pass, including persistent HTTP, WebSocket, and concurrent transfers. |
| Docker image startup | Fixed, CI verification pending | Dockerfile now copies `auth2fa.py` and `casting.py`; `tests/container_smoke.sh` builds and checks HTTP health in GitHub Actions. Docker is absent locally. |
| Current FastAPI startup compatibility | Fixed, CI verification pending | Router event-handler registration runs with local FastAPI 0.141.1; deployed image pins 0.128.2. |
| Full v0.8 regression | Pending | This workspace lacks pytest; rerun with dependencies in CI and inspect workflow logs. |
| Public source repository | Completed | `AMANMISHRA1511/Linkora`, main at initial imported source commit; no secrets or data files added. |
| Native Android APK and AAB | Pending | Existing Java radio client is partial; requires full account/media app, SDK build, installation and physical QA. |
| Android TV APK and casting | Pending | Source and backend receiver protocol exist; no TV build or casting protocol/hardware verification. |
| iOS and desktop installers | Pending | Partial source only; Xcode provisioning and target device verification needed. |
| Real WebRTC audio/video, TURN and SFU | Pending | Signaling and fixture logic tested; actual media and public TURN/SFU unverified. |
| Bluetooth, Wi-Fi Direct, mesh and gateway media | Pending | JVM/transport tests do not establish radio functionality or video relay. |
| FCM/APNs native notifications | Pending | Only page-connected browser alert source; locked-device tests pending. |
| Default audited E2EE, recovery and multi-device security | Pending | Optional crypto primitives and TOTP tests exist; default E2EE and independent audit missing. |
| Go/PostgreSQL/Redis migration and durable object storage | Pending | FastAPI and SQLite still back this version. Do not run public production on ephemeral data. |
| Model inference, provider playback and device casting | Pending | Prior AI/provider tests used fixtures; run real inference/playback and device checks. |
| Netlify and Render production deployment | Blocked on production architecture | A static frontend on a separate origin will fail current same-origin cookie/API model. A Render free filesystem will not preserve SQLite reliably; complete persistence, security and media infrastructure first. |
| Production release | Blocked | All acceptance criteria in the user request, especially actual devices/media, security, persistence and native packages, must pass. |

## Next execution order

1. Inspect GitHub Actions for the imported source; repair failures and verify container startup.
2. Implement persistent production database and storage with migrations, then run concurrent and restart tests.
3. Build the integrated Android client and TV receiver; verify installation and real devices.
4. Deploy media relay and perform actual multi-user A/V, offline and gateway tests.
5. Enable public services only after authentication, encryption, privacy and persistence gates pass.
