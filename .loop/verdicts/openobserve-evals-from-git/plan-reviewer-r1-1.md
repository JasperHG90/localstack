---
type: verdict
title: 'Verdict: openobserve-evals-from-git plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-evals-from-git: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T13:20:55+00:00'
slug: openobserve-evals-from-git
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spikes 3, 4 and 6 settle R1 and R2 with live evidence: adoption by name, compare-before-PUT with the mapping rules, the score config change re-pointing the scorer with no job PUT, and the guards for job POST and activation. Two gaps remain. The evals push has no ordering against the providers push it depends on for name resolution (p1). O5's facts leave out the architecture page its own text names (p2).

## Checked

- Spike 3: GET lists one row per name with a fixed entityId. A duplicate score config or scorer POST gets 409, a duplicate job POST makes a copy, PUT keeps an active job active, and activate on an active job gives 400. The evidence in stdout matches the outcome. R2 is settled.
- Spike 4: every PUT bumps the version, even an identical one. GET compares equal once the scorer is unflattened. The job pins no scorer version. Spike 6 shows that with the null and derived-field rules a second run sends no PUT, and that a real change takes the score config, then the scorer, and leaves the job the same byte for byte. R1 is settled within the stated limits: numeric config and llm_judge scorer only, which is all this ticket ships.
- services.tf: the existing pushes all use triggers_replace = timestamp() and depends_on = [nomad_job.openobserve] only. Providers come from terraform_data.openobserve_providers.
- scripts/openobserve_push_providers.sh and cli/tests/test_openobserve_providers.py exist as the plan's models. deployments/applications/openobserve/providers/bifrost_decisions.json exists with the provider name the scorer will reference. docs/how-to/add-an-llm-judge-in-openobserve.md exists.
- The 2.0 facts: O1 to O4 match the prose. O2 is the only behaviour outcome and its needs are right. O5 does not match (p2).
- The live job's filter operators (=, contains, not_contains) all fall inside the planned allow-list.

## Findings

- p1: the push resolves the provider name to an id, but nothing orders terraform_data.openobserve_evals after terraform_data.openobserve_providers. On a fresh OpenObserve, which the plan names as a goal, the parallel apply can run the evals push first, and the push fails on a missing provider. A fake-API test cannot show this. Add depends_on on the providers resource to O2.
- p2: O5's change text says 'architecture knowledge', but its touches name no .okf/architecture/ file. The facts and the prose disagree on scope.

## Notes

Datasets were not spiked for compare or adoption. A dataset that keeps getting PUT would only show as churn on the second apply, and building finds that faster than a spike would. The script reactivates a paused job on every apply because it activates any job that is not active. That looks intended, but the README should say so.
