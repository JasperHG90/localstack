---
type: verdict
title: 'Verdict: cluster-maintainer-deploy plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of cluster-maintainer-deploy: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-26T21:44:48+00:00'
slug: cluster-maintainer-deploy
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: Compose on the board, the systemd forwarder, the two gateway routes and copied credentials all fit the code. One stated limit does not. The diagnostician's OpenObserve login gets no metrics, so one of its two main tools would never work, and eval row r3 would refuse the fix.

## Checked

By reading only. I logged in to no machine and ran no gates.

- Memory risk: spike 1's script and output. Six of six questions answered, 28 MiB peak together, 1357 MiB available. It answers the risk.
- Forwarder risk: spike 2's script and output. Swapping the allowed address swapped the result, tested from 192.168.2.50, agentgateway's node. It answers the risk.
- Gateway: the `hermes-a2a` route strips its prefix, and the agents serve `POST /` and the card at the well-known path, so the same shape fits. `hermes` and `operator` are both in `agentgateway_callers`. The edge waits 600 seconds for agentgateway and an agent's run ends at 8 minutes.
- The orchestrator calls the other two at its own `*_URL` settings and does not read their cards, so a public `PUBLIC_URL` does not break it.
- Nomad: `dash-read` covers the three calls the diagnostician makes, and Nomad has an HTTPS name at the edge.
- OpenObserve: `scripts/openobserve_mint_service_login.sh` already makes a service account with chosen grants. The PromQL handler was read in OpenObserve's public source at tag v1.2.0, `src/api/search/src/promql/mod.rs`.
- The facts against the prose, and ADRs 0069, 0070 and 0071.

## Findings

**p1.** The plan says the login "reads the `nomad` and `journal` log streams and nothing else". The diagnostician has a `query_metrics` tool (`internal/diagnostician/tools.go`), and its instruction tells the model to start with the metric `up`. In OpenObserve v1.2.0, `check_metric_permissions` requires read permission on every metric a query names, for any login but root. The deployed diagnostician would lose CPU, memory, disk and restart metrics. A test of r6 could still pass on logs alone and hide it.

To fix it, let the login read metrics too, and change r3 so that it refuses traces and other log streams but expects metrics. Each metric is a stream of its own, so the open question is which grant covers them all. A spike should answer: "Which grants let a service account run PromQL on any metric and search the `nomad` and `journal` logs, while traces and other log streams answer 403?"

## Notes

These are for the build and block nothing.

- A Nomad token read from `nomad/creds/dash_read` lasts at most an hour, by the comment in `machine_roles.tf`. A copied file needs a token that Terraform makes itself and that does not expire.
- `compose.yaml` makes the orchestrator depend on the maintainer, so starting it also starts the maintainer. The board's file must undo that while there is no GitHub token.
- A program refuses to start without a callers file, so the caller tokens are needed for O1 and not only for O3. O3's `touches` leave out `secrets.tf`, where they would be made.
- The route lets Hermes in, but nothing in the plan teaches Hermes to use it. If the operator expects Hermes to ask by itself, that is more work.
