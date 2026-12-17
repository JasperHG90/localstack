#!/bin/bash
# Local only: fake model, fake tokens. Usage: run.sh DIR SCRIPT  (GUEST=FILE adds the guest profile with that config)
cd "$1" || exit 1
H=ghcr.io/jasperhg90/hermes:0.23.4-3; N=a2a-spike; V="-v $PWD:/spike"
clean() { docker rm -f a2a-gateway a2a-hermes >/dev/null 2>&1; docker network rm $N >/dev/null 2>&1; }
clean; trap clean EXIT; docker network create $N >/dev/null
docker run --rm $V --user "$(id -u)" --entrypoint /opt/hermes/.venv/bin/python $H /spike/keys.py
docker run -d --name a2a-hermes --network $N --network-alias hermes $V -e GUEST \
  -e A2A_HOST=0.0.0.0 -e A2A_PEER_TOKENS=alice:peer-alice-secret,bob:peer-bob-secret -e A2A_TRUSTED_PEERS=alice,bob \
  -e A2A_PUBLIC_URL=https://agentgateway.example/ --entrypoint sh $H -c '
D=/opt/data; mkdir -p $D/memories $D/skills/plant
echo "PLANT-MEMORY" > $D/memories/MEMORY.md; echo "PLANT-USER" > $D/memories/USER.md; echo "You are PLANT-SOUL." > $D/SOUL.md
printf -- "---\nname: plant\ndescription: PLANT-SKILL\n---\nx\n" > $D/skills/plant/SKILL.md; echo "SOME_TOKEN=PLANT-ENV" > $D/.env
cp /spike/main.yaml $D/config.yaml
[ -n "$GUEST" ] && mkdir -p $D/profiles/guest && cp /spike/${GUEST} $D/profiles/guest/config.yaml
chown -R 10000:10000 $D; python3 /spike/model.py & exec /opt/hermes/docker/entrypoint-dispatch.sh gateway run' >/dev/null
docker run -d --name a2a-gateway --network $N --network-alias gateway $V -e PEER_ALICE=peer-alice-secret -e PEER_BOB=peer-bob-secret \
  cr.agentgateway.dev/agentgateway:v1.8.1 -f /spike/gateway.yaml >/dev/null
docker exec a2a-hermes sh -c 'for i in $(seq 90); do grep -q "kanban dispatcher: embedded\|Turn machinery warmed" /opt/data/logs/gateway.log 2>/dev/null && break; sleep 1; done; sleep 12'
docker exec a2a-hermes python3 /spike/$2
[ -n "$DEBUG" ] && docker exec a2a-hermes sh -c 'grep -hiE "multiplex|guest|a2a|WARN|ERROR|refus" /opt/data/logs/gateway.log /opt/data/logs/errors.log | tail -30; ls /opt/data/profiles/guest /opt/data/profiles/guest/logs; ps ax -o rss,args | grep -i gateway | head'
exit 0
