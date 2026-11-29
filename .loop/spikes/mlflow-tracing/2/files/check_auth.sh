#!/usr/bin/env bash
# Spike for mlflow-tracing R2: does MLflow basic-auth guard the OTLP route /v1/traces?
# Exits 0 only when unauthenticated POST /v1/traces is refused (401/403) and the UI
# and REST API are refused too.
set -u
D=/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r2
V=$D/venv
if [ ! -x "$V/bin/mlflow" ]; then
  uv venv -q "$V" && VIRTUAL_ENV=$V uv pip install -q "mlflow[auth]>=3,<4" mlflow-oidc-auth
fi
echo "versions: $(VIRTUAL_ENV=$V uv pip list 2>/dev/null | grep -iE '^mlflow ' ) / $(VIRTUAL_ENV=$V uv pip list 2>/dev/null | grep -i oidc-auth)"
RUN=$(mktemp -d "$D/run.XXXX")
PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
export MLFLOW_FLASK_SERVER_SECRET_KEY=spike-secret
export MLFLOW_AUTH_CONFIG_PATH=$RUN/basic_auth.ini
cat > "$MLFLOW_AUTH_CONFIG_PATH" <<EOF
[mlflow]
default_permission = READ
database_uri = sqlite:///$RUN/auth.db
admin_username = admin
admin_password = spike-Adm1n-pw
authorization_function = mlflow.server.auth:authenticate_request_basic_auth
EOF
"$V/bin/mlflow" server --app-name basic-auth --host 127.0.0.1 --port "$PORT" \
  --backend-store-uri "sqlite:///$RUN/mlflow.db" --default-artifact-root "$RUN/art" \
  >"$RUN/server.log" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null; pkill -P $PID 2>/dev/null' EXIT
B=http://127.0.0.1:$PORT
for _ in $(seq 1 90); do curl -s -o /dev/null "$B/health" && break; sleep 1; done
code() { curl -s -o "$RUN/body.txt" -w '%{http_code}' "$@"; }
H_HEALTH=$(code "$B/health"); H_VERSION=$(code "$B/version")
U_UI=$(code "$B/")
U_API=$(code "$B/api/2.0/mlflow/experiments/search?max_results=1")
U_OTLP=$(code -X POST "$B/v1/traces" -H 'Content-Type: application/x-protobuf' -H 'x-mlflow-experiment-id: 0' --data-binary '')
cat "$RUN/body.txt"; echo
A_API=$(code -u admin:spike-Adm1n-pw "$B/api/2.0/mlflow/experiments/search?max_results=1")
A_OTLP=$(code -u admin:spike-Adm1n-pw -X POST "$B/v1/traces" -H 'Content-Type: application/x-protobuf' -H 'x-mlflow-experiment-id: 0' --data-binary '')
echo "authed otlp body: $(cat "$RUN/body.txt")"
W_OTLP=$(code -u admin:wrong -X POST "$B/v1/traces" -H 'Content-Type: application/x-protobuf' -H 'x-mlflow-experiment-id: 0' --data-binary '')
echo "unauth GET /health        $H_HEALTH"
echo "unauth GET /version       $H_VERSION"
echo "unauth GET /              $U_UI"
echo "unauth GET experiments    $U_API"
echo "unauth POST /v1/traces    $U_OTLP"
echo "admin  GET experiments    $A_API"
echo "admin  POST /v1/traces    $A_OTLP"
echo "wrong-pw POST /v1/traces  $W_OTLP"
denied() { [ "$1" = 401 ] || [ "$1" = 403 ]; }
denied "$U_UI" && denied "$U_API" && denied "$U_OTLP" && denied "$W_OTLP" && ! denied "$A_OTLP"
