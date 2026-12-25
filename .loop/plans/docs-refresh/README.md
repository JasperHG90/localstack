---
type: plan
title: 'Plan: docs-refresh'
description: Bring README, docs/ and .okf/ back in line with the code, replace the stale architecture PNGs with C4 Mermaid diagrams, and fix the three code leftovers the audit found.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-28T09:34:02+00:00'
slug: docs-refresh
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# docs-refresh

Relayed from: none

## Intent

The operator said the docs and README are out of date. Five read-only audits
on 2026-11-28 checked every claim in `README.md`, `docs/` and `.okf/` against
the Terraform roots, the jobspecs, `bootstrap/` and `cli/src/localstack_cli/`.
They found about 130 stale claims, clustered in five causes:

- memex is written up as running. Its job is commented out ("staged, not
  dead") in `deployments/applications/services.tf`, and its HAProxy route
  `memex.lab.orangecluster.nl` still points at `192.168.2.46:8000`, which is
  now embark.
- The ov-sync work (ov-sync-consumer as a keyless and identity-token
  workload, `local-ov-sync`, the `ov-sync` bucket, ov-carry-over) is missing
  from most pages that list workloads, roles, buckets or radxa's jobs.
- `README.md` lists half the jobs, calls Hermes the gateway (Bifrost is),
  skips installing the CLI and `localstack login` before `just init`, and
  names a pytest hook that does not exist. There is no page on installing the
  CLI, no `monitor` reference, and `docs/reference/cli-deps.md` does not say
  the `cli-v0.2.0` tag install needs `--repo-root`.
- Pages for one-shot work that is finished read as current tasks:
  `docs/how-to/carry-the-kept-trees-over-to-the-new-openviking.md` and
  `docs/how-to/connect-claude-code-to-openviking.md`. The operator chose to
  delete them; git and the ADRs keep the record. Their links in
  `docs/README.md`, `docs/how-to/call-openviking-from-the-cli.md`,
  `docs/reference/openviking.md` and `.okf/components/openviking-service.md`
  go, and `cli/tests/test_how_to_skeleton.py` drops the test that reads the
  Claude Code page. Decision records, handoffs and `.okf/log.md` keep their
  mentions as written. `docs/how-to/roll-out-vault-login-mfa.md` stays: the
  plan review found its step 4 (the ID-token TTL check that
  `deployments/infrastructure/oidc.tf` calls "EXPECTED, not measured") has
  not been run, and five code comments and `turn-off-vault-login-mfa.md`
  cite it as the order to turn MFA on. It gets only its stale claims fixed.
- The three PNGs in `docs/reference/architecture/` show MinIO, MLFlow,
  Phoenix, Promtail and old hostnames. The operator chose C4 diagrams in
  Mermaid, made with the c4-diagrams skill from
  github.com/JasperHG90/skills, to replace them. They go in
  `new:.okf/architecture/cluster-c4.md` (System Context and Container views,
  with a Depicts section) because `.okf/architecture/` holds the design as
  diagrams, and `docs/README.md` links there instead of the PNGs.

Three code leftovers the operator put in scope:

- `deployments/applications/justfile` recipes `init`, `destroy` and
  `state_rm` run `eval "$(localstack env)"` on a line of its own. `just` runs
  each recipe line in a new shell, so `terraform` never gets the tokens. They
  become shebang recipes, as `apply` already is.
- The orphaned memex edge route (acl, `use_backend` and backend in
  `deployments/infrastructure/services/haproxy.hcl`), the `MemexLogErrorBurst`
  rule in `deployments/infrastructure/services/grafana/alert-rules.yaml`, the
  Memex panel row and memex job regexes in
  `deployments/infrastructure/services/grafana/services.json` and the memex
  entry in the running-jobs regex of
  `deployments/infrastructure/services/grafana/cluster-overview.json`, and
  the hermes rule admitting `.46` on 8642 in
  `deployments/applications/services.tf` are removed. The memex staging
  comment gains "re-add the edge route" as a step. Editing `haproxy.hcl`
  re-registers HAProxy and the alert file re-registers Grafana on the next
  infrastructure apply; firewall rules only add, so the `.46` ufw rule on
  radxa is deleted by hand, and the docs say so.
- `.devcontainer/.env.example` stops shipping `VAULT_TOKEN`, `NOMAD_TOKEN`
  and `CONSUL_HTTP_TOKEN`, so pages can stop treating an injected root token
  as normal; the operator's own `.env` already has them commented out.

How anyone can tell it worked: a re-run of the same five audits finds no
claim the code contradicts, `kmctl check` passes, and the new tests below
pass.

## Problems

- P1: `README.md` and the CLI docs misstate what runs, how to install the CLI and what the hooks do
- P2: how-to, reference, explanation and `.okf/` pages describe memex as live, miss the ov-sync workloads and roles, and carry drifted counts and line numbers
- P3: two how-to pages describe finished one-shot work as current tasks
- P4: the architecture PNGs show a cluster that no longer exists and cannot be edited from the repo
- P5: three applications justfile recipes never pass the session's tokens to `terraform`
- P6: HAProxy and Grafana still carry a memex route, alert and dashboard row for a job that is not deployed
- P7: `.devcontainer/.env.example` ships root tokens, so docs treat an injected root token as the default

## Goals

- G1: A reader who follows `README.md` or any `docs/` page gets what the page says, on the cluster as it is
- G2: The design diagrams are versioned text that matches the Terraform
- G3: The edge, alerts and dashboards point at no job that does not run, and every recipe gets the session's credentials

## Outcomes

### O1: `README.md` and the CLI docs match the code, with an install how-to and a `monitor` reference
- kind: support
- goal: G1
- fixes: P1
- needs: O7
- touches: `README.md`, `docs/reference/cli-login.md`, `docs/reference/cli-deps.md`, `docs/reference/cli-read-commands.md`, `new:docs/how-to/install-the-localstack-cli.md`, `cli/src/localstack_cli/commands/env.py`, `.okf/components/localstack-cli.md`, `.okf/components/devcontainer.md`
- checked by: `cli/tests/test_how_to_skeleton.py`, `kmctl check`, the re-run audit
- seen by: operator

### O2: how-to, reference, explanation and `.okf/` pages name memex as staged, include the ov-sync pieces, and carry current counts
- kind: support
- goal: G1
- fixes: P2
- needs: O6, O7
- touches: `docs/how-to/*.md`, `docs/reference/*.md`, `docs/explanation/*.md`, `.okf/components/*.md`, `.okf/nodes/*.md`, `.okf/architecture/deployment-layers.md`, `.okf/summary.md`, `.okf/manifesto.md`
- checked by: `kmctl check`, `just pre_commit`, the re-run audit
- seen by: operator

### O3: the two finished one-shot how-to pages are deleted and nothing current links to them
- kind: support
- goal: G1
- fixes: P3
- needs: none
- touches: `docs/how-to/carry-the-kept-trees-over-to-the-new-openviking.md`, `docs/how-to/connect-claude-code-to-openviking.md`, `cli/tests/test_how_to_skeleton.py`, `docs/README.md`, `docs/how-to/call-openviking-from-the-cli.md`, `docs/reference/openviking.md`, `.okf/components/openviking-service.md`
- checked by: `kmctl check`, `git grep` for both filenames outside `.okf/decisions/`, `.okf/handoffs/`, `.okf/log.md` and `.loop/`
- seen by: nobody

### O4: C4 System Context and Container diagrams in Mermaid replace the PNGs
- kind: support
- goal: G2
- fixes: P4
- needs: none
- touches: `new:.okf/architecture/cluster-c4.md`, `new:cli/tests/test_cluster_c4.py`, `docs/reference/architecture/architecture.png`, `docs/reference/architecture/architecture.drawio.png`, `docs/reference/architecture/openviking_oidc.drawio.png`, `docs/README.md`
- checked by: `new:cli/tests/test_cluster_c4.py` asserts a titled C4Context and C4Container block, only Mermaid C4 macros, and a container for every `nomad_job` in both roots; a reviewer reads each block against the c4-diagrams skill's syntax reference and review checklist, because the auto-mode classifier refused fetching mermaid-cli; the operator's GitHub render is the final check
- seen by: operator

### O5: `init`, `destroy` and `state_rm` in the applications justfile pass the session's tokens to `terraform`
- kind: behaviour
- goal: G3
- fixes: P5
- needs: none
- touches: `deployments/applications/justfile`
- checked by: `new:cli/tests/test_justfile_env.py` asserts every recipe in both deployment justfiles that runs `localstack env` is a shebang recipe
- seen by: operator

### O6: no HAProxy route, alert rule or firewall rule points at memex while its job is commented out
- kind: behaviour
- goal: G3
- fixes: P6
- needs: none
- touches: `deployments/infrastructure/services/haproxy.hcl`, `deployments/infrastructure/services/grafana/alert-rules.yaml`, `deployments/infrastructure/services/grafana/services.json`, `deployments/infrastructure/services/grafana/cluster-overview.json`, `deployments/applications/services.tf`
- checked by: `new:cli/tests/test_memex_staged.py` asserts that while `nomad_job.memex` is absent, `haproxy.hcl`, `alert-rules.yaml`, `services.json`, `cluster-overview.json` and `local.firewall_rules` do not name memex outside comments or its route; `scripts/tf_validate.sh`; `terraform plan` on both roots shows only HAProxy, Grafana and the firewall null_resource changing
- seen by: operator

### O7: `.devcontainer/.env.example` ships no tokens
- kind: support
- goal: G1
- fixes: P7
- needs: none
- touches: `.devcontainer/.env.example`
- checked by: `new:cli/tests/test_env_example.py` asserts the example sets none of the three token variables; O1 and O2 then reword the pages that assume an injected root token
- seen by: operator

## Could invalidate this plan

- none
