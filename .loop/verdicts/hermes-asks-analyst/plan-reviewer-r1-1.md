---
type: verdict
title: 'Verdict: hermes-asks-analyst plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-asks-analyst: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T07:50:15+00:00'
slug: hermes-asks-analyst
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works as written. No open risk would break the plan. Three points for the build are under Notes. The first one the operator should read before accepting the new decision record.

## Checked

By reading code and spike records. I ran no gates and no new spike.

- Risk 1, who started the turn: spike hermes-guard-automatic-turns/2 separated 19 kinds of typed turn from 12 automatic ones on Hermes 1.1.2. `turn_problem()` in `mac_tools_guard.py` already uses that rule. A turn resumed after a restart was not seen in the spike. By its reading of the source, such a turn is marked internal, so it is refused.
- Risk 2, loading the tool: spike hermes-asks-diagnostician/2 showed it on Hermes 0.23.4, not 1.1.2. `ask_diagnostician` uses the same mechanism in the current configuration. The planned question after the deploy covers the rest.
- Way around the guard: the sandbox may reach only ports 1934 and 1936 on the Mac (`sandbox.yaml.j2`), so a shell there cannot call the token sidecar on 8093.
- Gateway: route callers, tokens and the program's callers file all derive from `cluster_maintainer_a2a_callers`, so adding `hermes` to `analyst` gives it a token of its own.
- Analyst: it has no check that limits it to `operator`, sets no `Reply` filter, so the whole answer comes back, and keys conversations by caller and context id. A run may take 8 minutes, below the 570 seconds the sibling plugin waits.
- Problems, goals and outcomes match the prose.

## Findings

None.

## Notes

- ADR 0086 made the analyst a separate program because Hermes can publish on GitHub and text in a trace could steer it. The plan names only the route requirement as replaced. The guard limits who asks, not what the answer does afterwards: the answer stays in the chat's context, where Hermes has GitHub tools and a shell, and later automatic turns in that chat can read it. The new record must state this under the risks it accepts, so that the operator accepts it knowingly. ADR 0081 accepts the same kind of risk for mail.
- Deploy: after the Terraform apply, the `configure_cluster_maintainer.yml` playbook must run again. The analyst reads its callers file only at start, so until then it answers Hermes with 401.
- The guard must also match the new tool's name inside `tool_call` arguments, as it does for `session_search`, because Hermes runs plugin tools through that wrapper too.
