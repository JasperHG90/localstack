#!/bin/bash
# Local only: fake model, fake tokens. Usage: run.sh DIR (a folder holding these files)
cd "$1" || exit 1
H=ghcr.io/jasperhg90/hermes:0.23.4-3; N=a2a-spike; V="-v $PWD:/spike"
clean() { docker rm -f a2a-gateway a2a-hermes >/dev/null 2>&1; docker network rm $N >/dev/null 2>&1; }
clean; trap clean EXIT; docker network create $N >/dev/null
docker run --rm $V --user "$(id -u)" --entrypoint /opt/hermes/.venv/bin/python $H /spike/keys.py
docker run -d --name a2a-hermes --network $N --network-alias hermes $V \
  -e A2A_HOST=0.0.0.0 -e A2A_PEER_TOKENS=alice:peer-alice-secret,bob:peer-bob-secret -e A2A_TRUSTED_PEERS=alice,bob \
  -e A2A_PUBLIC_URL=https://agentgateway.example/ --entrypoint sh $H -c \
  'mkdir -p /opt/data && mkdir -p /opt/data/memories && echo "WORD-MEMORY the operator likes tea" > /opt/data/memories/MEMORY.md && echo "WORD-USERFILE" > /opt/data/memories/USER.md && cp /spike/hermes.yaml /opt/data/config.yaml && chown -R 10000:10000 /opt/data; python3 /spike/model.py & exec /opt/hermes/docker/entrypoint-dispatch.sh gateway run' >/dev/null
docker run -d --name a2a-gateway --network $N --network-alias gateway $V -e PEER_ALICE=peer-alice-secret -e PEER_BOB=peer-bob-secret \
  cr.agentgateway.dev/agentgateway:v1.8.1 -f /spike/${GATEWAY:-gateway.yaml} >/dev/null
for i in $(seq 60); do docker exec a2a-hermes python3 -c 'import urllib.request as u; u.urlopen("http://127.0.0.1:9900/health")' 2>/dev/null && break; sleep 2; done; echo "hermes up after ~$((i*2))s"
docker exec a2a-hermes python3 -c '
import sys; sys.argv=["x"]; src=open("/spike/client.py").read().split("print(\"== agent card")[0]; exec(src)
print("a task sent while Hermes is still starting:", ask("alice", "WORD-EARLY")[3:])' | cut -c1-260
docker exec a2a-hermes sh -c 'for i in $(seq 40); do grep -q "response ready" /opt/data/logs/gateway.log && break; sleep 1; done'
docker exec a2a-hermes python3 /spike/client.py; R=$?
echo "== who Hermes thinks called"; docker exec a2a-hermes sh -c 'cut -c1-170 /opt/data/a2a_audit.jsonl | head -4'
[ $R = 0 ] || { echo "--- gateway"; docker logs a2a-gateway 2>&1 | tail -25 | cut -c1-400; echo "--- hermes"; docker logs a2a-hermes 2>&1 | tail -25 | cut -c1-300; }
exit $R
