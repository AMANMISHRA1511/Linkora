# Linkora Music — v0.5.0

## Features
- Open the official JioSaavn website for searching/listening; paste and share HTTPS song/playlist links in approved chats or meetings. Links open the provider, not an extracted audio file. Provider ads, regional availability and account restrictions continue to apply.
- Select a local audio file for browser playback without internet. Local files stay on the device unless deliberately shared through the existing file-sharing tool. Playback persists across Linkora navigation and stops on explicit stop or sign-out.
- Jamendo search and playback for non-commercial use via its documented read API. Results show artist, provider, original track page and license link when supplied. The backend keeps the application client ID private, restricts URLs, caps response size, applies rate limits and reports provider errors. There is no download or audio rebroadcast capability for catalog tracks. Chat shares links, not stream URLs.
- Music is available from Home, Tools and conversation controls, including while a call is active. Shared listening with synchronized playback across devices is not implemented. The local player is not mixed into call recording or WebRTC audio by this update. Native mobile background playback and TV playback are not verified.

## Enable the authorized catalog
Register a non-commercial application at https://developer.jamendo.com/ and obtain its client ID. The catalog is disabled by default; the service is free for non-commercial use under Jamendo's terms, with limits and possible future changes. It is not a source of the full JioSaavn Bollywood catalog. Configure your own server-side client ID; never commit the key or place it in browser code.

PowerShell:

```powershell
$env:LINKORA_JAMENDO_CLIENT_ID = 'YOUR_REGISTERED_CLIENT_ID'
python run_local.py
```

Linux/macOS:

```sh
export LINKORA_JAMENDO_CLIENT_ID='YOUR_REGISTERED_CLIENT_ID'
python run_local.py
```

Docker Compose accepts the same variable from your environment. Rebuild after updating the source. No Jamendo account is required for local music playback or JioSaavn links within Linkora; JioSaavn playback may separately require its own account or plan.

## Verification and limitations
- `python tests/music_qa.py`: four test groups passed. Search results and provider error behavior were tested using explicit fixtures, not live songs. Real chat message persistence was tested.
- `python -m pytest -q tests/test_core.py`: three tests passed.
- `node --check static/music.js`: passed.
- A live read attempt using the official documented testing client ID failed with DNS resolution unavailable in the execution environment. No real catalog response or browser audio playback has been verified. Test on a connected browser before release.
- JioSaavn's terms restrict unauthorized interfaces and automated access. No reverse-engineered API, scraping, DRM bypass, ad removal, or unauthorized downloading is included. Direct JioSaavn catalog integration would need explicit authorization.

## Official references
- https://corporate.saavn.com/terms/
- https://developer.jamendo.com/v3.0/authentication
- https://developer.jamendo.com/v3.0/tracks
- https://devportal.jamendo.com/api_terms_of_use
