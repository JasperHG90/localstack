#!/usr/bin/env bash
# Needs a working `vault` login. Makes real, small calls.
# Vault's output is piped into an in-memory volume only the gateway mounts. The
# two keys are never printed or put in a variable, an argument or a file on
# disk, and they go with the volume at the end. Never add `set -x`.
set -euo pipefail
cd "$(dirname "$0")/.."
clean() { docker rm -fv agwl-gateway agwl-keys >/dev/null 2>&1 || true; docker volume rm agwl-keys >/dev/null 2>&1 || true; rm -rf work/live; }
clean; trap clean EXIT
mkdir -p work/live; cp live/gateway.yaml work/live/; python3 fetch_models.py work/live/models.json
docker volume create --driver local --opt type=tmpfs --opt device=tmpfs --opt o=size=1m agwl-keys >/dev/null
# A tmpfs volume lives while a container holds it.
docker run -d --name agwl-keys -v agwl-keys:/keys --entrypoint sleep hashicorp/vault:2.0.3 3600 >/dev/null
put() { vault kv get -mount=secret -field="$2" "$1" | docker exec -i --user 0 agwl-keys sh -c "cat > /keys/$3 && test -s /keys/$3"; }
put default/bifrost/ollama-personal API_KEY ollama
put default/bifrost/gemini GOOGLE_API_KEY gemini
docker run -d --name agwl-gateway -p 127.0.0.1:34400:4000 -p 127.0.0.1:34421:15021 -v agwl-keys:/keys:ro -v "$PWD/work/live:/cfg:ro" cr.agentgateway.dev/agentgateway:v1.8.1 -f /cfg/gateway.yaml >/dev/null
for _ in $(seq 30); do curl -fsS -o /dev/null http://localhost:34421/healthz/ready 2>/dev/null && break; sleep 1; done
python3 live/check.py | tee live/results.txt
