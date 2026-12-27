set -u
cd "$(dirname "$0")"; P=cm-redis-spike
clean(){ docker rm -f $P-r $P-v >/dev/null 2>&1; docker volume rm $P-d >/dev/null 2>&1; docker network rm $P >/dev/null 2>&1; }
clean; trap clean EXIT; docker network create $P >/dev/null; docker volume create $P-d >/dev/null
rm -rf s; mkdir -p s; printf admin-one > s/admin-password
printf 'aclfile /data/users.acl\nsave ""\nappendonly no\nmaxmemory 384mb\nmaxmemory-policy allkeys-lru\n' > s/redis.conf
run(){ docker rm -f $P-r >/dev/null 2>&1; docker run -d --name $P-r --network $P -v $P-d:/data -v $PWD/s:/secrets:ro -v $PWD/start.sh:/local/start.sh:ro redis:7-alpine sh /local/start.sh >/dev/null; for i in $(seq 40); do docker exec -e REDISCLI_AUTH=$(cat s/admin-password) $P-r redis-cli PING 2>/dev/null | grep -q PONG && return; sleep .25; done; echo "REDIS NOT UP"; docker logs $P-r; exit 1; }
run
docker run -d --name $P-v --network $P --cap-add IPC_LOCK -e VAULT_DEV_ROOT_TOKEN_ID=root hashicorp/vault:2.2.3 >/dev/null
v(){ docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=root $P-v vault "$@"; }
for i in $(seq 40); do v status >/dev/null 2>&1 && break; sleep .5; done
v secrets enable -path=redis database >/dev/null
v write redis/config/redis plugin_name=redis-database-plugin host=$P-r port=6379 username=default password=admin-one allowed_roles='cache-*' >/dev/null && echo "vault connected"
v write redis/roles/cache-embark db_name=redis creation_statements='["+@read","+@write","+@connection","~embark:*"]' default_ttl=15m max_ttl=720h >/dev/null
C=$(v read -format=json redis/creds/cache-embark); U=$(echo "$C" | jq -r .data.username); W=$(echo "$C" | jq -r .data.password); L=$(echo "$C" | jq -r .lease_id)
u(){ docker exec $P-r redis-cli --no-auth-warning --user $U --pass "$W" "$@" 2>&1 | head -1; }
echo "fresh login: $(u SET embark:a 1)"; sleep 7
docker kill $P-r >/dev/null; run; echo "after kill -9: $(u SET embark:a 2)"; echo "other prefix: $(u SET other:a 2)"
echo "file: $(docker exec $P-r cat /data/users.acl | sed -E 's/#[0-9a-f]+/#HASH/')"; echo "plain password on disk: $(docker exec $P-r grep -c "$W\|admin-one" /data/users.acl)"
v lease renew $L >/dev/null && echo "lease renews"
printf admin-two > s/admin-password; docker kill $P-r >/dev/null; run; echo "after admin change: $(u GET embark:a)" "old admin: $(docker exec -e REDISCLI_AUTH=admin-one $P-r redis-cli PING 2>&1 | head -1)"
v write redis/config/redis plugin_name=redis-database-plugin host=$P-r port=6379 username=default password=admin-two allowed_roles='cache-*' >/dev/null
v lease revoke -sync $L >/dev/null; echo "after revoke: $(u SET embark:a 3)"; sleep 7; docker kill $P-r >/dev/null; run; echo "after revoke and kill: $(u SET embark:a 3)"
docker exec $P-r ps; docker logs $P-r 2>&1 | grep -iE 'warn|error|cannot' | head
