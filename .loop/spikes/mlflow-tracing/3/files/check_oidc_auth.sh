#!/usr/bin/env bash
# Spike for mlflow-tracing R2, second half: does mlflow-oidc-auth (--app-name oidc-auth) refuse
# unauthenticated POST /v1/traces? Serves a stub OIDC discovery doc from a local http.server so
# the plugin can start without a real IdP. Exits 0 only when unauthenticated /v1/traces,
# the experiments API and a wrong basic-auth password are all refused (401/403/302 to login).
set -u
D=/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r2
V=$D/venv
if [ ! -x "$V/bin/mlflow" ]; then
  uv venv -q "$V" && VIRTUAL_ENV=$V uv pip install -q "mlflow[auth]>=3,<4" mlflow-oidc-auth
fi
echo "versions: $(VIRTUAL_ENV=$V uv pip list 2>/dev/null | grep -iE '^mlflow ' ) / $(VIRTUAL_ENV=$V uv pip list 2>/dev/null | grep -i oidc-auth)"
RUN=$(mktemp -d "$D/oidc.XXXX")
free() { python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])'; }
PORT=$(free); IDP=$(free)
I=http://127.0.0.1:$IDP
mkdir -p "$RUN/idp/.well-known"
cat > "$RUN/idp/.well-known/openid-configuration" <<EOF
{"issuer":"$I","authorization_endpoint":"$I/auth","token_endpoint":"$I/token",
 "jwks_uri":"$I/jwks.json","userinfo_endpoint":"$I/userinfo",
 "response_types_supported":["code"],"subject_types_supported":["public"],
 "id_token_signing_alg_values_supported":["RS256"]}
EOF
echo '{"keys":[]}' > "$RUN/idp/jwks.json"
python3 -m http.server "$IDP" --bind 127.0.0.1 --directory "$RUN/idp" >"$RUN/idp.log" 2>&1 &
IPID=$!
export OIDC_DISCOVERY_URL=$I/.well-known/openid-configuration OIDC_ISSUER=$I
export OIDC_CLIENT_ID=mlflow OIDC_CLIENT_SECRET=spike-secret
export OIDC_REDIRECT_URI=http://127.0.0.1:$PORT/callback OIDC_VERIFY_SSL=false
export OIDC_USERS_DB_URI=sqlite:///$RUN/auth.db SECRET_KEY=spike-session-key
export MLFLOW_FLASK_SERVER_SECRET_KEY=spike-secret
cd "$RUN"
"$V/bin/mlflow" server --app-name oidc-auth --host 127.0.0.1 --port "$PORT" \
  --backend-store-uri "sqlite:///$RUN/mlflow.db" --default-artifact-root "$RUN/art" \
  >"$RUN/server.log" 2>&1 &
PID=$!
trap 'kill $PID $IPID 2>/dev/null; pkill -P $PID 2>/dev/null' EXIT
B=http://127.0.0.1:$PORT
for _ in $(seq 1 120); do curl -s -o /dev/null "$B/health" && break; kill -0 $PID 2>/dev/null || break; sleep 1; done
if ! kill -0 $PID 2>/dev/null; then echo "server did not start:"; tail -30 "$RUN/server.log"; exit 2; fi
code() { curl -s -o "$RUN/body.txt" -w '%{http_code}' "$@"; }
OT=(-X POST "$B/v1/traces" -H 'Content-Type: application/x-protobuf' -H 'x-mlflow-experiment-id: 0' --data-binary '')
H_HEALTH=$(code "$B/health"); H_VERSION=$(code "$B/version"); H_METRICS=$(code "$B/metrics")
U_UI=$(code "$B/")
U_API=$(code "$B/api/2.0/mlflow/experiments/search?max_results=1")
U_OTLP=$(code "${OT[@]}"); echo "unauth otlp body: $(head -c 300 "$RUN/body.txt")"
W_OTLP=$(code -u admin:wrong "${OT[@]}")
F_OTLP=$(code -H 'Authorization: Bearer not-a-jwt' "${OT[@]}")
echo "unauth GET /health          $H_HEALTH"
echo "unauth GET /version         $H_VERSION"
echo "unauth GET /metrics         $H_METRICS"
echo "unauth GET /                $U_UI"
echo "unauth GET experiments      $U_API"
echo "unauth POST /v1/traces      $U_OTLP"
echo "wrong-pw POST /v1/traces    $W_OTLP"
echo "bad-bearer POST /v1/traces  $F_OTLP"
denied() { case "$1" in 401|403|302|307) return 0;; *) return 1;; esac; }
denied "$U_API" && denied "$U_OTLP" && denied "$W_OTLP" && denied "$F_OTLP"
