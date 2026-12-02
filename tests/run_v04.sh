#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m py_compile server.py advanced.py gateway.py mesh.py extras.py services.py admin_cli.py run_local.py
for file in static/*.js; do node --check "$file"; done
python -m pytest -q tests/test_core.py
python tests/network_qa.py
python tests/extended_qa.py
python tests/advanced_qa.py
node tests/crypto_qa.cjs
python tests/gateway_qa.py
python tests/extras_qa.py
python tests/mesh_qa.py
python tests/services_qa.py
node tests/recovery_qa.cjs
BUILD_DIR=$(mktemp -d)
trap 'rm -rf "$BUILD_DIR"' EXIT
javac -d "$BUILD_DIR" android/app/src/main/java/app/linkora/nearby/Frames.java android/tests/FrameQA.java
java -cp "$BUILD_DIR" FrameQA
if command -v swiftc >/dev/null; then
 swiftc apple/Sources/Packet.swift apple/Tests/main.swift -o "$BUILD_DIR/apple-qa"
 "$BUILD_DIR/apple-qa"
else
 echo 'SKIP: Swift toolchain not installed'
fi
