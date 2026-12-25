#!/usr/bin/env bash
# Risk 1 spike for postgres-dynamic-credentials: does Bifrost 2.7.0 run on a
# Vault-minted Postgres user carrying `ALTER ROLE ... SET ROLE <owner>`, with
# every object it creates owned by the owner role, its store state intact,
# and the user gone after lease revoke?
#
# Everything is scratch and removed on exit: Postgres roles pdcspike_owner and
# pdcspike_admin, databases pdcspike_empty and pdcspike_copy, the Vault mount
# pdcspike/, a local bifrost container. No secret is printed.
# Usage: failmode4.sh <bifrost pg_dump -Fc file> <repo root>
set -uo pipefail
DUMP=$(realpath "$1"); REPO=$(realpath "$2")
WORK=$(mktemp -d "$(dirname "$0")/run.XXXX"); chmod 700 "$WORK"
eval "$(localstack env 2>/dev/null)"
export PGH=$(curl -s -H "X-Consul-Token: ${CONSUL_HTTP_TOKEN}" "${CONSUL_HTTP_ADDR}/v1/catalog/service/postgres-db" | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["Address"])')
export ROOTU=$(vault kv get -mount=secret -field=username default/postgres/localstack)
export ROOTP=$(vault kv get -mount=secret -field=password default/postgres/localstack)
ADMINP=$(python3 -c 'import secrets;print(secrets.token_urlsafe(24))')
fail=0; note(){ echo "RESULT $*"; }; bad(){ echo "FAIL $*"; fail=1; }

# sql DB USER PASS "stmt;;stmt" -> rows; exit 3 on connect failure
sql(){ DB="$1" U="$2" P="$3" SQL="$4" uv run --quiet --no-project --with 'psycopg[binary]' python -I -c '
import os, sys, psycopg
try:
    c = psycopg.connect(host=os.environ["PGH"], user=os.environ["U"], password=os.environ["P"], dbname=os.environ["DB"], connect_timeout=10, autocommit=True)
except psycopg.OperationalError as e:
    print("CONNECT-REFUSED", type(e).__name__); sys.exit(3)
with c:
    for stmt in os.environ["SQL"].split(";;"):
        cur = c.execute(stmt)
        if cur.description:
            for r in cur.fetchall(): print(*r, sep="|")
'; }
root(){ sql "$1" "$ROOTU" "$ROOTP" "$2"; }

cleanup(){
  echo "== cleanup"
  docker rm -f pdcspike-bifrost >/dev/null 2>&1
  vault secrets disable pdcspike >/dev/null 2>&1
  root postgres "select pg_terminate_backend(pid) from pg_stat_activity where datname like 'pdcspike%' or usename like 'v-%pdcspike%'" >/dev/null
  root postgres "drop database if exists pdcspike_empty;; drop database if exists pdcspike_copy" >/dev/null
  for r in $(root postgres "select rolname from pg_roles where rolname like 'v-%pdcspike%'"); do root postgres "drop role if exists \"$r\"" >/dev/null; done
  root postgres "drop role if exists pdcspike_admin;; drop role if exists pdcspike_owner" >/dev/null
  echo "left: $(root postgres "select count(*) from pg_roles where rolname like '%pdcspike%'") roles, $(root postgres "select count(*) from pg_database where datname like 'pdcspike%'") dbs, mount $(vault secrets list -format=json | python3 -c 'import json,sys;print("pdcspike/" in json.load(sys.stdin))')"
  rm -rf "$WORK"
}
trap cleanup EXIT

echo "== setup: owner NOLOGIN, admin CREATEROLE with ADMIN OPTION on owner, two dbs"
root postgres "create role pdcspike_owner nologin;; create role pdcspike_admin login createrole password '$ADMINP';; grant pdcspike_owner to pdcspike_admin with admin option;; create database pdcspike_empty owner pdcspike_owner;; create database pdcspike_copy owner pdcspike_owner" || { bad setup; exit 1; }

echo "== restore the bifrost dump into pdcspike_copy, owned by pdcspike_owner"
envf="$WORK/root.env"; printf 'PGUSER=%s\nPGPASSWORD=%s\n' "$ROOTU" "$ROOTP" > "$envf"
docker run --rm --network host --env-file "$envf" -v "$(dirname "$DUMP"):/in:ro" docker.io/library/postgres:18 \
  pg_restore -h "$PGH" -d pdcspike_copy --no-owner --no-privileges --role=pdcspike_owner "/in/$(basename "$DUMP")" 2>&1 | tail -3
STATEQ="select 'vk', count(*), md5(string_agg(id||':'||name, ',' order by id)) from governance_virtual_keys;; select 'providers', count(*), md5(string_agg(name, ',' order by name)) from config_providers;; select 'keys', count(*), md5(string_agg(name, ',' order by name)) from config_keys;; select 'vk_provider_configs', count(*), null from governance_virtual_key_provider_configs;; select 'routing_rules', count(*), null from routing_rules;; select 'migrations', count(*), null from migrations"
root pdcspike_copy "$STATEQ" > "$WORK/state.before"; cat "$WORK/state.before"
root bifrost "$STATEQ" > "$WORK/state.live"
cmp -s "$WORK/state.before" "$WORK/state.live" && note "restored copy matches live store" || bad "restored copy differs from live store"

echo "== Vault engine at pdcspike/, connection as pdcspike_admin, role with SET ROLE"
vault secrets enable -path=pdcspike database >/dev/null || { bad mount; exit 1; }
python3 - "$WORK/conn.json" <<PY
import json,sys,os
json.dump({"plugin_name":"postgresql-database-plugin","allowed_roles":["pdcspike"],
 "connection_url":"postgresql://{{username}}:{{password}}@$PGH:5432/postgres?sslmode=disable",
 "username":"pdcspike_admin","password":"$ADMINP","verify_connection":True}, open(sys.argv[1],"w"))
PY
vault write pdcspike/config/pg @"$WORK/conn.json" >/dev/null || { bad connection; exit 1; }
vault write pdcspike/roles/pdcspike db_name=pg default_ttl=1h max_ttl=720h \
  creation_statements="CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}' IN ROLE \"pdcspike_owner\";" \
  creation_statements="ALTER ROLE \"{{name}}\" SET ROLE \"pdcspike_owner\";" >/dev/null || { bad role; exit 1; }

mint(){ vault read -format=json pdcspike/creds/pdcspike > "$WORK/$1.json" && python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(d["data"]["username"])' "$WORK/$1.json"; }
pw(){ python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["data"]["password"])' "$WORK/$1.json"; }
lease(){ python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["lease_id"])' "$WORK/$1.json"; }
U1=$(mint m1) || { bad mint; exit 1; }; P1=$(pw m1)
echo "minted $U1"
echo "== session identity and resets as the minted user"
sql pdcspike_copy "$U1" "$P1" "select 'start', session_user, current_user;; reset role;; select 'after RESET ROLE', current_user;; discard all;; select 'after DISCARD ALL', current_user;; reset all;; select 'after RESET ALL', current_user;; set role none;; select 'after SET ROLE NONE', current_user"

echo "== failure mode 4: mutate an object the owner already owns, create a new one"
sql pdcspike_copy "$U1" "$P1" "alter table governance_virtual_keys add column pdcspike_col int;; alter table governance_virtual_keys drop column pdcspike_col;; create table pdcspike_t(x int);; create index on pdcspike_t(x);; select 'new table owner', pg_get_userbyid(relowner) from pg_class where relname='pdcspike_t';; drop table pdcspike_t" && note "minted user altered an owner-owned table and created and dropped its own"

render(){ # DB -> config.json for a local bifrost
python3 - "$REPO" "$1" "$WORK/cfg-$1/config.json" <<'PY'
import json,sys,os,pathlib
repo, db, out = sys.argv[1:]
t = pathlib.Path(repo, "deployments/applications/services/bifrost/config.json").read_text().replace("${embark_host}", "192.168.2.46")
c = json.loads(t); c["config_store"]["config"]["db_name"] = db
os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(c, open(out, "w"))
PY
}
run_bifrost(){ # DB USER PASS
  render "$1"
  local e="$WORK/bf.env"
  { echo APP_HOST=127.0.0.1; echo APP_PORT=18080; echo PG_HOST=$PGH; echo PG_USER=$2; echo PG_PASSWORD=$3
    echo BIFROST_ADMIN_USERNAME=spikeadmin; echo BIFROST_ADMIN_PASSWORD=spikepass
    for k in OLLAMA_KEY_PERSONAL OLLAMA_KEY_XEBIA GEMINI_API_KEY EMBARK_API_KEY TYPESAFE_API_KEY LOCAL_API_KEY; do echo $k=dummy-$k; done; } > "$e"
  docker rm -f pdcspike-bifrost >/dev/null 2>&1
  docker run -d --name pdcspike-bifrost --network host --env-file "$e" -v "$WORK/cfg-$1/config.json:/app/data/config.json" \
    docker.io/maximhq/bifrost:v2.7.0 >/dev/null
  for i in $(seq 1 90); do curl -fsS http://127.0.0.1:18080/health >/dev/null 2>&1 && { echo "bifrost healthy after ${i}x2s on $1"; return 0; }; sleep 2; done
  echo "bifrost not healthy on $1"; docker logs pdcspike-bifrost 2>&1 | sed "s/$3/<redacted>/g" | tail -20; return 1
}
owned_by_minted(){ root "$1" "select count(*) from pg_class c join pg_roles r on r.oid=c.relowner where r.rolname like 'v-%'"; }
owned_by_owner(){ root "$1" "select count(*) from pg_class c join pg_roles r on r.oid=c.relowner where r.rolname='pdcspike_owner'"; }

echo "== run 1: Bifrost 2.7.0 migrates an EMPTY store as the minted user"
if run_bifrost pdcspike_empty "$U1" "$P1"; then
  m=$(owned_by_minted pdcspike_empty); o=$(owned_by_owner pdcspike_empty)
  echo "pdcspike_empty: objects owned by v-*: $m, by pdcspike_owner: $o, migrations: $(root pdcspike_empty 'select count(*) from migrations')"
  [ "$m" = 0 ] && [ "$o" -gt 0 ] && note "fresh migrations land on the owner role" || bad "fresh migrations left objects on the minted user"
else bad "bifrost failed on empty store"; fi
docker logs pdcspike-bifrost 2>&1 | sed "s/$P1/<redacted>/g" | grep -ciE 'permission denied|must be owner|SQLSTATE' | sed 's/^/permission-ish log lines run1: /'

echo "== run 2: Bifrost 2.7.0 on the restored copy, as a second minted user"
U2=$(mint m2); P2=$(pw m2); echo "minted $U2"
if run_bifrost pdcspike_copy "$U2" "$P2"; then
  sleep 5
  root pdcspike_copy "$STATEQ" > "$WORK/state.after"; cat "$WORK/state.after"
  cmp -s "$WORK/state.before" "$WORK/state.after" && note "store state unchanged across the switch" || { bad "store state changed"; diff "$WORK/state.before" "$WORK/state.after"; }
  vks=$(curl -s -u spikeadmin:spikepass http://127.0.0.1:18080/api/governance/virtual-keys | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get("count", len(d.get("virtual_keys",[]))))' 2>&1)
  provs=$(curl -s -u spikeadmin:spikepass http://127.0.0.1:18080/api/providers | python3 -c 'import json,sys;d=json.load(sys.stdin);print(sorted(p.get("name") for p in d.get("providers",[])))' 2>&1)
  echo "API: virtual keys $vks; providers $provs"
  m=$(owned_by_minted pdcspike_copy); echo "pdcspike_copy: objects owned by v-*: $m"
  [ "$m" = 0 ] || bad "copy has objects owned by the minted user"
  echo "sessions of $U2: $(root postgres "select count(*) from pg_stat_activity where usename='$U2'")"
else bad "bifrost failed on restored copy"; fi
docker logs pdcspike-bifrost 2>&1 | sed "s/$P2/<redacted>/g" | grep -ciE 'permission denied|must be owner|SQLSTATE' | sed 's/^/permission-ish log lines run2: /'

echo "== revoke the run-2 lease while Bifrost still holds its connections"
vault lease revoke "$(lease m2)" >/dev/null && echo revoked
sleep 3
n=$(root postgres "select count(*) from pg_roles where rolname='$U2'"); echo "pg_roles rows for $U2: $n"
[ "$n" = 0 ] && note "revoke dropped the user with sessions open" || bad "user survived revoke"
sql pdcspike_copy "$U2" "$P2" "select 1" >/dev/null; rc=$?
[ $rc = 3 ] && note "fresh login with the revoked password refused" || bad "fresh login after revoke rc=$rc"
echo "bifrost /health after revoke: $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18080/health)"
vault lease revoke "$(lease m1)" >/dev/null
echo "== fail=$fail"; exit $fail
