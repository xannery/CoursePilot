#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if ! docker info >/dev/null 2>&1; then
  open -a Docker
  for i in {1..60}; do
    if docker info >/dev/null 2>&1; then break; fi
    sleep 2
  done
fi
docker info >/dev/null
docker build -t coursepilot .
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,noexec,nosuid,size=32m coursepilot python -B sandbox_check.py | tee sandbox.tmp
mv sandbox.tmp sandbox.json
