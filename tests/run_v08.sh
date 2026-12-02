#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m py_compile auth2fa.py casting.py server.py
bash tests/run_v07.sh
python tests/release08_qa.py
node tests/call_stats_qa.cjs
python tests/casting_qa.py
