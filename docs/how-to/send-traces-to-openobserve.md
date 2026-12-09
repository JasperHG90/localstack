---
description: "Post an OTLP span to Alloy's loopback receiver on a node, the way an app does, and find it in OpenObserve's UI."
stale_after: 2027-03-08
sources:
  - resource: deployments/infrastructure/services/alloy.hcl
  - resource: deployments/infrastructure/secrets.tf
  - resource: deployments/applications/services/openobserve.hcl
  - resource: deployments/applications/secrets.tf
  - resource: deployments/applications/services.tf
  - resource: deployments/infrastructure/services/oauth2-proxy-openobserve.hcl
---

# How to send traces to OpenObserve

## Introduction

This sends one OTLP span to Alloy on a node, the same path an app on the
cluster uses, and finds it in OpenObserve. Use it to check that traces reach
OpenObserve, or to try a payload before you point an app at Alloy. Alloy
forwards the same span to Tempo, and the app needs no credential: Alloy
holds the OpenObserve token.

## Prerequisites

- A working Vault login: see [How to log in to Vault](log-in-to-vault.md).
- SSH access to `firebat@192.168.2.30` with the repo's `.ssh/id_rsa` key,
  from the LAN or the tailnet: see the
  [bootstrap README](../../bootstrap/README.md). Any node works, since Alloy
  runs on all five.
- Membership of the `developer` or `admin` group, which the Vault sign-in in
  front of the UI requires: see
  [How to join and leave the admin group](join-and-leave-the-admin-group.md).

## Directions

### Step 1: Open a shell on a node

```bash
ssh firebat@192.168.2.30
```

Alloy's receiver listens only on the node's loopback, so the next step runs
there.

### Step 2: Post a span to Alloy

The span must start within the last 5 hours, the default of
`ZO_INGEST_ALLOWED_UPTO`, or OpenObserve drops it. This takes the times from
the clock:

```bash
hex() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }
trace=$(hex 16)
now=$(date +%s%N)
curl -s -o /dev/null -w '%{http_code}\n' -H 'Content-Type: application/json' \
  http://127.0.0.1:4320/v1/traces -d @- <<EOF
{"resourceSpans":[{"resource":{"attributes":[{"key":"service.name","value":{"stringValue":"how-to-check"}}]},
 "scopeSpans":[{"spans":[{"traceId":"$trace","spanId":"$(hex 8)",
 "name":"check","kind":1,"startTimeUnixNano":"$now","endTimeUnixNano":"$((now + 1000000000))"}]}]}]}
EOF
echo "$trace"
```

It prints `200`, then the trace id. Alloy answers before it forwards the
span, so the `200` does not yet mean OpenObserve has it. Type `exit` to leave
the node.

### Step 3: Read OpenObserve's login from Vault

On your own machine:

```bash
vault kv get -field=email secret/default/openobserve/root
vault kv get -field=password secret/default/openobserve/root
```

The first prints `root@lab.orangecluster.nl`.

### Step 4: Find the span in the UI

Open `https://openobserve.lab.orangecluster.nl`. Sign in to Vault first, then
to OpenObserve with the email and password from step 3. Open **Traces**, pick
the `default` stream and search the last 15 minutes. A trace from the service
`how-to-check` is in the list, with the trace id step 2 printed.

If it is missing after a minute, Alloy may still hold the placeholder token,
which OpenObserve refuses. `nomad alloc logs -stderr <alloy-alloc-id>` then
shows `401` lines. Apply the applications root, which mints the token, and
wait up to five minutes for Alloy to restart with it.

## Additional resources

- [Monitoring stack](../reference/monitoring.md#sending-traces), Alloy's
  receiver ports and where it forwards
- [HAProxy reverse proxy](../reference/edge-routes.md), the edge route and
  its oauth2-proxy
- [OpenObserve's trace ingestion docs](https://openobserve.ai/docs/ingestion/traces/)
