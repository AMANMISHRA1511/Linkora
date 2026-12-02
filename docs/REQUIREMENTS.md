# MASTER DEVELOPMENT PROMPT — LINKORA

## 1. Project vision

Act as a senior software architect, full-stack developer, Android engineer, iOS engineer, desktop application developer, networking engineer, UI/UX designer, cybersecurity engineer, DevOps engineer and quality assurance engineer.

Build a production-ready, cross-platform personal communication and device-sharing super application named Linkora.

Tagline: Connect Beyond Boundaries.

The application must combine:

- Online and offline messaging.
- Audio and video calling.
- Group calls and meetings.
- Long-distance communication through authorized gateway devices.
- Local mesh networking.
- Universal file sharing and downloading.
- Screen sharing and screen mirroring.
- Secure remote device assistance.
- Audio, video and meeting recording.
- Multiplayer gaming during calls.
- Watching Instagram Reels and other supported media together through screen sharing.
- Live emojis, stickers and reactions.
- Cross-device utilities.
- Personal AI assistance.
- Real-time notifications.
- Automatic network switching and recovery.

Build actual working functionality, not a demonstration application.

This application is for individuals, friends, families, students and the general public. Do not include ERP, CRM, employee management, corporate workspaces or business management modules.

## 2. Supported platforms

Build compatible applications for:

- Android smartphones.
- Android tablets.
- iPhone.
- iPad.
- Windows.
- macOS.
- Linux.
- Android TV.
- Google TV.
- Web browsers.

Use a shared communication protocol, identity system and compatible encryption architecture.

Support communication between different operating systems wherever their hardware and operating-system permissions allow.

Do not require a SIM card or mobile number for registration.

## 3. Original premium UI/UX

Create a completely original visual identity.

The interface must look like a professionally designed consumer application rather than a generic AI-generated template.

Design requirements:

- Premium colorful visual identity.
- Elegant typography.
- Original logo and icons.
- Light and dark modes.
- Responsive layouts.
- Smooth micro-interactions.
- Accessible color contrast.
- Minimal unnecessary animations.
- Clean navigation.
- Customizable themes.
- Adaptive mobile, desktop, tablet and TV layouts.
- Large-screen split-view support.
- Floating video windows.
- Picture-in-picture mode.
- Full-screen media viewing.
- Real-time connection indicators.

Use a refined combination of deep navy, violet, electric blue, teal and clean white surfaces.

Keep the primary navigation simple:

- Home.
- Chats.
- Calls.
- Meetings.
- Tools.
- Profile.

Place advanced functionality inside contextual menus and the Tools section.

Do not overcrowd the main interface.

## 4. Registration and authentication

Implement:

- Username registration.
- Unique permanent Linkora ID.
- Optional email registration.
- Optional mobile number registration.
- Password authentication.
- Passkeys.
- Biometric authentication.
- Two-factor authentication.
- Forgot password.
- Account recovery.
- Trusted device management.
- Offline local profiles.
- Secure device registration.
- Account deletion.
- Multi-device synchronization.
- Guest meeting access.

Generate collision-resistant unique user IDs and device IDs.

Use temporary six-digit connection codes and QR codes for convenient pairing.

Short connection codes must not serve as the sole cryptographic authentication mechanism.

Implement code expiration, rate limiting, identity verification and explicit connection approval.

## 5. Universal networking engine

Build a hybrid networking engine supporting:

- Wi-Fi internet.
- Mobile data through SIM cards.
- 4G and 5G.
- Local Wi-Fi without internet.
- Mobile hotspot without internet.
- Wi-Fi Direct where supported.
- Bluetooth Classic where supported.
- Bluetooth Low Energy.
- Ethernet.
- Local area networks.
- Peer-to-peer networking.
- Authorized gateway networking.
- Multi-hop mesh networking.
- Private networks.

Allow multiple simultaneous network interfaces where supported.

Automatically discover available communication routes.

Choose routes based on:

- Latency.
- Bandwidth.
- Packet loss.
- Connection stability.
- Battery usage.
- Data consumption.
- User preferences.
- Device capabilities.

Use local peer-to-peer connections whenever practical.

Do not require internet for nearby communication when a compatible local network is available.

## 6. Long-distance offline-user gateway

Implement an authorized internet gateway system.

Example:

Person A is in Mumbai and has internet.

Person B is in Delhi and has internet.

Person C is near Person B in Delhi but does not have internet or a SIM card.

Person C connects to Person B through local Wi-Fi, hotspot or supported Bluetooth transport using a unique code.

Person B acts as an authorized gateway.

Person A and Person C can communicate through Person B's available network connection.

Support:

- Audio calls.
- Video calls where bandwidth permits.
- Messages.
- File sharing.
- Meetings.
- Screen sharing.
- Multiplayer games.
- Live notifications.
- Remote assistance where supported.

Allow Person B to leave the conversation while their device continues operating as an authorized relay.

Support multiple offline users connected to a gateway.

Support two remote offline users communicating through separate internet-connected gateways.

Implement gateway discovery, route registration, gateway replacement, data limits, bandwidth allocation, connection approval and gateway disconnection controls.

Relay devices must not be able to decrypt private conversations intended exclusively for other users.

If no usable route exists, queue supported messages and transfers until connectivity returns.

Do not claim that long-distance live communication is possible without any physical communication path.

## 7. Automatic network switching

Maintain active sessions while switching between available authorized connections.

Support:

- Wi-Fi to mobile data.
- Mobile data to Wi-Fi.
- Wi-Fi to local gateway.
- Gateway to another gateway.
- Wi-Fi Direct to supported Bluetooth transport.
- Local network to internet.
- Internet to local network.

Implement:

- Network path monitoring.
- WebRTC ICE restart.
- Session recovery.
- Connection migration where supported.
- Automatic reconnection.
- Packet deduplication.
- Sequence tracking.
- Adaptive bitrate.
- Audio-only fallback.
- Video restoration.
- Transfer resumption.

Preserve call IDs, meeting IDs, game state and file transfer progress.

Do not require users to enter connection codes again for an already authenticated session.

If every network route disappears, show an accurate reconnecting status.

## 8. Multi-hop offline mesh networking

Allow consenting devices to forward supported messages and files through nearby devices.

Implement:

- Peer discovery.
- Route discovery.
- Route expiration.
- Hop limits.
- Loop prevention.
- Message deduplication.
- Store-and-forward messaging.
- Encrypted relaying.
- Delivery acknowledgments.
- Battery optimization.
- Relay permission controls.

Support live audio or video over mesh routes only after verifying sufficient bandwidth and latency.

Do not promise unlimited mesh distance or guaranteed delivery.

## 9. Messaging system

Implement:

- Private chats.
- Group chats.
- Text messages.
- Voice messages.
- Video messages.
- Images.
- Documents.
- Large files.
- Emojis.
- GIFs.
- Custom stickers.
- Animated reactions.
- Replies.
- Forwarding.
- Message editing.
- Message deletion.
- Message recall.
- Disappearing messages.
- Scheduled messages.
- Pinned messages.
- Starred messages.
- Chat search.
- Archived chats.
- Muted chats.
- Unread counters.
- Typing indicators.
- Delivery receipts.
- Read receipts.
- Offline message queues.
- Multi-device synchronization.
- Encrypted backups.

Clearly distinguish queued, sent, delivered, failed and read messages.

## 10. Audio and video calling

Implement:

- One-to-one audio calls.
- One-to-one video calls.
- Group audio calls.
- Group video calls.
- Nearby offline calls.
- Hybrid online-offline calls.
- Third-person joining.
- Participant invitations.
- Call transfer.
- Call forwarding.
- Call waiting.
- Call holding.
- Call history.
- Missed-call alerts.
- Voicemail.
- Bluetooth headset support.
- Speaker selection.
- Camera switching.
- Camera zoom.
- Individual participant volume.
- Background blur.
- Virtual backgrounds.
- Camera filters.
- Voice effects.
- Picture-in-picture.
- Background calling.
- Active speaker detection.

Support 360p, 480p, 720p and 1080p video where hardware and bandwidth permit.

Use adaptive video quality rather than allowing unnecessary call interruptions.

## 11. Ultra-low-latency performance

Optimize communication for maximum practical speed and minimum buffering.

Implement:

- WebRTC media transport.
- Opus audio codec.
- Hardware-accelerated video encoding.
- Hardware-accelerated video decoding.
- Adaptive bitrate.
- Dynamic frame rate.
- Congestion control.
- Packet loss concealment.
- Adaptive jitter buffers.
- Forward error correction where appropriate.
- Echo cancellation.
- Noise suppression.
- Automatic gain control.
- Voice activity detection.
- Intelligent bandwidth allocation.
- Low-data mode.
- Battery-saving mode.
- Thermal management.

Prioritize network traffic in this order:

1. Connection and security control messages.
2. Live audio.
3. Essential meeting and game synchronization.
4. Live video.
5. Screen sharing and shared media.
6. Background downloads and file transfers.

Adjust priorities according to the active user experience.

Target one-way audio latency below 150 milliseconds under suitable network conditions.

Target fast session recovery when an alternate route is available.

Do not guarantee zero buffering, zero latency or uninterrupted calls under every network condition.

## 12. Live meetings

Implement:

- Instant meetings.
- Scheduled meetings.
- Recurring meetings.
- Personal meeting rooms.
- Unique meeting IDs.
- Meeting passwords.
- Invitation links.
- QR joining.
- Guest joining.
- Meeting reminders.
- Personal calendar integration.
- Waiting rooms.
- Host and co-host permissions.
- Meeting locking.
- Participant management.
- Gallery view.
- Speaker view.
- Raise hand.
- Live reactions.
- Private and group chat.
- Live polls.
- Questions and answers.
- Breakout rooms.
- Collaborative whiteboard.
- Screen annotations.
- Presentation mode.
- Meeting history.
- Participant lists.
- Optional meeting summaries.

Allow users to join meetings through available online, local or authorized gateway connections.

Avoid artificial meeting-duration restrictions.

Determine actual stable participant capacity through load testing.

## 13. File sharing and downloading inside live meetings

Allow users to share and download files without leaving an active meeting or call.

Support:

- PDF files.
- Word documents.
- Excel spreadsheets.
- PowerPoint presentations.
- Images.
- Videos.
- Audio files.
- ZIP archives.
- APK files.
- Source code files.
- Multiple files.
- Large files.
- Folders.

Implement a dedicated in-call file panel.

Provide:

- Share with everyone.
- Share with selected participants.
- Individual downloads.
- Download All.
- File previews.
- Transfer progress.
- Download speed.
- Estimated remaining time.
- Pause.
- Resume.
- Cancel.
- Retry.
- Save to device.
- Save to authorized personal storage.
- Forward files.
- File access permissions.
- File integrity verification.

Keep audio and video conversations active while transfers run in the background.

Throttle or pause transfers when required to protect live communication quality.

Resume interrupted transfers automatically.

## 14. Instagram Reels and external applications through screen sharing

IMPORTANT: Do not build a separate public reels platform, social-media feed or Instagram clone.

Implement shared entertainment through live screen sharing.

Required user flow:

1. Start a private or group Linkora video call.
2. Select Share Screen.
3. Approve operating-system screen capture.
4. Open Instagram or another supported application.
5. Scroll through Instagram Reels normally.
6. Broadcast the shared screen to all participants.
7. Keep participants' cameras and microphones active.
8. Allow everyone to watch the same shared reel.
9. Allow everyone to talk and send emojis while watching.
10. Continue scrolling without disconnecting the call.

Support screen sharing of:

- Instagram Reels.
- YouTube videos and Shorts.
- Facebook videos.
- Browser content.
- Photos.
- Locally stored videos.
- Games.
- Presentations.
- Other applications where capture is permitted.

Implement:

- Shared screen as the primary display.
- Floating participant video windows.
- Resizable participant tiles.
- Full-screen shared content.
- Picture-in-picture.
- Landscape mode.
- Shared media audio where permitted.
- Separate conversation and media volume controls.
- Audio ducking.
- Live emojis.
- Animated reactions.
- Shared screen annotations.
- Presenter switching.
- Pause screen sharing.
- Stop screen sharing.
- Cast shared content to TV.

All participants should see the presenter's shared content, including scrolling and playback changes, subject to network delay.

Only the active presenter controls the external application unless another participant becomes the presenter or receives explicitly authorized remote-control access where supported.

Do not scrape Instagram, require Instagram credentials, bypass DRM, capture protected content or implement unauthorized video downloading.

Use Android MediaProjection, iOS ReplayKit and supported desktop or browser screen-capture APIs.

Respect external platform restrictions on screen capture and internal audio.

## 15. Screen sharing and presentation

Support:

- Full-screen sharing.
- Individual application sharing.
- Desktop window sharing.
- Browser tab sharing.
- Multi-monitor sharing.
- Mobile screen sharing.
- Screen orientation changes.
- Screen annotation.
- Remote pointer.
- Collaborative whiteboard.
- PDF presentations.
- Slide presentations.
- Presentation remote control.
- Screen-sharing recording with consent.
- Screen sharing during audio and video calls.
- Offline screen sharing through local networks.

Always require appropriate operating-system permissions.

## 16. Audio, video and screen recording

Implement recording for:

- Audio calls.
- Video calls.
- Group calls.
- Meetings.
- Screen-sharing sessions.
- Gameplay.
- Remote assistance sessions.

Provide:

- Start recording.
- Pause recording.
- Resume recording.
- Stop recording.
- Recording timer.
- Visible recording indicator.
- Participant notification and consent.
- Local encrypted storage.
- Playback.
- Rename.
- Search.
- Delete.
- Export.
- Authorized sharing.
- Optional backup.

Use application-owned media streams and supported capture APIs.

Do not enable hidden recording or bypass operating-system protections.

## 17. Universal file-sharing engine

Build fast cross-platform file sharing.

Support:

- Android to Android.
- Android to iPhone.
- iPhone to iPhone.
- Phone to laptop.
- Laptop to phone.
- Laptop to laptop.
- Phone to Android TV.
- Laptop to Android TV.
- Tablet to supported devices.

Implement:

- QR sharing.
- Temporary code sharing.
- Secure download links.
- Password-protected links.
- Expiring links.
- Nearby sharing.
- Local Wi-Fi sharing.
- Hotspot sharing.
- Bluetooth sharing where supported.
- Internet sharing.
- Gateway sharing.
- Drag-and-drop.
- Folder sharing.
- Concurrent transfers.
- Chunk-based transfers.
- SHA-256 verification.
- Duplicate detection.
- Transfer resumption.
- File acceptance controls.
- Encrypted transfers.

Avoid arbitrary file-size limits while respecting device storage, operating-system and network constraints.

## 18. Advanced download manager

Implement:

- Background downloads where permitted.
- Multiple concurrent downloads.
- Download All.
- Pause and resume.
- Automatic retry.
- Download scheduling.
- Bandwidth limits.
- Transfer speed monitoring.
- Remaining time estimation.
- Download history.
- File previews.
- Storage location selection.
- Insufficient storage detection.
- Download notifications.
- Duplicate-file prevention.
- Automatic recovery after network switching.

Support file downloads during active calls, meetings, screen sharing and gaming.

## 19. Secure remote device assistance

Implement temporary code-based remote assistance.

Support:

- Phone-to-phone assistance.
- Phone-to-laptop assistance.
- Laptop-to-phone assistance.
- Laptop-to-laptop assistance.
- Supported TV assistance.

Provide:

- View-only screen access.
- Remote touch control where permitted.
- Remote keyboard and mouse control where permitted.
- Authorized file transfers.
- Voice assistance.
- Video assistance.
- Remote pointer.
- Screen annotations.
- Temporary access codes.
- QR pairing.
- Explicit device-owner approval.
- Session expiration.
- Visible access indicator.
- Emergency stop button.
- Permission revocation.
- Session history.
- Encrypted communication.

Do not implement hidden remote access, covert monitoring, password capture or unauthorized background control.

Respect Android, iOS, desktop and application-store security policies.

## 20. Android TV and Google TV

Build a dedicated TV application.

Support:

- QR and code pairing.
- Phone-to-TV casting.
- Laptop-to-TV casting.
- Screen mirroring.
- Photos.
- Video playback.
- Audio streaming.
- Live meeting display.
- Shared screen viewing.
- Instagram Reels viewing through an authorized shared screen.
- Multiplayer game display.
- Smartphone controller mode.
- File receiving.
- Local offline media streaming.
- Presentation mode.
- External camera and microphone support where compatible.
- Smartphone companion camera and microphone.

Use TV remote-friendly navigation.

Do not assume every television supports cameras, microphones, Bluetooth data transport or Wi-Fi Direct.

## 21. Laptop and desktop applications

Build native or hybrid desktop applications for Windows, macOS and Linux.

Support:

- Messaging.
- Audio and video calls.
- Meetings.
- Screen sharing.
- Remote desktop assistance.
- Multiple monitors.
- Keyboard and mouse controls.
- File and folder sharing.
- Drag-and-drop downloads.
- Clipboard synchronization.
- Local network discovery.
- Gateway mode.
- Screen recording.
- Desktop notifications.
- Background operation.
- System tray integration.
- Device management.

Use native modules where required for networking, screen capture and remote assistance.

## 22. iOS and iPadOS

Build native iPhone and iPad applications.

Use:

- Swift.
- SwiftUI.
- WebRTC.
- AVFoundation.
- CallKit.
- ReplayKit.
- Network.framework.
- CoreBluetooth.
- Bonjour.
- MultipeerConnectivity for supported Apple-device sessions.
- Keychain.
- CryptoKit.
- APNs.

Prioritize local Wi-Fi and hotspot communication for cross-platform offline connectivity.

Respect iOS background execution, screen sharing, Bluetooth and remote-control limitations.

Do not assume Android Wi-Fi Direct or Bluetooth functionality is directly available on iOS.

## 23. Multiplayer games during calls

Create Linkora Play.

Allow users to play games without leaving audio calls, video calls or meetings.

Include original implementations of:

- Ludo.
- Chess.
- Carrom.
- Tic-tac-toe.
- Snakes and Ladders.
- Sudoku challenges.
- Memory games.
- Word guessing.
- Drawing and guessing.
- Quizzes.
- Puzzles.
- Rock-paper-scissors.
- Truth or dare.
- Original card games.
- Lightweight racing games.

Implement:

- Private game rooms.
- Game joining codes.
- Invitations.
- Online multiplayer.
- Offline multiplayer.
- Real-time game synchronization.
- Turn-based gameplay.
- Scores.
- Achievements.
- Rematches.
- Spectator mode.
- Automatic reconnection.
- Game state recovery.
- TV game display.
- Phone controller mode.

Keep cameras and microphones available during gameplay.

Allow emojis, messages and file transfers during games.

Do not include real-money gambling, mandatory purchases or paid virtual gifts.

## 24. Live emojis and entertainment

Implement:

- Animated emojis.
- Floating reactions.
- Custom stickers.
- GIF sharing.
- Confetti.
- Birthday celebrations.
- Free virtual gifts.
- AR camera effects.
- Face filters.
- Voice effects.
- Collaborative drawing.
- Watch-together sessions.
- Synchronized local video playback.
- Music listening sessions.
- Shared playlists.
- Karaoke where media rights permit.

Allow participants to react while watching a shared Instagram screen, playing games or attending meetings.

Do not create a separate public social-media feed.

## 25. Walkie-talkie and offline voice rooms

Implement:

- Push-to-talk communication.
- Private voice channels.
- Group voice rooms.
- Local offline voice channels.
- Authorized gateway voice channels.
- Channel joining codes.
- Speaker indicators.
- Microphone permissions.
- Low-bandwidth voice mode.
- Background audio where supported.

## 26. Cross-device utilities

Implement compatible utilities including:

- Phone as wireless webcam.
- Phone as wireless microphone.
- Phone as wireless speaker.
- Phone as laptop touchpad.
- Phone as wireless keyboard.
- Phone as presentation remote.
- Tablet as secondary display where supported.
- Phone as TV remote.
- Authorized camera sharing.
- Cross-device clipboard.
- Notification mirroring with permission.
- Device-to-device file migration.
- Wireless printing through compatible printers.

Keep all device-sharing features permission-based.

## 27. Personal safety

Implement:

- Emergency SOS.
- Trusted contacts.
- Temporary live location sharing.
- Safety check-ins.
- Emergency information card.
- Offline emergency message queue.
- Unknown caller blocking.
- Scam-link warnings.
- Suspicious connection alerts.
- Lost-device assistance where supported.

Emergency messages must display their actual delivery status.

Do not present Linkora as a replacement for official emergency services.

## 28. Personal AI features

Use open-source and on-device models wherever practical.

Implement:

- Personal AI assistant.
- Live speech-to-text.
- Live captions.
- Live language translation.
- Voice-message transcription.
- Optional meeting summaries.
- Smart replies.
- Audio enhancement.
- Background noise removal.
- Supported video enhancement.
- Document scanning.
- OCR.
- Smart file search.
- Voice commands.
- Offline AI functionality on compatible devices.

Support Hindi, English, Marathi and additional languages.

Require consent for conversation transcription and analysis.

Do not send private conversations to external AI services without authorization.

Provide graceful fallback when local AI models are unsupported.

## 29. Personal storage and utilities

Implement:

- Encrypted personal vault.
- Personal file manager.
- Password-protected files.
- Local backups.
- Authorized cross-device synchronization.
- Recent files.
- Favorites.
- QR scanner.
- QR generator.
- Personal notes.
- Reminders.
- Personal calendar.
- File compression.
- ZIP extraction.
- Duplicate-file detection.
- Storage cleanup.

Avoid corporate document-management features.

## 30. Real-time notification system

Implement live notifications for:

- Incoming audio calls.
- Incoming video calls.
- Messages.
- Meeting invitations.
- Meeting reminders.
- Participants joining or leaving.
- Screen-sharing requests.
- Remote-access requests.
- Recording started or stopped.
- Game invitations.
- Game turns and results.
- Live emoji reactions.
- Incoming files.
- Download progress.
- Completed downloads.
- Nearby device requests.
- Gateway requests.
- Gateway disconnections.
- Network switching.
- New device login.
- Security alerts.
- Emergency SOS.
- Application updates.

Provide:

- Floating in-app banners.
- Notification center.
- Unread counters.
- Quick reply.
- Accept and reject actions.
- Join meeting action.
- Custom sounds.
- Vibration.
- Do Not Disturb.
- Per-contact notification settings.
- Lock-screen privacy.
- Cross-device notification synchronization.
- Offline local notifications.
- Queued remote notifications.
- Duplicate prevention.
- Delivery tracking.

Use WebSockets, Firebase Cloud Messaging, APNs, Web Push and native desktop notification systems where appropriate.

Do not unnecessarily interrupt calls, screen sharing or games.

## 31. Privacy and cybersecurity

Implement:

- Established end-to-end encryption protocols.
- Secure media encryption.
- Encrypted file transfers.
- Secure device identities.
- Passkeys.
- Biometric application locking.
- Secure session management.
- Android Keystore.
- Apple Keychain.
- Secure desktop credential storage.
- Rate limiting.
- Replay attack prevention.
- Input validation.
- Secure API authorization.
- Access-code expiration.
- Session revocation.
- Device blocking.
- Spam protection.
- Abuse reporting.
- Recording consent.
- Remote-access consent.
- Encrypted backups.
- Account and data deletion.

Do not invent custom cryptographic algorithms.

Prevent unauthorized gateway usage and excessive data consumption.

Administrators must not have unrestricted access to private conversations, recordings or encrypted personal files.

## 32. Admin panel

Create a separate secure administration panel exclusively for application maintenance.

Implement:

- User account management.
- Device management.
- Abuse reports.
- Account suspension.
- Security alerts.
- Application version management.
- System announcements.
- Support requests.
- Gateway abuse prevention.
- Feature configuration.
- Service health.
- Privacy-compliant aggregate analytics.
- Audit logs.
- Maintenance mode.

Do not create business or employee management modules.

## 33. Developer monitoring dashboard

Display actual measured infrastructure metrics:

- API response times.
- Request counts.
- Active connections.
- Active calls.
- Active meetings.
- Gateway connections.
- Relay traffic.
- Packet loss.
- Latency.
- Audio jitter.
- Video frame rate.
- File transfer speeds.
- Server CPU usage.
- Memory usage.
- Database health.
- Database read and write metrics.
- Error logs.
- Failed requests.
- Crash reports.
- WebSocket health.
- Notification delivery.
- Background job status.
- Storage usage.
- Service uptime.

Protect sensitive information.

Never display randomly generated performance statistics.

## 34. Backend architecture

Use a centralized online backend combined with decentralized local communication.

Recommended stack:

- Go backend.
- REST APIs.
- WebSocket signaling.
- PostgreSQL.
- Redis.
- Redis Streams or equivalent event processing.
- WebRTC.
- Opus audio.
- LiveKit or compatible open-source SFU.
- Coturn STUN/TURN infrastructure.
- SQLite local storage.
- Secure object storage.
- OpenTelemetry.
- Prometheus.
- Docker.

Implement a modular architecture for:

- Authentication.
- User identities.
- Device registration.
- Contacts.
- Messaging.
- Call signaling.
- Meetings.
- Gateway routing.
- Mesh networking.
- File transfers.
- Notifications.
- Games.
- Recording metadata.
- Personal storage.
- Security.
- Administration.
- Monitoring.

Start with a modular backend and separate services only when scalability requirements justify them.

Use persistent relational data, database migrations, transactional operations and appropriate indexes.

Do not use temporary in-memory data as the primary production database.

## 35. Frontend technology stack

Android:

- Kotlin.
- Jetpack Compose.
- Coroutines.
- Room.
- WorkManager.
- ConnectivityManager.
- Android MediaProjection.
- Native Bluetooth and Wi-Fi APIs.

iOS:

- Swift.
- SwiftUI.
- ReplayKit.
- CallKit.
- Network.framework.
- CoreBluetooth.

Desktop:

- Tauri.
- Rust.
- TypeScript.
- Native platform networking and screen-capture modules.

Web:

- Next.js.
- TypeScript.
- Tailwind CSS.
- WebRTC.
- Progressive Web App functionality where supported.

Android TV:

- Kotlin.
- Jetpack Compose for TV.
- Compatible media playback and casting APIs.

AI:

- Whisper.cpp or compatible speech recognition.
- Suitable open-source translation models.
- Compatible local inference runtimes.

## 36. Database design

Create properly normalized tables for:

- Users.
- User profiles.
- Devices.
- Trusted devices.
- Authentication sessions.
- Connection codes.
- Contacts.
- Blocked users.
- Chats.
- Chat members.
- Messages.
- Message receipts.
- Calls.
- Call participants.
- Meetings.
- Meeting participants.
- Meeting permissions.
- Gateway devices.
- Gateway sessions.
- Network routes.
- Files.
- File transfers.
- File chunks.
- Recordings.
- Notifications.
- Notification preferences.
- Games.
- Game rooms.
- Game participants.
- Game state.
- Remote-access sessions.
- Consent records.
- Personal notes.
- Reminders.
- Security events.
- Abuse reports.
- Audit logs.

Store encrypted payloads where required by the privacy architecture.

Use unique constraints to prevent duplicate IDs, messages and connection codes.

## 37. Webhooks and background automation

Implement:

- Call events.
- Meeting events.
- Message delivery events.
- File transfer events.
- Gateway events.
- Security events.
- Notification events.
- Scheduled meeting reminders.
- Scheduled messages.
- Expired code cleanup.
- Expired session cleanup.
- Failed transfer recovery.
- Temporary file cleanup.
- Backup scheduling.
- Health checks.

Use authenticated webhooks, idempotency keys, retry policies and dead-letter queues.

Do not expose private conversation content through webhooks.

## 38. Free usage requirements

Keep core functionality free for ordinary users.

Do not include:

- Mandatory subscriptions.
- Advertisements.
- Paid virtual gifts.
- Mandatory phone-number registration.
- Artificial meeting-duration limits.
- Real-money gambling.
- Business management plans.

Use open-source software wherever practical.

Prioritize direct peer-to-peer connections to reduce infrastructure expenses.

Use local storage and local processing when appropriate.

Document actual server, bandwidth, storage and platform-publishing costs.

Do not falsely promise unlimited free cloud infrastructure.

## 39. Satellite-ready future architecture

Design an extensible transport interface for future authorized satellite communication.

Only integrate satellite functionality when supported by the device, network operator and applicable APIs.

Do not simulate satellite connections.

Do not claim that installing an APK can enable satellite calling on an unsupported smartphone.

## 40. Physical-device testing

Test on Vivo T3 Pro 5G and multiple other Android devices.

Also test compatible iPhones, iPads, Windows computers, macOS computers, Linux computers and Android TVs.

Required scenarios:

1. Nearby messaging without internet or SIM.
2. Offline audio calling.
3. Offline video calling over local Wi-Fi.
4. Bluetooth-based lightweight communication.
5. Mumbai-to-Delhi communication through an authorized gateway.
6. Multiple offline users connected to one gateway.
7. Third-person joining during a call.
8. Gateway owner leaving the conversation while relay remains active.
9. Wi-Fi disconnection during an active call.
10. Mobile data failover.
11. Alternative gateway recovery.
12. File sharing during video calls.
13. File downloading during live meetings.
14. Simultaneous multiple file transfers.
15. Screen sharing during group calls.
16. Opening Instagram and scrolling Reels during screen sharing.
17. All participants viewing the same shared Instagram screen.
18. Shared media audio where permitted.
19. Floating participant video windows.
20. Live emoji reactions.
21. Multiplayer games during calls.
22. Call recording with consent.
23. Remote assistance with temporary codes.
24. Phone-to-laptop sharing.
25. iPhone-to-Android sharing.
26. Android TV casting.
27. Live notifications.
28. Offline notification delivery.
29. Screen-locked operation.
30. Low-bandwidth operation.
31. Unauthorized connection attempts.
32. Device overheating and battery consumption.
33. Large meeting load testing.
34. File integrity after network switching.
35. Application crash recovery.

Measure actual latency, jitter, packet loss, transfer speed, reconnection time, battery consumption and stable participant capacity.

Do not declare features complete until their acceptance tests pass.

## 41. GitHub and deployment

Create a well-organized GitHub repository.

Include:

- Android application.
- iOS application.
- Desktop application.
- Android TV application.
- Web application.
- Backend.
- Shared protocol definitions.
- Database migrations.
- Infrastructure configuration.
- Automated tests.
- API documentation.
- Developer documentation.
- README.
- Environment variable examples.

Use GitHub Actions for continuous integration.

Implement automated builds, linting, unit tests, integration tests, dependency scanning and release workflows.

Use Docker for reproducible backend deployment.

Use suitable free-tier infrastructure for development and initial testing where available.

Never commit passwords, private keys, signing certificates, database credentials or production secrets.

## 42. Final deliverables

Provide:

- Working Android APK.
- Android AAB.
- Android TV APK.
- Complete iOS and iPadOS source code.
- Signed IPA where provisioning permits.
- Windows installer.
- macOS application package.
- Linux application package.
- Responsive web application.
- Complete backend.
- PostgreSQL database.
- Admin panel.
- Developer monitoring dashboard.
- GitHub repository.
- API documentation.
- Networking protocol documentation.
- Security documentation.
- VS Code setup guide.
- Android Studio setup guide.
- Xcode setup guide.
- Deployment guide.
- Test accounts.
- Performance testing report.
- Cross-platform compatibility report.
- Application screenshots.
- Demonstration video.

## 43. Development phases

Phase 1: Architecture, original UI design, identity, authentication and device pairing.

Phase 2: Online and offline messaging, local networking and file transfers.

Phase 3: Audio/video calling, gateway networking and automatic network recovery.

Phase 4: Meetings, live file sharing, downloads and recording.

Phase 5: Screen sharing, Instagram screen-sharing experience, floating video windows and live reactions.

Phase 6: Desktop applications, iOS, iPadOS, Android TV and casting.

Phase 7: Remote assistance and cross-device utilities.

Phase 8: Multiplayer games, walkie-talkie and shared entertainment.

Phase 9: Personal AI, translation, safety tools and personal storage.

Phase 10: Security hardening, physical-device testing, scalability testing, CI/CD and release preparation.

Complete and verify each phase before expanding dependent functionality.

## 44. Non-negotiable instructions

- Build actual working functionality.
- Do not create fake buttons or simulated backend responses.
- Do not show fake network metrics.
- Do not copy existing application designs.
- Do not create a separate public reels platform.
- Do not build business management modules.
- Do not require a SIM card.
- Do not bypass operating-system security.
- Do not enable hidden recording or remote access.
- Do not promise zero buffering without network limitations.
- Do not promise unlimited offline distance.
- Do not claim unsupported satellite functionality.
- Do not expose secrets.
- Do not declare incomplete features production-ready.

The final application must be secure, fast, reliable, visually impressive, privacy-focused and easy for ordinary people to use.

The primary innovation must be seamless communication across online and offline devices, authorized long-distance gateway connections and simultaneous communication, screen sharing, gaming, file downloading and entertainment within the same live call.