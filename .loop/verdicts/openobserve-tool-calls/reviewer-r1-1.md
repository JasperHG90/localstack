---
type: verdict
title: 'Verdict: openobserve-tool-calls reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-tool-calls: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T11:19:15+00:00'
slug: openobserve-tool-calls
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. A realtime pipeline on the default traces stream passes every span through and adds one execute_tool row per tool call in the reply, up to 8. The push script creates the functions before the pipeline and updates only what differs. Every gate and eval row r1 to r7 is green on my own stamp, and I re-ran the docker row myself. The one finding is non-blocking hardening in the VRL fallbacks, so this passes.

## Checked

- gate_stamp openobserve-tool-calls: green, fingerprint c2527d20…. pre_commit, cli_tests and r1 to r7 all passed: r1 3 tests, r2 4, r3 1, r4 6, r5 18, r6 1, r7 kmctl check exit 0. I also ran r6 on its own (`-m docker -k local`): 1 passed in 24.7s.
- r1: the test checks both ends are the default traces stream, the direct in-to-out edge, and that the 8 function names are exactly tool_call_0..7. It compares the whole edge set and node set and checks for duplicate edges. A missing edge, a gap or an extra node fails it.
- r2: the test checks the placeholder appears once and that the code, with comments stripped, never reads input_messages. It parses the row literal for each required field and checks it holds no usage, model or messages key. That is enough for the row's fails_when.
- r3: the test checks the provisioner passes both files and the resource keeps triggers_replace = timestamp() and depends_on nomad_job.openobserve. services.tf passes them as args 7 and 8, matching the script's usage line.
- r4: I read the extended fake in test_openobserve_agent_mapping.py. It refuses a pipeline that names a missing function, refuses a second realtime POST, needs pipeline_id and the current version on PUT, and adds server fields and float positions on GET. The tests cover create order (8 POSTs, then the pipeline), no writes on a second run, a PUT for one edited function, a PUT for a changed pipeline with its id and version, and the password kept out of argv, stdout and stderr.
- r5: the agent mapping tests still pass against the fake, which now also serves functions and pipelines.
- r6: the test posts the git files to the production-digest image, ingests invented OTLP spans and asserts row counts of [2, 0, 8], the parent span, the session, the agent and the tool names. It also asserts the original spans are kept exactly once, the token total is unchanged, and the session listing shows trace_count 3.
- Script logic: the subset compare ignores server-added fields and works on int vs float positions (jq treats 400 == 400.0 as equal). The function compare ignores the trailing newline. The password still goes only through `curl -K -`.
- r7 and consistency: monitoring.md, the openobserve component page and draft ADR 0059 all say the tools were asked for (not run), one row per call, at most 8 per reply, and only for new spans. They match the code. kmctl check passes.
- Repo rules: no new .tf file (services.tf only). The comments state reasons, not narration. The test data is invented, with no client data. The ADR is a draft written through kmctl.

## Findings

- f1 (hardening, non-blocking): in tool_call.vrl, `to_string(call.name) ?? "tool"` never falls back, because to_string(null) returns "" in VRL. A call with no id gives every branch the same span_id, md5(span_id + ""). Bifrost always sets both fields, so nothing breaks today. Adding the index to the hash input and checking for an empty name would make the rows hold up if Bifrost's output ever changes.

## Notes

- r6 covers creating functions and the pipeline, but not whether a PUT to an existing function reaches pipelines already in the ingest cache. Watch for that the first time the VRL changes after landing.
- r8 (live, judgment) is not checkable until after the apply.
