#!/bin/bash
# ask.sh: each line of stdin is a question, asked at once through the running gateway's API.
q=$(base64 -w0)
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "Q=$q bash -s" <<'E'
A=$(ls -td /opt/nomad/data/alloc/*/hermes | head -1); D=$(mktemp -d /tmp/ask.XXXXXX); cd "$D"
(umask 077; printf 'header = "Authorization: Bearer %s"\n' "$(sed -n 's/^API_SERVER_KEY=//p' "$A/secrets/file.env")" >auth)
n=0
while IFS= read -r line; do n=$((n+1))
 (python3 -c 'import json,sys; print(json.dumps({"model":"hermes-agent","messages":[{"role":"user","content":sys.argv[1]}]}))' "$line" >$n.json
  curl -s -m 105 -K auth -H 'Content-Type: application/json' -d @$n.json http://127.0.0.1:8642/v1/chat/completions | python3 -c 'import json,sys; print(json.load(sys.stdin)["choices"][0]["message"]["content"][:900])' >$n.out 2>&1) &
done < <(echo "$Q" | base64 -D; echo)
wait
for i in $(seq 1 $n); do [ -s $i.out ] && { echo "--- $i"; cat $i.out; }; done
cd /tmp; rm -r "${D:?}"
E
