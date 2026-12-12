#!/usr/bin/env bash
# Fresh local OpenObserve Enterprise v1.2.0 (production digest), then the spike. Local docker only.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
docker rm -f tc-o2 >/dev/null 2>&1 || true
docker run -d --name tc-o2 -p 15481:5080 -e ZO_ROOT_USER_EMAIL=root@example.com \
  -e 'ZO_ROOT_USER_PASSWORD=Complexpass#123' -e ZO_DATA_DIR=/data -e ZO_TELEMETRY=false \
  public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc >/dev/null
for _ in $(seq 1 90); do curl -fs localhost:15481/healthz >/dev/null && break; sleep 1; done
sleep 3
rc=0
python3 "$here/${1:-spike_pipeline.py}" ${2:-} || rc=$?
docker logs tc-o2 2>&1 | grep -i -E "pipeline|functionnode|vrl" | grep -v "task returning" | tail -12 || true
[ -n "${KEEP:-}" ] || docker rm -f tc-o2 >/dev/null
exit $rc
