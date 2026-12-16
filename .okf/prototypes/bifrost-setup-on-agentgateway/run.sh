#!/usr/bin/env bash
# Starts Bifrost, agentgateway and everything around them on one Docker
# network, runs every check and removes it all. KEEP=1 leaves it running.
# Every key below is made up: no provider, Vault or lab service is called.
set -euo pipefail
cd "$(dirname "$0")"
NET=agwp
AGW=cr.agentgateway.dev/agentgateway:v1.8.1
OO=public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc

clean() { docker ps -aq --filter "name=^agwp-" | xargs -r docker rm -fv >/dev/null; docker network rm $NET >/dev/null 2>&1 || true; }
start() { local name=$1; shift; docker run -d --name "agwp-$name" --network $NET --network-alias "$name" "$@" >/dev/null; }
wait_for() { for _ in $(seq 90); do curl -fsS -o /dev/null "$1" 2>/dev/null && return; sleep 1; done; echo "no answer from $1" >&2; exit 1; }

clean
[ -n "${KEEP:-}" ] || trap clean EXIT
rm -rf work && mkdir -p work/cfg && cp config/* work/cfg/
docker network create $NET >/dev/null

cat > work/env <<'V'
BIFROST_ADMIN_USERNAME=admin
BIFROST_ADMIN_PASSWORD=admin-local-only
OLLAMA_KEY_PERSONAL=up-ollama-personal
OLLAMA_KEY_SECOND=up-ollama-second
GEMINI_API_KEY=up-gemini
TYPESAFE_API_KEY=up-typesafe
EMBARK_API_KEY=up-embark
LOCAL_API_KEY=up-local
PG_HOST=postgres
PG_USER=postgres
PG_PASSWORD=pg-local-only
APP_HOST=0.0.0.0
APP_PORT=8080
AGW_DB_URL=postgres://postgres:pg-local-only@postgres:5432/agentgateway
VK_HERMES=sk-local-hermes
VK_OPENVIKING=sk-local-openviking
VK_ROUTER=sk-local-router
VK_OPENOBSERVE=sk-local-openobserve
VK_KMCTL=sk-local-kmctl-ci
VK_CLAUDE=sk-local-localstack-claude
V
python3 -c 'import json; json.dump({k: "sk-local-" + k for k in ("hermes", "openviking", "router", "openobserve", "kmctl-ci", "localstack-claude", "guards")}, open("work/agentgateway_keys.json", "w"))'

start ollama ollama/ollama:0.40.22
sleep 3
docker exec agwp-ollama ollama pull qwen3:0.6b >/dev/null 2>&1
docker exec agwp-ollama sh -c 'printf "FROM qwen3:0.6b\nPARAMETER num_thread 4\nPARAMETER num_ctx 4096\nPARAMETER num_predict 300\n" > /tmp/M
  for m in gpt-oss:120b deepseek-v4.1-flash mistral-large-4 gemma4:31b inkling-2-small glm-5.3-flash qwen3:0.6b; do ollama create $m -f /tmp/M >/dev/null 2>&1; done'
start upstream -p 127.0.0.1:29001:9001 -v "$PWD/upstream.py:/u.py:ro" python:3.13-slim python -u /u.py
start postgres -e POSTGRES_PASSWORD=pg-local-only -e POSTGRES_DB=bifrost postgres:17-alpine
start openobserve -p 127.0.0.1:25080:5080 -e ZO_LOCAL_MODE=true -e ZO_ROOT_USER_EMAIL=root@example.com \
  -e ZO_ROOT_USER_PASSWORD=Local-only-1 -e RUST_LOG=warn -e ZO_TELEMETRY=false \
  -e O2_SERVICE_STREAMS_ENABLED=false -e O2_AI_ENABLED=false "$OO"
start alloy -v "$PWD/config/alloy.alloy:/a.alloy:ro" grafana/alloy:v1.19.2 run /a.alloy
wait_for http://localhost:25080/healthz
until docker exec agwp-postgres psql -U postgres -c 'create database agentgateway' >/dev/null 2>&1; do sleep 1; done

start bifrost -p 127.0.0.1:28080:8080 --env-file work/env maximhq/bifrost:v2.7.0
docker cp -q config/bifrost.json agwp-bifrost:/app/data/config.json
docker restart agwp-bifrost >/dev/null
wait_for http://localhost:28080/health
python3 seed_bifrost.py
start agentgateway -p 127.0.0.1:24000:4000 -p 127.0.0.1:25020:15020 -p 127.0.0.1:25021:15021 --env-file work/env -v "$PWD/work/cfg:/cfg" "$AGW" -f /cfg/agentgateway.yaml
wait_for http://localhost:25021/healthz/ready

{
  echo "# Memory after start"; docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' agwp-bifrost agwp-agentgateway
  echo; echo "# suite.py"; python3 suite.py
  echo; echo "# Memory after the suite"; docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' agwp-bifrost agwp-agentgateway
  echo; echo "# extras.py"; python3 extras.py
  echo; echo "# recovery.py"; python3 recovery.py
  echo; echo "# guards.py"; python3 guards.py
  echo; echo "# openobserve.py"; python3 openobserve.py
} | tee results.txt

in_net() { docker run --rm --network $NET -e CID -e CSEC -v "$PWD/$1:/s.py:ro" python:3.13-slim python /s.py; }
start vault --cap-add IPC_LOCK -e VAULT_DEV_ROOT_TOKEN_ID=root -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200 hashicorp/vault:2.0.3
sleep 3
in_net oidc_setup.py > work/oidc.env
echo "OIDC_COOKIE_SECRET=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')" >> work/oidc.env
start agentgateway-oidc --env-file work/oidc.env -v "$PWD/work/cfg:/cfg:ro" "$AGW" -f /cfg/agentgateway-oidc.yaml
sleep 5
set -a; . work/oidc.env; set +a
{
  echo; echo "# oidc_flow.py"; in_net oidc_flow.py
  echo; echo "# adminAddr: off, admin port from the gateway's own network"
  docker run --rm --network container:agwp-agentgateway-oidc curlimages/curl:8.16.0 -s -m 5 -o /dev/null -w '%{http_code} %{errormsg}\n' http://127.0.0.1:15000/api/config || true
} | tee -a results.txt
