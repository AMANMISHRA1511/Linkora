# Linkora 0.1 API and signaling

Base path: `/api`. JSON requests, same-origin session cookie. `/api/register` and `/api/login` set an opaque HTTP-only cookie; passwords are scrypt-hashed with per-user random salt. Session tokens are stored hashed, expire after 7 days and are deleted at sign-out. HTTPS is mandatory for real use. SQLite stores room content without E2EE in this development release.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Database liveness |
| POST | `/api/register` | `{username,display,password}` |
| POST | `/api/login` | `{username,password}` |
| GET | `/api/me` | Current identity |
| POST | `/api/logout` | Revoke current session |
| GET | `/api/config` | Configured ICE servers and file/call limits |
| POST | `/api/pair/code` | Issue expiring six-digit code |
| POST | `/api/pair/request` | `{code}`; recipient approval required |
| GET | `/api/requests` | Pending requests to current user |
| POST | `/api/requests/{id}/decision` | `{accept:true/false}` |
| POST | `/api/meetings` | `{title}`; return meeting ID and invite |
| POST | `/api/meetings/join` | `{code}`; host approval required |
| POST | `/api/rooms/{id}/code` | Host rotates meeting invitation |
| GET | `/api/rooms` | Member rooms, permitted invite codes, members, latest message |
| GET | `/api/rooms/{id}/messages` | Most recent 250 messages in chronological order |
| POST | `/api/rooms/{id}/messages` | `{body,client_id}`; sender/client_id is unique |
| POST | `/api/rooms/{id}/files` | Multipart `file`; room-only access |
| GET | `/api/files/{id}` | Authorized attachment; SHA-256 response header |
| GET | `/api/rooms/{id}/game` | Tic-tac-toe state |
| POST | `/api/rooms/{id}/game` | Start/rematch two-player game |
| POST | `/api/rooms/{id}/game/move` | `{cell:0..8}`; transactional turn validation |

## WebSocket `/ws`

The socket requires a valid session and a matching Origin if supplied. Events are JSON objects; identifiers are opaque UUID strings. Example:

```json
{"type":"call_join","room_id":"ROOM_UUID"}
```

Client events: `ping`, `call_status`, `call_join`, `call_leave`, `signal` (room_id, to, signal), `reaction` (emoji), `recording_request`, `recording_decision` (to, accept), `recording_stop`. Signal forwarding requires sender and target to be active approved members. The backend supplies authenticated sender identity, not a caller-provided identity.

Server events: `ready`, `ping`, `pong`, `request`, `request_decision`, `rooms_changed`, `message`, `call_presence`, `signal`, `reaction`, `game`, `recording_request`, `recording_allowed`, `recording_stop`, `error`.

Media goes via browser RTCPeerConnection. Lexicographically lower peer ID initiates the offer; remote answers and ICE candidates traverse the authenticated WebSocket. No remote route means no media. STUN is optional and TURN/SFU are not configured in this release. Server process-local active call state is not a production clustering solution.

Recording authorization is scoped to the currently active room members, stops when any member changes, and can be revoked. The browser must receive authorization before starting local recording. This is a consent workflow, not a technical guarantee against third-party or OS screen recording.

## v0.4 service endpoints

All except `POST /api/recover` require an authenticated account; admin endpoints additionally require operator-granted membership. Times are integer Unix seconds. See V0.4_RELEASE.md for permission and behavior limits.

- `GET /api/notifications`, `POST /api/notifications/read`, `POST /api/notifications/{id}/read`; `GET/PUT /api/notification-preferences` (`muted`).
- `POST /api/rooms/{room}/scheduled-messages` (`body`, `at`), `GET /api/scheduled-messages`, `DELETE /api/scheduled-messages/{id}`.
- `GET/POST /api/reminders` (`title`, `at`), `DELETE /api/reminders/{id}`.
- `GET /api/rooms/{room}/search?q=...`, `GET /api/bookmarks`, `PUT/DELETE /api/bookmarks/{message}`.
- `POST /api/security/recovery-code` (`password`), `POST /api/recover` (`username`, `code`, `password`).
- `GET/POST /api/trusted-contacts` (`user_id`), `DELETE /api/trusted-contacts/{user_id}`.
- `GET/POST /api/safety/events` (`kind`: checkin or sos; `note`), `POST /api/safety/events/{id}/ack`.
- `GET/POST /api/reports` (`category`: support, abuse or security; `detail`).
- `GET /api/admin/access`, `GET /api/admin/metrics`, `GET /api/admin/accounts?offset=0`, `PUT /api/admin/accounts/{id}/suspension` (`suspended`), `GET /api/admin/reports`, `PUT /api/admin/reports/{id}` (`status`: open or resolved), `GET /api/admin/audit`. Role assignment is local operator CLI only.


## v0.8 additions

All endpoints except login require the existing authenticated session. Same-origin restrictions apply.

- `POST /api/login` optionally accepts `otp` (six-digit string); required once TOTP is enabled.
- `GET /api/security/totp` returns `{enabled}` only.
- `POST /api/security/totp/begin` with `{password}` returns manual setup key and URI; expires after ten minutes.
- `POST /api/security/totp/confirm` with `{password,otp}` enables the factor and returns a one-time recovery code.
- `POST /api/security/totp/disable` with `{password,otp}` disables it and revokes other sessions and the old recovery code. Password-change and recovery-code rotation requests also accept an `otp` when enabled. Recovery consumes the emergency recovery code and resets the factor.
- `GET /api/rooms/{r}/messages?before=<message ID>&limit=100`: chronological array, cursor restricted to the same authorized room.
- `GET /api/cast`: `{cast: null}` or the calling device's session snapshot.
- `POST /api/cast/receiver`: create receiver invitation.
- `POST /api/cast/connect` with `{code,room,file_id}`: same-account sender requests casting a supported shared video.
- `POST /api/cast/{id}/accept`: receiver approves.
- `PUT /api/cast/{id}/playback` with `{version,position,playing}`: only the approved sender changes playback intent; stale versions rejected.
- `DELETE /api/cast/{id}`: either paired session ends it.

Secrets, session token digests and other-device codes are not returned through cast snapshots. Video uses the existing room-authorized streaming endpoint.
