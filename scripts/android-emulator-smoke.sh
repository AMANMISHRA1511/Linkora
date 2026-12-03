#!/usr/bin/env bash
set -euo pipefail

capture() {
  adb shell uiautomator dump /sdcard/window.xml >/dev/null 2>&1 || true
  adb pull /sdcard/window.xml window.xml >/dev/null 2>&1 || true
  adb shell screencap -p /sdcard/linkora-login.png >/dev/null 2>&1 || true
  adb pull /sdcard/linkora-login.png login-screen.png >/dev/null 2>&1 || true
  adb logcat -d -t 2000 > logcat.txt || true
}
trap capture EXIT

adb install -r dist/app-debug.apk
adb shell monkey -p app.linkora.linkora_flutter 1
for attempt in $(seq 1 15); do
  if adb shell pidof app.linkora.linkora_flutter; then break; fi
  sleep 2
done
adb shell pidof app.linkora.linkora_flutter

# The first frame can be a loading spinner while secure storage initializes.
ready=0
for attempt in $(seq 1 15); do
  capture
  if grep -Eq 'Username|Good to have you back|Create account' window.xml; then
    ready=1
    break
  fi
  sleep 4
done
if [ "$ready" -ne 1 ]; then
  echo 'Login controls never appeared on the emulator.' >&2
  exit 1
fi
if grep -F 'Process: app.linkora.linkora_flutter' logcat.txt; then exit 1; fi
