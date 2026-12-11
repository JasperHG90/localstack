#!/usr/bin/env bash
# Spike for openobserve-model-provider: against OpenObserve Enterprise at the
# production digest (local, throwaway), register Bifrost as an openai provider
# and run one LLM-judge scorer test through live Bifrost on the openobserve key.
# Checks (1) a LAN-IP endpoint is refused by the SSRF guard even with
# ZO_SSRF_ALLOWED_CIDRS, (2) a loopback endpoint is accepted with
# ZO_SSRF_ALLOW_LOOPBACK=true, (3) a judge run through a loopback socat
# forwarder returns a numeric score, (4) PUT with the same name updates in
# place and a PUT without api_key keeps the saved key. Never prints the key.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
img=public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc
dir=$(mktemp -d); chmod 700 "$dir"
cleanup() { docker rm -f oo-spike oo-socat >/dev/null 2>&1 || true; rm -rf "$dir"; }
trap cleanup EXIT
A=(-sS -u root@example.com:Spike-Pass_w0rd1 -H 'Content-Type: application/json')
B=http://localhost:15080/api/default
start() {
  docker rm -f oo-spike oo-socat >/dev/null 2>&1 || true
  docker run -d --name oo-spike -p 15080:5080 \
    -e ZO_ROOT_USER_EMAIL=root@example.com -e ZO_ROOT_USER_PASSWORD=Spike-Pass_w0rd1 \
    -e ZO_DATA_DIR=/data -e ZO_LOCAL_MODE=true -e ZO_TELEMETRY=false "$@" "$img" >/dev/null
  for _ in $(seq 1 60); do curl -fsS -o /dev/null http://localhost:15080/healthz 2>/dev/null && return; sleep 2; done
  echo "openobserve did not start" >&2; exit 1
}
key=$(vault kv get -mount=secret -field=API_KEY default/openobserve-agent/agent)
body() { jq -n --arg k "$key" --arg e "$1" '{name:"Bifrost",providerType:"openai",endpoint:$e,defaultModel:"ollama/deepseek-v4.1-flash",availableModels:["ollama/deepseek-v4.1-flash"],authConfig:{api_key:$k},isDefault:true}' >"$dir/body.json"; }

echo "== 1: LAN endpoint with ZO_SSRF_ALLOWED_CIDRS=192.168.2.50/32"
start -e ZO_SSRF_ALLOWED_CIDRS=192.168.2.50/32
curl "${A[@]}" "$B/config" -o /dev/null || true
curl "${A[@]}" http://localhost:15080/config | jq -c '{build_type,commit_hash}'
body http://192.168.2.50:8080/v1
code=$(curl "${A[@]}" -o "$dir/r1.json" -w '%{http_code}' -X POST --data @"$dir/body.json" "$B/providers")
echo "POST -> $code: $(jq -r .message "$dir/r1.json")"
[ "$code" = 400 ]

echo "== 2: loopback endpoint with ZO_SSRF_ALLOW_LOOPBACK=true"
start -e ZO_SSRF_ALLOW_LOOPBACK=true
docker run -d --name oo-socat --network container:oo-spike \
  alpine/socat@sha256:0e7fa20211dba39c1759e602901c4b0121a17ab626cdce7f2c001ad73a5f6771 \
  tcp-listen:18080,bind=127.0.0.1,fork,reuseaddr tcp-connect:192.168.2.50:8080 >/dev/null
body http://127.0.0.1:18080/v1
curl "${A[@]}" -fX POST --data @"$dir/body.json" "$B/providers" | jq -c '{name,providerType,endpoint,defaultModel,isDefault,authConfigMasked}'
pid=$(curl "${A[@]}" -f "$B/providers" | jq -r '.list[] | select(.name=="Bifrost") | .id')

echo "== 3: one LLM-judge run with a numeric score config"
sc=$(curl "${A[@]}" -fX POST --data '{"name":"helpfulness","dataType":"numeric","numericRange":{"min":0,"max":1}}' "$B/score_configs" | tee "$dir/sc.json" | jq -r '.entityId // .entity_id // .id')
echo "score config: $(jq -c '{name,dataType,numericRange}' "$dir/sc.json")"
jq -n --arg p "$pid" --arg s "$sc" '{name:"spike-judge",scorer:{type:"llm_judge",producesScoreConfigId:$s,template:"Rate from 0 to 1 how well the answer answers the question.\nQuestion: {{input}}\nAnswer: {{output}}",params:{provider_id:$p,include_reasoning:true}},inputVariables:{input:"What is the capital of France?",output:"Paris is the capital of France."}}' >"$dir/scorer.json"
echo "-- template without output keys (OpenObserve sends a strict json_schema response_format), 3 runs:"
for _ in 1 2 3; do
  curl "${A[@]}" -fX POST --data @"$dir/scorer.json" "$B/scorers/test" | jq -c '{success,valueNumeric,rawResponse}'
done
jq '.scorer.template += "\nReply as JSON with keys \"score\" (a number from 0 to 1) and \"reasoning\" (one sentence)."' "$dir/scorer.json" >"$dir/scorer2.json"
echo "-- template naming score and reasoning, 3 runs (each must score):"
for _ in 1 2 3; do
  curl "${A[@]}" -fX POST --data @"$dir/scorer2.json" "$B/scorers/test" | tee "$dir/judge.json" | jq -c '{success,valueNumeric,modelUsed,totalTokens,error}'
  jq -e '.success == true and (.valueNumeric|type) == "number"' "$dir/judge.json" >/dev/null
done

echo "== 4: PUT by id updates in place; PUT without api_key keeps the saved key"
jq '.defaultModel="ollama/deepseek-v4.1-flash" | .availableModels=["ollama/deepseek-v4.1-flash","ollama/gemma4:31b"]' "$dir/body.json" >"$dir/put.json"
curl "${A[@]}" -fX PUT --data @"$dir/put.json" "$B/providers/$pid" | jq -c '{id,availableModels}'
jq 'del(.authConfig) | .authConfig={}' "$dir/body.json" >"$dir/put2.json"
curl "${A[@]}" -fX PUT --data @"$dir/put2.json" "$B/providers/$pid" | jq -c '{id,availableModels}'
curl "${A[@]}" -f "$B/providers" | jq -c '[.list[] | {id,name,isDefault}]'
curl "${A[@]}" -fX POST --data @"$dir/scorer2.json" "$B/scorers/test" | tee "$dir/judge.json" | jq -c '{success,valueNumeric,modelUsed}'
jq -e '(.valueNumeric|type) == "number"' "$dir/judge.json" >/dev/null
echo "== key printed: never; all checks passed"
