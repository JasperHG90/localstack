K=$(cat /opt/nomad/hermes/try/.trykey); n=0
while IFS= read -r q; do n=$((n+1)); ( r=$(python3 -c 'import json,sys;print(json.dumps({"model":"hermes","messages":[{"role":"user","content":sys.argv[1]}]}))' "$q" | curl -s -m 75 -H "Authorization: Bearer $K" -H 'Content-Type: application/json' -d @- http://127.0.0.1:18642/v1/chat/completions); echo "--- $n: $(echo "$r" | python3 -c 'import json,sys
r=sys.stdin.read()
try: print(json.loads(r)["choices"][0]["message"]["content"][:700])
except Exception: print("ERR", r[:400])')" ) & done; wait
