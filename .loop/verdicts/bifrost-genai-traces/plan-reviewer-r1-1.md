---
type: verdict
title: 'Verdict: bifrost-genai-traces plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of bifrost-genai-traces: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T18:55:17+00:00'
slug: bifrost-genai-traces
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

R1 is settled. spike:bifrost-genai-traces/1 shows Bifrost 2.7.0's otel plugin exporting gen_ai spans over gRPC and HTTP to Alloy on loopback, and OpenObserve's LLM Insights query returning the call. One risk the plan does not list could still break it: whether a plugin added to config.json takes effect when Bifrost already has a populated Postgres config store. The spike did not test that, and one more spike can answer it before building.

## Checked

- Spike 1's README, run.json, stdout and spike.py. Exit 0, 26 spans per call, 2 of them with gen_ai fields, plugin status active, no Alloy warnings. spike.py starts Bifrost fresh each run with no Postgres config store, which the README lists among its limits.
- `deployments/applications/services/bifrost.hcl`. It uses network_mode host on radxa, a Postgres config_store, and a comment saying config.json merges only partly into the store.
- `deployments/infrastructure/services/alloy.hcl`. It is a system job, so it runs on radxa, with a loopback OTLP receiver on 4319/4320 and an OpenObserve otlphttp exporter already in place.
- facts.json against the prose. The single behaviour outcome O1 matches the intent, needs none is correct inside this ticket (the cross-ticket dependency is in depends_on), and touches covers the job file.

## Findings

- p1 (premise, blocking): the spike used a fresh config store, so it does not show that a plugins entry in config.json takes effect against the existing Postgres store. If it does not, the plugin has to be set outside Terraform and O1's config test checks nothing real. Next step: a spike that boots Bifrost 2.7.0 on Postgres without plugins, then restarts it with the otel entry added, and checks for plugin status active and spans at Alloy. If the file is ignored, the plan needs a different way to deliver the plugin.

## Notes

The spike covered non-streaming calls only. Whether streaming chat calls also produce gen_ai spans can be checked during the build and does not need to be a finding. Prompt and response text (gen_ai_input_messages/output_messages) will land in OpenObserve. The builder may want the plugin's content settings for that, but it does not break the plan.
