---
description: "Post an OTLP span to OpenObserve with its root user and find it in the UI after the Vault and OpenObserve sign-ins."
stale_after: 2027-03-08
sources:
  - resource: deployments/applications/services/openobserve.hcl
  - resource: deployments/applications/secrets.tf
  - resource: deployments/applications/services.tf
  - resource: deployments/infrastructure/services/oauth2-proxy-openobserve.hcl
---

# How to send traces to OpenObserve

## Introduction

This sends one OTLP span to OpenObserve and finds it in the UI. Use it to
check that OpenObserve takes traces, or to try a payload before you point an
app at it. Ingest goes to port 5080 on orangepi4a, which admits only firebat
for now, so the request goes through an SSH tunnel to firebat.

## Prerequisites

- A working Vault login: see [How to log in to Vault](log-in-to-vault.md).
- SSH access to `firebat@192.168.2.30` with the repo's `.ssh/id_rsa` key,
  from the LAN or the tailnet: see the
  [bootstrap README](../../bootstrap/README.md).
- Membership of the `developer` or `admin` group, which the Vault sign-in in
  front of the UI requires: see
  [How to join and leave the admin group](join-and-leave-the-admin-group.md).

## Directions

### Step 1: Read the root user from Vault

OpenObserve's ingest API and its own login both take the root user:

```bash
OO_USER=$(vault kv get -field=email secret/default/openobserve/root)
OO_PASS=$(vault kv get -field=password secret/default/openobserve/root)
```

`echo "$OO_USER"` prints `root@lab.orangecluster.nl`.

### Step 2: Open an SSH tunnel through firebat

```bash
ssh -f -N -L 5080:192.168.2.29:5080 firebat@192.168.2.30
```

The command returns at once and leaves the tunnel in the background.
`curl -s -o /dev/null -w '%{http_code}\n' http://localhost:5080/healthz`
prints `200`.

### Step 3: Post a span

The span must start within the last 5 hours, the default of
`ZO_INGEST_ALLOWED_UPTO`. OpenObserve answers an older span with a `200` whose
body counts it under `rejectedSpans`. This takes the times from the clock:

```bash
now=$(date +%s%N)
curl -s -u "$OO_USER:$OO_PASS" -H 'Content-Type: application/json' \
  http://localhost:5080/api/default/v1/traces -d @- <<EOF
{"resourceSpans":[{"resource":{"attributes":[{"key":"service.name","value":{"stringValue":"how-to-check"}}]},
 "scopeSpans":[{"spans":[{"traceId":"$(openssl rand -hex 16)","spanId":"$(openssl rand -hex 8)",
 "name":"check","kind":1,"startTimeUnixNano":"$now","endTimeUnixNano":"$((now + 1000000000))"}]}]}]}
EOF
```

The reply has no `rejectedSpans` entry. A `401` means the user or password is
wrong.

### Step 4: Find the span in the UI

Open `https://openobserve.lab.orangecluster.nl`. Sign in to Vault first, then
to OpenObserve with the user and password from step 1. Open **Traces**, pick
the `default` stream and search the last 15 minutes. A trace from the service
`how-to-check` is in the list.

### Step 5: Close the tunnel

```bash
pkill -f 'ssh -f -N -L 5080:192.168.2.29:5080'
```

The `curl` from step 2 now fails to connect.

## Additional resources

- [HAProxy reverse proxy](../reference/edge-routes.md), the edge route and
  its oauth2-proxy
- [OpenObserve's trace ingestion docs](https://openobserve.ai/docs/ingestion/traces/)
