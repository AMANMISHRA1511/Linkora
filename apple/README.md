# Linkora Nearby for iOS/iPadOS and macOS — source-only

SwiftUI app with Apple MultipeerConnectivity discovery, explicit invitation approval, encrypted transport (`MCSessionEncryptionPreference.required`), local chat, small-file sharing and save-to-device. Both peers must run the Apple app. Names are discovery labels, not cryptographically verified Linkora account identities. Verify the device in person. The app is independent of the web and Android Bluetooth implementations; no cross-platform mesh or automatic gateway routing is supplied. 2 MiB file limit.

On a Mac, use Xcode 15+ with appropriate iOS/macOS SDKs. Install XcodeGen if needed, run `xcodegen generate` from this directory, open the generated Xcode project, choose the iOS or macOS target and configure your own signing team. Run on two supported physical devices and approve the Local Network permission. Start discovery on both, compare displayed names, invite one device and accept on the other. Verify messages and file bytes without internet. Stop discovery/disconnect when finished.

This environment has a Linux Swift compiler, not Xcode or Apple frameworks. The shared packet codec is verified on Linux; the native app has not been compiled, signed or device-tested. No IPA or macOS installer is provided.

```sh
swiftc Sources/Packet.swift Tests/main.swift -o /tmp/linkora-apple-qa
/tmp/linkora-apple-qa
```
