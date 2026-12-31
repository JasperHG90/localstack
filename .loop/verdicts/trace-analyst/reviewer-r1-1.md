---
type: verdict
title: 'Verdict: trace-analyst reviewer round 1'
description: 'reviewer verdict for round 1 of trace-analyst: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T14:08:31+00:00'
slug: trace-analyst
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does most of what the plan asks. The stamp is green on this tree, the credentials are separate, the masking comes before every cut, and the diagnostician's code moved without a change in behavior that I could find. Two faults in the report filter need another round: it withholds the analyst's own findings after a recall (f1), and it lets any long hex string from a trace through as a trace id (f2). The other five are small.

## Checked

- **Gates.** `gate_stamp trace-analyst`: green, fingerprint 19aaf91b34af..., both gates and all 36 rows with a command, none cached.
- **Code.** Read all of `internal/analyst`, `internal/memory`, `internal/shown`, `internal/schedule`, `internal/report`, `internal/server`, `cmd/analyst`, and the diff of the diagnostician and orchestrator. Compared the old `memory.go` with the new one: the queries, limits, refusals and tool texts are the same, apart from one sentence in the schema of `about`.
- **Tests behind the rows.** Read the Go and Python tests for r1 to r36 against each `fails_when`. In a scratch copy I made eight mutations. Five were caught: no masking, no noting of shown text, no noting of earlier answers, unescaped filters, and local time instead of UTC. One did not apply, because my pattern matched nothing. One removed a second guard on the window length, which the caller also bounds. The last is f6.
- **Probes in the scratch copy**, with the package's own fakes. They showed f1, f2 and f7.
- **Leaks.** The error text of OpenObserve is dropped before the model or the log gets it. The log holds the SQL with filter values the model chose, and the board ships no logs. The analyst's A2A answer is unfiltered, and only `operator` can get it. Evidence in a remembered fact may hold trace text word for word, as with the diagnostician.
- **Credentials.** The analyst gets its gateway key, its OpenObserve login, its callers file and its report secret, and no other program gets them. The grants are the two in r27.
- **Deployment parts.** Ports, container addresses, hosts, routes, secret paths, variable names and the caller name agree across compose, playbook, Terraform, Hermes and the gateway. Hermes's job refers to the new secret's resource, so Terraform makes the secret first.
- **r37 (judgment): holds.** The record gives the reason, three rejected alternatives, the permission of 2026-12-31, the limit to known formats and RFC 2119 requirements. One sentence in it is false: f3.
- **r38 (judgment): holds.** The README with both diagrams, the node page, the C4 page and the how-to show the analyst as built. None says three agents run there or that a Telegram reply reaches the analyst.
- **Not checked.** The real board, emulated riscv64, a Terraform plan, and any query on the live OpenObserve. The query with `ROW_NUMBER()` differs from what the spikes ran, and I found no record of it running on the live server. I did not repeat `just test-local` or `just test-sandbox`.

## Findings

- **f1, blocking.** With a stored fact whose evidence reads "viking_search failed 12 of 400 calls because the index was missing, trace ...", the model recalled it and reported "viking_search failed 31 of 500 calls because the index was missing again". The operator got only "A part is withheld". The tool description asks for evidence in this form, so a recurring problem is the likely case. By reading, `remember` with `replaces` after a recall has the same problem. TestANormalTraceReportPasses covers a repeated finding but no recall. The fix must still stop evidence that does hold trace text, so I want to see it.
- **f2, blocking.** `ids.add(question)` reads the whole digest text. With a tool result that held a made-up 32-digit hex string, a report that called it a trace id went out unchanged. An unknown hex key matches no masking pattern and is one word, so this filter was the last thing that could stop it. Take the ids from the `trace_id` columns, and from the kept reports if you want those to pass.
- **f3.** `llm.policies.guardrails` in `gateway.yaml` has the scope `messages` and no exception by caller, and `docs/reference/llm-gateway.md` says "for every caller and model". The program's own masking is still needed: it runs before text is cut, and the gateway skips embedding calls. Say that instead. The plan and row r37 use the words "only protection" too, so keep a sentence that satisfies r37, for example that it is the only protection to count on.
- **f4.** From the configuration, not measured on live data. `frontendPolicies.tracing` covers all routes. Calls refused with 401 seem to lack `gen_ai_operation_name`, so a filter on that column would lose them. Filter on the path, or say in the digest and the tool description what the count holds.
- **f5.** Correct the description. The panel on reports counts the orchestrator's only.
- **f6.** Let the fake return at most `s.size` rows for that query too.
- **f7.** A made-up refusal was saved in a daily run. Code cannot tell a real decision from a false one by its text, but it knows whether the run is a report or a conversation. Refuse or mark such facts in a report run, or name the risk in the ADR.

## Notes

- A short tool error is a whole line of three words, so a finding that names "error permission denied" is withheld. That is the documented rule and the safe side, but short errors are common here. Watch the first reports for it.
- Names of tools and sessions are not counted as shown text, up to 120 characters each. Row r11 needs names to pass.
- The how-to applies the infrastructure root first, so Prometheus scrapes port 8082 before the board serves it. `ClusterMaintainerDown` is critical and will probably fire once for the analyst, and start a diagnosis, until the playbook has run.
