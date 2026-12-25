---
type: verdict
title: 'Verdict: openobserve-bifrost-llm reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-bifrost-llm: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T09:52:06+00:00'
slug: openobserve-bifrost-llm
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. A separate `openobserve-agent` job runs o2-ai v1.2.0, pinned by its index digest alone, on jetson-orin-nano with `memory = 990`, `cpu = 1000`, no `memory_max` and no `security_opt`. A virtual key reaches only deepseek-v4.1-flash, the shared secret is written under each job's own Vault prefix, both tasks render their secrets from `vault {}` templates, and an 8004 firewall entry admits only `.29` and `.46`. Every env name the jobspec sets exists in the v1.2.0 source with the meaning the plan gives it. Gates and every eval row are green on my own stamp. One finding, which does not block: the re-rendered observability diagram now has crossing labels.

## Checked

- Gates: I ran `gate_stamp openobserve-bifrost-llm` myself. Result: green, fingerprint 1eefe10c…834f16. `just pre_commit` exit 0, `uv run --directory cli pytest` exit 0. Rows r1 to r6 passed with 1, 4, 7, 6, 1 and 4 tests. `kmctl check` in the worktree printed "all checks passed".
- Env names against the extracted v1.2.0 source (`src/config/settings.py`):
  - `O2_AI_PORT` is an AliasChoices with `PORT`, and the host defaults to 0.0.0.0.
  - `O2_INTERNAL_API_SECRET` is stripped, and `O2_REQUIRE_INTERNAL_SECRET` raises at startup when the secret is unset (`app.py:1126`).
  - `O2_DOCS_URL=""` leaves `docs_url` empty, so the docs tool returns "not configured".
  - `O2_OPENCODE_BASH_SANDBOX`, `O2_OPENCODE_GUARD_BANNER_TIMEOUT`, `O2_TITLE_GENERATION_ENABLED`, `O2_AI_GATEWAY_URL`/`ENABLED` and `O2_TOOL_API_URL` all exist as described.
  - `/health` exists. `sre-rca` returns 401 on a missing or wrong secret (`agent_setup.py:146`).
  - opencode on 127.0.0.1:4096 gets a random per-process basic-auth password, so host networking does not expose it unauthenticated to other jobs on jetson.
- Spike 9's harness env (`files/o2ai_r134.py` lines 164-186) matches the jobspec env key for key. The only differences are the port (8000 in the spike, 8004 here) and the addresses. The internal URL is derived from the port, so 8004 is safe.
- Vault: `vault_nomad_workloads.hcl.j2` grants `secret/data/<ns>/<job_id>/*`, which covers both `default/openobserve/agent` and `default/openobserve-agent/agent`. No per-job role is needed. OpenObserve's new template writes `secrets/agent.env`, which does not clash with the existing `secrets/root.env`.
- Ordering: `nomad_job.openobserve_agent` and `nomad_job.openobserve` depend on their KV writes through the `.path` references, and the agent KV write depends on the virtual key through `.value`.
- Placement: jetson had 1027 MB free and the job takes 990, leaving 37 MB for the 32 MB watcher. Neither embark nor otel-postgres has an update block that would need a second allocation. healthy_deadline is 15m and progress_deadline is 20m.
- Eval rows (lens 2): I read each test the commands run.
  - r1 checks for exactly one provider config and compares the model list for equality.
  - r2 checks the password, both KV paths and keys, and output blocks across `deployments/`.
  - r3 checks each listed fact on the jobspec after the templatefile variables are substituted. The env check compares every value exactly, and `O2_AI_PROVIDER` must be absent from the whole file.
  - r4 compares the template lines exactly, checks `env = true` and the `secrets/` destination, and checks that each secret name appears exactly once in all of `deployments/`.
  - r5 compares the full set of rules plus the host and the ssh user.
  - Each test would fail on the row's `fails_when`.
- r7 (judgment): yes. `.okf/components/openobserve.md` § The AI assistant covers each fact the row asks for:
  - the SRE Agent (System) account, its roles `SreAgent`/`o2-sre-readonly`, and that it reads logs, traces and metrics over MCP;
  - the node, port 8004, memory 990 and the settings table;
  - both auth paths (user token, then the `X-O2-Internal-Secret` secret);
  - the seccomp choice (sandbox off, default profile);
  - the egress: Bifrost, OpenObserve, loopback and `registry.npmjs.org`, with Ollama Cloud behind Bifrost.

  `.okf/nodes/jetson-orin-nano.md` lists the job (1000 MHz, 990 MB, port 8004) and its firewall rule. None of it contradicts the jobspec. The claim that the calls show under the `openobserve` agent holds, because the agent mapping keys on `bifrost.virtual_key.name`, not on a list of keys.
- Consistency: bifrost.md, placement.md, deployment-layers.md and cluster-c4.md agree with the code. The 586 MiB image size matches spike 6. No new `.tf` file was added. The comments give reasons, not narration.
- Diagram: I viewed the re-rendered `observability.drawio.png`. See f1.

## Findings

- f1 (docs, not blocking): in the observability PNG, openobserve-watcher's health-check edge and label now sit on top of the new agent edges near OpenObserve's right side. Its "Checks health of" label is stacked directly over "Hands AI questions to", and two arrowheads enter OpenObserve almost together. The cluster-c4 test passes because the box exists, but a reader can misread which job checks what. Re-route or move the agent box so the labels stand apart.

## Notes

The live checks the plan leaves for apply time still need doing: whether AI turns on without a license on the real cluster, the egress capture, and a model reply on jetson under the 96 MiB margin. The page already says an OOM kill is the first thing to check.
