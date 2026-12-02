#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash tests/run_v04.sh
python tests/music_qa.py
python tests/video_qa.py
python tests/device_tools_qa.py
python tests/local_ai_qa.py
node tests/private_qa.cjs
bash tests/pinned_tls_qa.sh

python tests/desktop_qa.py
