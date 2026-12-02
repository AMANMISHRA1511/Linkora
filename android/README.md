# Linkora Nearby Android source

Standalone native Java Android application for explicitly selected, OS-paired Bluetooth Classic devices. It implements foreground-only offline text and small file transfer over secure RFCOMM. The phone requires neither internet nor a SIM after the app is installed. It uses OS pairing, not the web account or six-digit code. It is not yet integrated with online chat, automatic failover, gateway routing, Wi-Fi Direct, voice/video, or multi-hop mesh.

Open `android/` in Android Studio with JDK 17 and Android SDK 35. Sync Gradle (AGP 8.7.3), build a debug APK, and install on two phones. Pair phones in Android's Bluetooth settings. On both devices, choose the other paired device. On one select Listen, on the other Connect; grant Nearby Devices permission when requested. Exchange a message and a small file, save it using the system document picker. Verify connection terminates on Disconnect. No background operation or unrestricted file-system access is implemented. Receiving files are bounded to 8 MiB; SHA-256 detects corruption, not an independent sender signature. Bluetooth security depends on trusted OS pairing.

Physical Bluetooth, Android compilation, permission/UI behavior, battery use and radio range are NOT verified in this environment. The SDK is absent. The shared Java frame codec is tested separately using a real TCP socket, not Bluetooth.

```sh
javac -d /tmp/linkora-frame app/src/main/java/app/linkora/nearby/Frames.java tests/FrameQA.java
java -cp /tmp/linkora-frame FrameQA
```

## v0.3 TV viewer

The `:tv` module adds an HTTPS-only WebView shell for viewing approved Linkora rooms, without camera/mic permissions. Build with `gradle -p android :tv:assembleDebug` from the project root using SDK 35/JDK 17/Gradle 8.9. The `native-debug.yml` GitHub Actions workflow builds phone debug APK/AAB and TV debug APK when installed in a repository and executed. These builds and TV playback remain unverified. The existing phone module is still a standalone Bluetooth client, not a complete native online app.

## v0.7 Wi-Fi Direct source

Open **Wi-Fi Direct (offline encrypted)** in the nearby app. On two compatible Android phones, allow Nearby Wi-Fi Devices (or location permission on API 32 and earlier), enable Wi-Fi and any OS-required location mode, and discover/connect to the other phone. Accept OS group formation and refresh group status on both. Exchange each device's full certificate fingerprint **in person**, enter the other fingerprint on each phone, then start the encrypted session on the group owner first and client second. Each Android app creates an RSA key in Android Keystore. The channel uses mutual TLS with pinned certificates, not six-digit codes as cryptographic authentication. Send text or a file (up to 8 MiB). Save incoming files explicitly. Disconnect/remove the group when done.

The standalone Java TLS and framing code passed a real 256 KiB binary round-trip and wrong-pin rejection on the JVM. **Android Wi-Fi Direct discovery, Android Keystore TLS integration, permission behavior, radio range, device interop and Android app compilation have not been tested.** This is a separate local transport; it does not bridge into web accounts or automatically switch radios. BLE, cross-platform Wi-Fi Direct, background relay and live media over this transport remain missing. The current source is based on [Android's Wi-Fi Direct developer documentation](https://developer.android.com/develop/connectivity/wifi/wifip2p).
