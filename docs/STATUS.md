# Requirements trace and remaining release work

This file distinguishes code written from verified features. **No production-readiness claim is made.** The exact requested requirements are preserved in REQUIREMENTS.md.

| Specification sections | State in 0.1.0 |
|---|---|
| 1–3 Vision/platform/UI | Responsive web client with original Linkora identity. Native Android/iOS/desktop/TV binaries and physical validation not delivered. |
| 4 Identity/auth | Verified username/password signup, login, logout, unique ID, expiring code + explicit approval. Passkeys, biometrics, recovery, trusted devices, 2FA, offline profile bootstrap and deletion not implemented. |
| 5–8 Network/gateway/mesh | Local-server operation designed; real localhost TCP and WebSocket verified. Browser reconnect, queue and ICE restart implemented but unverified. No native interface selection, Bluetooth, Wi-Fi Direct, authorized WAN gateway or multi-hop mesh. |
| 9 Messaging | Verified text persistence, live events, access checks and idempotency. Basic direct chat and meeting chat. Client queue unverified; advanced receipts, search history, editing, voice messages, backups and E2EE incomplete. |
| 10–11 Calls/performance | WebRTC audio/video and group mesh implementation; signaling verified, actual media and performance unverified. No SFU, TURN, QoS guarantee, codec benchmarks or physical-device certification. Cap of 6 active participants is a protective engineering limit, not measured capacity. |
| 12 Meetings | Verified instant meeting creation, unique invite, host approval and membership. Scheduling, calendar, guest access, breakout rooms, polls and whiteboard unfinished. Room membership capped at 20. |
| 13, 17–18 File transfer | Verified file bytes, SHA-256 and authenticated download; multiple selection/progress client source. Room-wide sharing only; no chunk upload resumption, selected-person file ACL, Download All, folder transfer or native background manager. |
| 14–15 Screen sharing | Browser getDisplayMedia implemented; replaces camera feed, no media audio. External-app capture limited to OS/browser permissions. No mobile native screen capture, protected-media bypass, Instagram feed, credential capture or downloading. Browser screen capture unverified. |
| 16 Recording | Verified consent signaling and consent withdrawal. Browser composite canvas/audio recording source; actual recording and playback unverified. No encrypted recording vault. |
| 19 Remote assistance | Not implemented. Future work starts with owner-approved, visible, view-only screen sharing and temporary sessions; remote control only using supported OS permissions. |
| 20–22 Native TV, desktop, iOS | Not implemented. Responsive browser page is not a native app. |
| 23–24 Games and reactions | Verified transactional tic-tac-toe state and turns. Live reaction signaling in source. Other games and entertainment modules not implemented. |
| 25–29 Walkie-talkie, utilities, safety, AI, storage | Not implemented. No emergency-service guarantee or hidden surveillance. |
| 30 Notifications | Verified live WebSocket events. In-app request counts, notifications and reaction UI in source. No native push, lock-screen or background delivery. |
| 31 Security | Password hashing, HTTP-only session cookies, membership checks, origin checks, rate limits and consent controls implemented; several verified. E2EE, hardened device trust, encrypted files/backups, account deletion, abuse/reporting and security audit pending. |
| 32–33 Admin/monitoring | Basic actual health endpoint and client connection status; full admin and infrastructure dashboard not implemented. |
| 34–36 Architecture/data | FastAPI, SQLite with foreign keys/WAL, indexes and transactions; WebSockets/WebRTC client. Production Go/Postgres/Redis/SFU/Coturn/object storage and native stacks not implemented. Schema is initial idempotent creation, not complete migration history. |
| 37 Automation | Expired codes/sessions cleaned on relevant requests, request expiration. No job worker/webhook delivery yet. |
| 38 Free usage | Open-source local development; hosting, bandwidth, TURN, store publishing and storage costs cannot be guaranteed free. No ads or subscription in code. |
| 39 Satellite | Not implemented, no simulated satellite links. |
| 40 Testing | API and TCP tests plus 12 expanded QA groups passed after a session-revocation fix. Browser execution blocked by environment policy; all physical-device scenarios, load and performance testing pending. |
| 41–42 Repository/deliverables | Source archive, README, API/protocol, tests, CI and Docker configs supplied. GitHub creation/push, public deployment, screenshots, video, APK/AAB/IPA and desktop installers not delivered. |
| 43–44 Phases/non-negotiables | Initial working backend slice only. Do not treat unverified or unimplemented features as production-ready. |

## Release path

1. **Browser and Android core verification:** run included browser QA in a normal developer environment. Test two physical Android phones (including Vivo T3 Pro), the same offline Wi-Fi/hotspot and trusted HTTPS. Verify camera, microphone, screen share, failover, recordings and file integrity.
2. **Security redesign:** adopt a reviewed identity and end-to-end encryption protocol for messages/files, authenticated device keys and verification, encrypted local data, session revocation, abuse prevention, quotas, deletion and audited recovery. Do not deploy plaintext test storage publicly. Rate limits must be distributed in production. Add server-side request body limits, content scanning policies and security tests. Media consent requires trust in participant clients and cannot prohibit external OS recording.
3. **Native Android:** Kotlin/Compose, Room, Android Keystore, MediaProjection and explicit foreground service permissions. Implement actual LAN discovery, Android-compatible local transport and capability negotiation. Implement verified Bluetooth lightweight messaging before considering high-bandwidth media. Then test a permissioned gateway with rate/bandwidth controls, end-to-end encrypted payloads and explicit relay consent.
4. **Production media/backend:** transition to Go/PostgreSQL (or retain FastAPI only with an explicit architecture decision), durable event processing, Redis, short-lived TURN credentials, a real SFU, scoped secure object storage, metrics, API versioning and migrations. Measure participant capacity, latency and reliability rather than promising them.
5. **Native Apple, desktop, and TV:** Swift/SwiftUI/ReplayKit with supported APIs, Tauri desktop with native adapters, and Compose for TV. Account for iOS restrictions, signing and store requirements. Do not claim arbitrary remote control, background relay or Bluetooth interoperability across all platforms.
6. **Advanced experiences:** chunked resumable transfer, screen-plus-camera, approved remote assistance, games, meeting tools, native notifications, accessibility/localization, optional on-device AI and personal storage.
7. **Release:** complete acceptance matrix, physical devices, independent security review, load testing and signed platform packages. Only then publish releases and validated measurements.
