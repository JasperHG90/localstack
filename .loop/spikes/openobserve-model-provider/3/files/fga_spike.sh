#!/usr/bin/env bash
# Spike for openobserve-model-provider R3: can OpenObserve Enterprise (production
# digest) authenticate to OpenFGA v1.23.0 (production digest) run with
# OPENFGA_AUTHN_METHOD=preshared, so that turning on ZO_SSRF_ALLOW_LOOPBACK
# does not leave OpenFGA's loopback API open to OpenObserve users?
# Shares one network namespace, like host networking on orangepi4a.
set -euo pipefail
oo=public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc
fga=docker.io/openfga/openfga@sha256:2a1b4ef95f2f27e6d420f11cf14390b4f537e699de8d18b6a07d8b355e11cf02
key=spike-preshared-key-0123456789abcdef
cleanup() { docker rm -f fga-spike oo-fga >/dev/null 2>&1 || true; }
trap cleanup EXIT
curlns() { docker run --rm --network container:fga-spike curlimages/curl -s -m5 "$@"; }

try() { # $1 = label, rest = extra env for OpenObserve
  local label=$1; shift
  cleanup
  docker run -d --name fga-spike -p 15080:5080 \
    -e OPENFGA_HTTP_ADDR=127.0.0.1:8080 -e OPENFGA_GRPC_ADDR=127.0.0.1:8081 \
    -e OPENFGA_PLAYGROUND_ENABLED=false -e OPENFGA_AUTHN_METHOD=preshared \
    -e OPENFGA_AUTHN_PRESHARED_KEYS=$key "$fga" run >/dev/null
  for _ in $(seq 1 30); do curlns -o /dev/null http://127.0.0.1:8080/healthz && break; sleep 1; done
  docker run -d --name oo-fga --network container:fga-spike \
    -e ZO_ROOT_USER_EMAIL=root@example.com -e ZO_ROOT_USER_PASSWORD=Spike-Pass_w0rd1 \
    -e ZO_DATA_DIR=/data -e ZO_LOCAL_MODE=true -e ZO_TELEMETRY=false \
    -e O2_OPENFGA_ENABLED=true -e O2_OPENFGA_BASE_URL=http://127.0.0.1:8080 \
    -e ZO_SSRF_ALLOW_LOOPBACK=true "$@" "$oo" >/dev/null
  local up=
  for _ in $(seq 1 45); do
    if curl -fsS -o /dev/null http://localhost:15080/healthz 2>/dev/null; then up=1; break; fi
    docker inspect -f '{{.State.Running}}' oo-fga | grep -q true || break
    sleep 2
  done
  if [ -n "$up" ]; then
    stores=$(curl -sS -u root@example.com:Spike-Pass_w0rd1 -o /dev/null -w '%{http_code}' http://localhost:15080/api/default/providers)
    echo "$label: openobserve up, GET providers -> $stores"
  else
    echo "$label: openobserve not up; last log: $(docker logs oo-fga 2>&1 | grep -iE 'fga|panic|unauth' | tail -2 | cut -c1-200)"
  fi
  echo "  openfga without key: $(curlns -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/stores)"
  echo "  openfga with key: $(curlns -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $key" http://127.0.0.1:8080/stores)"
  echo "  openfga healthz without key: $(curlns -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/healthz)"
  [ -n "$up" ]
}

ok=
try "no token" || true
for method in api_token ApiToken preshared bearer token; do
  if try "method=$method" -e O2_OPENFGA_AUTH_METHOD=$method -e O2_OPENFGA_API_TOKEN=$key; then ok=$method; break; fi
done
[ -n "$ok" ] && echo "WORKS with O2_OPENFGA_AUTH_METHOD=$ok"
[ -n "$ok" ]
