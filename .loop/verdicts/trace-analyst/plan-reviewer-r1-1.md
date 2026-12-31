---
type: verdict
title: 'Verdict: trace-analyst plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of trace-analyst: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T11:23:47+00:00'
slug: trace-analyst
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, and the three listed risks are settled. Three things must change in the plan first: the rule on masked rows rests on a flag that does not do what the plan says, the touches leave out files the report cannot arrive without, and the memory of the operator's choices has no source. All three are revisions, not a rethink.

## Checked

- R1: read spike 1, its output and its script. The slowest query took 1.3 s, over one weekday with one query at a time. That answers the risk.
- R2: read spike 2 and both its scripts. The trial used the same model and a digest made by code, and the operator read the report. That answers the risk.
- R3: the operator's acceptance is in the ticket's ledger, for this model by name. The embeddings that the memory needs run on embark, on the cluster's own Jetson, so they send no trace text outside.
- Unlisted risk, whether the filter for copied text would withhold a normal report: I ran an approximate port of the diagnostician's copy check over the trial report and the trial digest, which are still in the scratch folder. It withheld 0 of 6 paragraphs, against the 90 samples and also against the whole digest. This is one report and a port, not the Go code.
- Unlisted risk, whether the secret filter would refuse a trace id: no pattern in `internal/secrets/secrets.go` matches a bare 32-digit hex id.
- Own calls: tool rows have no `gateway_caller`, but `gen_ai_agent_name` holds the caller (`agent_mapping.json`), so they can be left out.
- Board: 1958 MB of memory, and three programs with their proxies peaked at 28 MiB. A second Grafeo graph fits.
- Read the code of the memory, the filter, the alerts, the schedule, the Dockerfile, the three compose files, the playbook, `programs_test.go`, the gateway and Hermes config, and ADRs 0069 and 0077. No live service was queried.

## Findings

**p1: the rule on masked rows.** The plan masks each row and leaves out rows with `gateway_masked = 'true'`. `tool_calls.sql` writes the `execute_tool` rows with a fixed list of columns, and `gateway_masked` is not one of them. In the trial digest every tool argument and error sample came from those rows, so the rule skips the text that goes to the model. On chat rows the flag is set again on every later call of a chat that holds one old secret. `.okf/components/openobserve.md` says so, and calls the flag "no use" for the dataset feeder for that reason. Applied to the counts, it would silently drop whole sessions, often the longest ones, and the report would give wrong totals. The plan should say that the counts include masked calls, and how a sample from a masked call is left out, for example through `reference_parent_span_id`, or that the program's own masking is the only protection there. In that case it needs the gateway's full pattern list: `internal/secrets` only detects, and knows fewer formats.

**p2: the touches.** plan.split reads these facts. Missing for O1:

- `deployments/applications/services/agentgateway/gateway.yaml`. Each webhook of Hermes has its own route there with an exact path, and the board reaches Hermes only through it.
- `deployments/applications/services/hermes.hcl`, which gives Hermes the secret of each route.
- `applications/cluster-maintainer/internal/orchestrator/schedule.go`. The prose reuses its loop, but `programs_test.go` forbids a program to hold another agent's package, so it has to move as `memory.go` does.
- `applications/cluster-maintainer/Dockerfile`, `compose.yaml` and `compose.live.yaml`. The board file goes on top of the other two, and the image is built from the first.

Missing for O2: the decision record itself, as a `new:` file under `.okf/decisions/`.

**p3: the operator's choices.** The prose says the agent remembers which improvements the operator took or refused, so that a report does not repeat itself. The report is delivered with `deliver_only` and without `mirror_to_session`, so Hermes does not know it, and a reply on Telegram goes to Hermes. The only way in is A2A, and the plan does not say that the agent there knows the report it sent, so "I took the second one" points at nothing. The same standing problem would then come back every day. The plan should say where the operator answers, and that code keeps the sent reports and shows them to the next run and to the A2A conversation. O1's change should name the memory, since the operator asked for it and no outcome lists it.

## Notes

- `_llm_scores` is a log stream, so the login needs a `logs:` grant beside `traces:default`.
- `remember` as written wants a log line as evidence and refuses text copied from an earlier message. Both get in the way of saving a choice of the operator, so p3 touches the shared package too.
- One ticket is the right size. The daily report and the questions over A2A could ship apart, but they share the program, the login and the memory.
