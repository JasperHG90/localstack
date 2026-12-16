#!/usr/bin/env bash
# Calls ollama.com for its public model list, then has a gateway serve the result.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p work/fetch; trap 'docker rm -f agwt-fetch >/dev/null 2>&1' EXIT
{
python3 fetch_models.py work/fetch/models.json
cat > work/fetch/gateway.yaml <<'Y'
config: {modelCatalog: [{file: /cfg/models.json}]}
gateways: {default: {port: 4000}}
llm:
  models:
  - {name: "ollama/gemma4:31b", provider: {custom: {providerOverride: ollama, formats: [{type: completions}]}}, params: {baseUrl: "http://unused:1/v1", apiKey: x, model: "gemma4:31b"}}
  - {name: "ollama/clef:27b", provider: {custom: {providerOverride: ollama, formats: [{type: systemOne}]}}, params: {baseUrl: "http://unused:1/v1", apiKey: x, model: "clef:27b"}}
  - {name: gemini/gemini-flash-latest, provider: gemini, params: {apiKey: x, model: gemini-flash-latest}}
Y
docker run -d --name agwt-fetch -p 127.0.0.1:34200:4000 -v "$PWD/work/fetch:/cfg:ro" cr.agentgateway.dev/agentgateway:v1.8.1 -f /cfg/gateway.yaml >/dev/null; sleep 4
curl -fsS localhost:34200/v1/models | python3 -c 'import json,sys
for m in json.load(sys.stdin)["data"]: print(m["id"], {k: m.get(k) for k in ("context_length", "architecture", "capabilities")})'
} | tee results-fetch.txt
