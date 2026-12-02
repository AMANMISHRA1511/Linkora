# Linkora 0.8 development packages

GitHub Actions [run 46944017306](https://github.com/AMANMISHRA1511/Linkora/actions/runs/46944017306) built the current Android phone debug APK/AAB and Android TV debug APK. Download the `linkora-android-debug-not-production` artifact from that run. The archive SHA-256 is `4dccef8c3a46157ae0a804d06dabde5c9dbae54246527fc7196e8df945d54c71`.

| Archive member | Purpose | SHA-256 |
|---|---|---|
| `app/build/outputs/apk/debug/app-debug.apk` | Android nearby Bluetooth Classic and Wi-Fi Direct test client | `1b5303796f9d9268318d5c9907737dd3f5f2b4e2045140a8d5bb2980f42fc703` |
| `app/build/outputs/bundle/debug/app-debug.aab` | Development Android App Bundle for build validation; not directly installable | `952797e8632dde6a8a2d29417edb528784a8bf54bea2bfb3431cc5e880c9bf26` |
| `tv/build/outputs/apk/debug/tv-debug.apk` | Android TV HTTPS viewer shell; requires a trusted Linkora server | `a4223cbeacbf2795446f00083ad5e6a835238650a45a935ee246b5de6e712ce5` |

The phone APK launches a nearby-only native Java client; it does not include the full online web app, real calls, native notifications, games, AI or automatic handover. The TV APK requires a separately deployed, trusted HTTPS server and does not implement Google Cast or screen mirroring. These debug APKs were built in CI but have not been installed or physically tested on a Vivo T3 Pro or Android TV. Do not publish them as a production release.

The [execution checklist](EXECUTION_CHECKLIST.md) and [44-section audit](COVERAGE_V08.md) track outstanding work.
