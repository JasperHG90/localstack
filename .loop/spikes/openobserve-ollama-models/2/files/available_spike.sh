#!/usr/bin/env bash
# Spike for openobserve-ollama-models R2: at the production OpenObserve
# Enterprise digest, does a provider's availableModels limit which model an
# LLM-judge scorer may name in params.model? Registers Bifrost (through a
# loopback socat forwarder, as on orangepi4a) with availableModels holding only
# ollam/deepseek-v4.1-flash, then runs scorer tests naming a listed model and an
# unlisted one. The openobserve key today allows only deepseek-v4.1-flash, so an
# unlisted model that OpenObserve forwards comes back as Bifrost's refusal, not
# OpenObserve's. The key goes into a body file through jq's env, never argv,
# and is never printed.
set -euo pipefail
img=public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc
dir=$(mktemp -d); chmod 700 "$dir"
cleanup() { docker rm -f oo-spike oo-socat >/dev/null 2>&1 || true; rm -rf "$dir"; }
trap cleanup EXIT
A=(-sS -u root@example.com:Spike-Pass_w0rd1 -H 'Content-Type: application/json')
B=http://localhost:15080/api/default
docker rm -f oo-spike oo-socat >/dev/null 2>&1 || true
docker run -d --name oo-spike -p 15080:5080 \
  -e ZO_ROOT_USER_EMAIL=root@example.com -e ZO_ROOT_USER_PASSWORD=Spike-Pass_w0rd1 \
  -e ZO_DATA_DIR=/data -e ZO_LOCAL_MODE=true -e ZO_TELEMETRY=false \
  -e ZO_SSRF_ALLOW_LOOPBACK=true "$img" >/dev/null
for _ in $(seq 1 60); do curl -fsS -o /dev/null http://localhost:15080/healthz 2>/dev/null && break; sleep 2; done
curl "${A[@]}" -f http://localhost:15080/config | jq -c '{build_type,commit_hash}'
docker run -d --name oo-socat --network container:oo-spike \
  alpine/socat@sha256:0e7fa20211dba39c1759e602901c4b0121a17ab626cdce7f2c001ad73a5f6771 \
  tcp-listen:18080,bind=127.0.0.1,fork,reuseaddr tcp-connect:192.168.2.50:8080 >/dev/null
API_KEY=$(vault kv get -mount=secret -field=api_key default/openobserve/bifrost) \
  jq -n '{name:"Bifrost",providerType:"openai",endpoint:"http://127.0.0.1:18080/v1",defaultModel:"ollama/deepseek-v4.1-flash",availableModels:["ollama/deepseek-v4.1-flash"],authConfig:{api_key:env.API_KEY},isDefault:true}' >"$dir/body.json"
curl "${A[@]}" -fX POST --data @"$dir/body.json" "$B/providers" | jq -c '{name,defaultModel,availableModels}'
rm -f "$dir/body.json"
pid=$(curl "${A[@]}" -f "$B/providers" | jq -r '.list[] | select(.name=="Bifrost") | .id')
sc=$(curl "${A[@]}" -fX POST --data '{"name":"helpfulness","dataType":"numeric","numericRange":{"min":0,"max":1}}' "$B/score_configs" | jq -r '.entityId // .entity_id // .id')
run() {
  jq -n --arg p "$pid" --arg s "$sc" --arg m "$1" '{name:"spike-judge",scorer:{type:"llm_judge",producesScoreConfigId:$s,template:"Rate from 0 to 1 how well the answer answers the question.\nQuestion: {{input}}\nAnswer: {{output}}\nReply as JSON with keys \"score\" (a number from 0 to 1) and \"reasoning\" (one sentence).",params:({provider_id:$p,include_reasoning:true} + (if $m == "" then {} else {model:$m} end))},inputVariables:{input:"What is the capital of France?",output:"Paris is the capital of France."}}' >"$dir/scorer.json"
  code=$(curl "${A[@]}" -o "$dir/r.json" -w '%{http_code}' -X POST --data @"$dir/scorer.json" "$B/scorers/test")
  echo "HTTP $code $(jq -c '{success,valueNumeric,modelUsed,error,message}' "$dir/r.json" 2>/dev/null | cut -c1-400)"
}
echo "== no params.model (provider default)"; run ""
echo "== params.model = listed ollama/deepseek-v4.1-flash"; run ollama/deepseek-v4.1-flash
echo "== params.model = unlisted ollama/glm-5.3"; run ollama/glm-5.3
echo "== params.model = unlisted ollama/not-a-model"; run ollama/not-a-model
echo "== does saving a scorer with an unlisted model pass validation?"
jq '{name:"spike-saved",type:"llm_judge",producesScoreConfigId:.scorer.producesScoreConfigId,template:.scorer.template,params:(.scorer.params + {model:"ollama/glm-5.3"})}' "$dir/scorer.json" >"$dir/save.json"
code=$(curl "${A[@]}" -o "$dir/s.json" -w '%{http_code}' -X POST --data @"$dir/save.json" "$B/scorers")
echo "POST /scorers -> HTTP $code $(jq -c '{message,error,id,entityId}' "$dir/s.json" 2>/dev/null | cut -c1-300)"
