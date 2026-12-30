---
type: verdict
title: 'Verdict: alerts-trigger-diagnosis plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of alerts-trigger-diagnosis: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T10:37:22+00:00'
slug: alerts-trigger-diagnosis
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Both listed risks are settled by spikes whose evidence answers them, and I found no unlisted risk that breaks the design. One mismatch between the facts and the prose must be fixed: O1's `touches` leave out two of the three files that hold critical alerts. As listed, three critical alerts would get no diagnosis.

## Checked

By reading code and spike output. I ran no gates and did not touch the cluster.

- **R1**: spike 2's output shows 18 of 18 critical alerts fired with a valid `SendMessage` body and the `A2A-Version` header, and the loopback destination saved with `ZO_SSRF_ALLOW_LOOPBACK=true`, which `openobserve.hcl` sets. Spike 3 shows the calls go in list order and that a hanging call holds back what comes after it. Settled.
- **R2**: spike 1's output shows both routes side by side, each secret refused on the other route, and no history row from the second. Its control wrote a row for the first. The image version matches `hermes_version` in `services.tf`. Settled.
- **The way through the proxy, not spiked**: Hermes's `ask_diagnostician.py` already calls `/a2a/cluster-diagnostician` through its own `llm-token-proxy` with the same body and header. OpenObserve's job has that sidecar on 18080, and `openobserve` is in `agentgateway_callers`. Adding it to `cluster_maintainer_a2a_callers` makes its token and rule by the existing loops. The test alert after the deploy is enough.
- **Answering at once**: `server.Task` without a prompt already answers from code and runs no model.
- **The filter**: `reply` treats any caller outside `trusted` as Hermes, so `openobserve` gets the cause and the next step only.
- **Sending the report**: the board's proxy already allows agentgateway's host, and the sandbox reads the folder of any `*_FILE` setting. `programs_test.go` forbids the diagnostician to import the orchestrator's package, so `Reporter` has to move to a shared one, as the proposal says.
- **Decisions**: the plan agrees with ADR 0077 and with the reasons in ADR 0069, 0075 and 0076.
- **Facts**: problems, goals, kinds and `needs` match the prose. Only the `touches` do not.

## Findings

- **p1**: The prose says that each alert whose description starts with `[critical]` gets the second destination. Counting them gives 15 in `cluster-health.json`, 2 in `backups.json` and 1 in `retrieval-quality.json`. O1 lists only the first file, and plan.split reads the facts. Add the other two. Add also what the local run needs: `cmd/fakes/world.go` serves only `/webhooks/cluster-maintainer`, and the `justfile` makes a `report-secret` for the orchestrator only. The plan says that ADR 0077 and the proposal ship with the ticket, so list them as well. If the new settings are required, `images_test.py` needs them too.

## Notes

Not a finding, but the eval should pin it: what "one alert" means in the limit of four hours. `NodeDown`, `ScrapeJobMissing`, `ClusterMaintainerDown` and `AgentgatewayProviderDown` fire per label value under one name. A limit by name alone would skip a second node that goes down within four hours of the first. The filled-in text tells them apart.
