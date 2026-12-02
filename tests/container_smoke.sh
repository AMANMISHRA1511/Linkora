#!/usr/bin/env bash
set -euo pipefail

docker build -t linkora:ci .
container_id=$(docker run --detach --rm --publish 127.0.0.1:18766:8000 linkora:ci)
trap 'docker rm --force "$container_id" >/dev/null 2>&1 || true' EXIT
python - <<'PY'
import json
import time
import urllib.error
import urllib.request

for attempt in range(40):
    try:
        with urllib.request.urlopen('http://127.0.0.1:18766/api/health', timeout=2) as response:
            payload = json.load(response)
            assert response.status == 200, payload
            print('PASS: container boot and HTTP health:', payload)
            break
    except (OSError, ValueError):
        if attempt == 39:
            raise
        time.sleep(1)
PY
