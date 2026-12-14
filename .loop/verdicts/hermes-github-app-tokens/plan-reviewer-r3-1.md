---
type: verdict
title: 'Verdict: hermes-github-app-tokens plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of hermes-github-app-tokens: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T12:41:28+00:00'
slug: hermes-github-app-tokens
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

The round-2 placement problem (p5) is settled. The refresher is now its own Nomad-supervised prestart sidecar task, and the Vault-token note is handled with a dedicated jwt-nomad role bound on nomad_task. Two facts still say something other than the prose. P2 is credited to the refresher support outcome, but only O6 retires the PAT (p4). O5's touches miss services.tf, which has to pass the new script into the jobspec (p6). Both are small fixes to the facts. The approach is sound, and the ticket does not need splitting.

## Checked

- The round-2 verdict and every earlier id.
- The plan's Problems, Goals and Outcomes against the prose, outcome by outcome.
- machine_roles.tf: the acme role (line 202) and the openviking_workload roles (line 494) both map nomad_task in claim_mappings. A new role with bound_claims on nomad_job_id=hermes and nomad_task=github-token-refresher has the same shape. It cannot be used by the hermes task, because each task logs in with its own JWT.
- services.tf around line 240 to 290: hermes.hcl is a templatefile, and ov_auth_proxy.py reaches the job only through the `ov_auth_proxy_script` variable.
- The plan's spike citations, which round 2 already checked (spikes 5, 6 and 8 cover the file and helper design, the lease and the refresher).

## Findings

- p1, p2, p3: resolved in round 2. They stay resolved.
- p4: still open in a new form. P2 sits on O5, a refresher whose file nothing reads until O6. The PAT keeps living and never expires until O6, so O6 should carry P2.
- p5: resolved. The separate sidecar task is supervised, and ov_auth_proxy.py is untouched.
- p6: new. O5 cannot get its script into the job without a templatefile variable in services.tf, and its touches leave that file out.

## Notes

The new role's policy only needs the github/token/hermes read. If the refresher task has no templates, it does not need nomad-workloads attached.
