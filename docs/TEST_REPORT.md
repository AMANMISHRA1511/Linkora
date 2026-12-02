# Linkora v0.1.0 - repeat QA and security patch

Testing used isolated disposable SQLite databases and localhost TCP connections. No personal accounts or user data were used. No production deployment or physical-device testing was performed.

## Final results after repair

- Python compilation (`server.py`, `run_local.py`) and JavaScript syntax checks (`app.js`, `sw.js`): PASS.
- Original pytest suite: 3 passed.
- Live HTTP/WebSocket network integration, including restart persistence: PASS.
- Expanded QA: **12 passed, 0 failed**. These are test groups, not a count of individual assertions.

```text
PASS: HTTP startup, static assets, security headers and anonymous room denial
PASS: Eight accounts, unique IDs, input validation, duplicate rejection and password hashing
PASS: Pairing rotation, expiry, duplicate request and concurrent approval protection
PASS: Private chat/file authorization, CSRF and unauthenticated/outsider WebSocket denial
PASS: 30 concurrent message submissions: deduplication and persistence
PASS: Four concurrent 1 MiB file transfers, SHA-256, filename safety and configured size limit
PASS: Meeting rejection, rotated invite, eight-member approval and host-only code
PASS: Game turn validation, invalid cell, win, post-win rejection and rematch
PASS: Six call participants, seventh denied, signaling, reaction, consent decline/all-approve/leave
PASS: Immediate revocation of private WebSocket delivery after logout
PASS: Independent device sessions and expired-session outbound revocation
PASS: Repeated incorrect password rate limiting

SUMMARY: 12 passed, 0 failed.
```

## Defect reproduced and fixed

Before the repair, expanded QA found that a logged-out WebSocket could continue receiving messages until periodic session revalidation. The server now revokes that session's active WebSockets during logout and checks authentication before outbound delivery. The regression test passed. An additional test confirmed that a separate valid session continues receiving messages and an expired session is disconnected before another private message is delivered. This does not constitute a complete security audit.

## Reproduction

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q tests/test_core.py
python tests/network_qa.py
python tests/extended_qa.py
```

The expanded suite is included in the CI configuration. CI itself was not executed on GitHub. The concurrent request checks are small correctness tests, not a scalability benchmark. Six participants is an enforced signaling limit, not a proven video-call capacity. Code expiry was tested by changing expiry timestamps in the disposable test database. The upload-limit test used a 2 MiB configuration rather than the normal 64 MiB default.

## Attempted but blocked

The Playwright Chromium test (`tests/browser_qa.py`) could not navigate to `http://127.0.0.1:8765/`. Browser returned `net::ERR_BLOCKED_BY_ADMINISTRATOR` before the app loaded. The HTTP server was healthy via curl. No browser interaction assertions, screenshots, video call/media exchange, recording downloads or actual UI verification passed in this environment. The test file is included for execution in a permitted development environment.

## Not tested / no claims

- Physical Android (including Vivo T3 Pro), iOS, TV, or desktop platform builds.
- Offline physical LAN, hotspot, Bluetooth, Wi-Fi Direct, gateway, handoff, real media latency/jitter, reconnection, group-call performance or battery.
- Screen capture/Instagram, browser MediaRecorder, offline queue, installation as a PWA or browser-specific accessibility/compatibility.
- Docker runtime (Docker not present), GitHub Actions (workflow prepared, not run), public deployment, signed APKs or store submission.
- Security penetration test or production readiness. Passwords are hashed but private message/file content is not end-to-end encrypted.

No performance numbers or device certification are fabricated. Use only test data until the remaining security work is complete.
