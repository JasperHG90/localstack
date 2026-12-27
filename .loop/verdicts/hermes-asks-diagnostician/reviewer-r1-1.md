---
type: verdict
title: 'Verdict: hermes-asks-diagnostician reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-asks-diagnostician: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-27T06:24:09+00:00'
slug: hermes-asks-diagnostician
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks: one tool, one fixed address, upstream's open A2A client off, tool limits above the longest diagnosis. I found no defect that must come back to me. Three small fixes: keep the text of a JSON-RPC error, correct the comments on 570 seconds, and list the plugin as a source of the Hermes page.

## Checked

- Gates: I did not rerun the full gates. I read the stamp for fingerprint 92551e353df6: green, no cached result, for pre_commit, cli_tests, r1, r2 and r5. I reran the command of r2, which includes r1's test file (37 passed), and `kmctl check` (all checks passed).
- r1: read the test. It runs the shipped source against a real local HTTP server and asserts path, version header, method, question, answer and that an extra `url` argument changes nothing. I also ran the handler against six odd replies of my own. A rejected task keeps its text. A JSON-RPC error does not (f1). A null result, a part without text and a cut-off body raise, and Hermes's tool registry turns any exception into an error for the model (tools/registry.py, dispatch), so nothing crashes.
- r2: read the test and the job. Mount, copy, enablement, both limits and `disabled_toolsets` are asserted. In Hermes's v0.23.4 source, disabled toolsets are subtracted last, and the cron scheduler adds `agent.disabled_toolsets` over a job's own list. All client tools register under the toolset `a2a`, and the inbound platform registers separately, so Hermes's A2A server keeps working. The two `timeouts.tools` keys are the ones tool_executor.py reads. A long call refreshes the activity clock, so the inactivity timeouts do not cut it.
- r3: cannot be checked before the apply. It stays open for after the merge.
- r4, by reading: llm-gateway.md says to ask Hermes on Telegram, and hermes.md says why upstream's tools are off. Both match the source and spikes 1 and 2.
- Address and rights: the sidecar adds the Vault token, and the gateway lets `hermes` call the diagnostician only. The diagnostician's replies (server.go) are text parts in the shapes the tool reads.
- setup.sh: `/opt/data/plugins` exists before the copy, and the old folder is removed first.
- The extra file ask_diagnostician.yaml, not in the plan's touches: acceptable. The repo's own gate requires it, and it is loaded the way plugin.yaml already is.
- No client name, ticket id or email address in the diff.

## Findings

- f1: `json.load(response)["result"]["task"]` turns a JSON-RPC error into `KeyError('result')`. Pass on the reply's `error.message`, and let the test give the error a message and assert it. Not blocking: the model is still told that the call failed, and the fix is a line or two.
- f2: ask_diagnostician.py:14 says 570 is what the gateway waits, and config.yaml:32 says a diagnosis may take 570. The gateway's HAProxy backend waits 600 (.okf/components/agentgateway.md) and `RunTimeout` in the diagnostician's server.go is 8 minutes. The values are fine. Say that 570 is this tool's own wait, above the diagnostician's 8 minutes and under the edge's 600 seconds.
- f3: add ask_diagnostician.py to `sources` in .okf/components/hermes.md.

## Notes

- The r2 test does not assert the templates' destinations (`local/ask_diagnostician/__init__.py` and `plugin.yaml`). They are right in this tree.
- r3 needs a question on Telegram after the apply.
