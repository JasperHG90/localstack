#!/usr/bin/env bash
# Local only, made-up secrets. KEEP=1 leaves the containers running.
set -euo pipefail
cd "$(dirname "$0")"
AGW=cr.agentgateway.dev/agentgateway:v1.8.1
OO=public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc
clean() { docker ps -aq --filter "name=^agwt-" | xargs -r docker rm -fv >/dev/null; docker network rm agwt >/dev/null 2>&1 || true; }
start() { local n=$1; shift; docker run -d --name "agwt-$n" --network agwt --network-alias "$n" "$@" >/dev/null; }
wait_for() { for _ in $(seq 90); do curl -fsS -o /dev/null "$1" 2>/dev/null && return; sleep 1; done; echo "no answer from $1" >&2; docker logs --tail 5 agwt-gateway >&2 || true; exit 1; }
clean; [ -n "${KEEP:-}" ] || trap clean EXIT
rm -rf work; mkdir -p work/cfg work/token; cp config/* work/cfg/; docker network create agwt >/dev/null
start upstream -p 127.0.0.1:39001:9001 -v "$PWD/upstream.py:/u.py:ro" python:3.13-slim python -u /u.py
start vault --cap-add IPC_LOCK -p 127.0.0.1:38200:8200 -e VAULT_DEV_ROOT_TOKEN_ID=root -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200 hashicorp/vault:2.0.3
start openobserve -p 127.0.0.1:35080:5080 -e ZO_LOCAL_MODE=true -e ZO_ROOT_USER_EMAIL=root@example.com -e ZO_ROOT_USER_PASSWORD=Local-only-1 -e RUST_LOG=warn -e ZO_TELEMETRY=false -e O2_SERVICE_STREAMS_ENABLED=false -e O2_AI_ENABLED=false "$OO"
wait_for http://localhost:38200/v1/sys/health; wait_for http://localhost:35080/healthz
python3 vault_setup.py
start gateway -p 127.0.0.1:34000:4000 -p 127.0.0.1:35021:15021 -p 127.0.0.1:35020:15020 -e VK_LAPTOP=vk-laptop -v "$PWD/work/cfg:/cfg" "$AGW" -f /cfg/gateway.yaml
wait_for http://localhost:35021/healthz/ready
start sidecar -p 127.0.0.1:34100:4000 -p 127.0.0.1:35022:15021 -v "$PWD/work/cfg:/cfg:ro" -v "$PWD/work/token:/token:ro" "$AGW" -f /cfg/sidecar.yaml
wait_for http://localhost:35022/healthz/ready
{
  echo "# models.py"; python3 models.py
  echo; echo "# tools.py"; python3 tools.py
  echo; echo "# claude_code.py"; python3 claude_code.py
  echo; echo "# deadkey.py"; python3 deadkey.py
  echo; echo "# tokens.py"; python3 tokens.py
  echo; echo "# sidecar memory"; docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' agwt-sidecar
} 2>&1 | tee results.txt
