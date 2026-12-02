#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
for name in host client other; do keytool -genkeypair -alias device -keyalg RSA -keysize 2048 -validity 2 -dname "CN=Linkora Test $name" -storetype PKCS12 -keystore "$tmp/$name.p12" -storepass testpass123 -keypass testpass123 -noprompt >/dev/null 2>&1; done
javac -d "$tmp" android/app/src/main/java/app/linkora/nearby/{Frames,PinnedTls}.java android/tests/PinnedTlsQA.java
java -cp "$tmp" PinnedTlsQA "$tmp/host.p12" "$tmp/client.p12" "$tmp/other.p12"
