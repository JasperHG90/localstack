---
type: verdict
title: 'Verdict: cluster-maintainer-split plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of cluster-maintainer-split: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-25T11:10:24+00:00'
slug: cluster-maintainer-split
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: the module builds on the hooks' Go, and splitting it into two programs is sound. The plan needs three small revisions before it is built. Its goal claims more than its outcomes deliver, because Hermes can both ask for a diagnosis and write to GitHub. Moving the code also drops the maintainer's block on editing itself. One outcome names the wrong problem, and one promised piece of work has no outcome.

## Checked

- Listed risk: spike:cluster-maintainer-split/1 answers it. Its stdout shows gofmt, vet and the tests passing on Go 1.27.4 with and without cgo. Its README states that the grafeo-tagged files are not covered, and the plan says so too.
- Read the plan, the draft eval rows, the sibling plans, and PR 23's main.go, agent.go, server.go, hermes.go, maintainer.go, api.go, tools.go, repo.go, the graph files, most of the tests and the start of memory.go.
- Ran every pattern of PR 23's components.yaml against this checkout. All 23 components resolve to one version, so the pin test can be ported once its relative path is fixed.
- `.pre-commit-config.yaml` already has two Go hooks of the shape O4 needs.
- Read Hermes's config and its GitHub permission set in Terraform. I did not check which repositories the GitHub App is installed on.

## Findings

- **p1**: `machine_roles.tf` lines 682 to 686 give Hermes `contents: write` and `issues: write`, and `hermes/config.yaml` enables a GitHub MCP server that uses that token. With O3, a diagnosis built from private logs reaches an agent that can publish. The operator allowed Hermes to ask for a diagnosis, so O3 can stay. Narrow G1 and P2 to what this ticket delivers (the maintainer cannot reach the logs, directly or through another agent), and put the remaining Hermes path to the operator as a risk to accept or to close in a named ticket.
- **p2**: `editable()` refuses `.okf/prototypes/cluster-agent/` with the stated reason that the agent must stay off its own code, and then allows everything under `applications/`. Say in the plan that the blocked prefix becomes `applications/cluster-maintainer/`, and add a check to the eval. The later write-limits ticket does not list this gap, so it would not catch it.
- **p3**: give O4 a problem of its own (nothing gates the new module), or fold it into O1. Add the Grafeo test recipe to an outcome, with the justfile in its touches.

## Notes

Not findings, for the builder:

- The rows call `just maintainer_go_test`, which does not exist yet. `scripts/go_named_tests.sh` is fixed to ov-sync-consumer and one package, so it cannot be reused unchanged.
- In PR 23 the maintainer keeps its conversations in the shared memory. Row r2 forbids it MEMORY_DIR, so it needs in-process conversations or none.
- Row r5 passes trivially if the maintainer's callers file just omits Hermes. Refusing the name even when it is listed is stronger.
- The pin test reads files under `deployments/` and `bootstrap/`. A hook limited to the module's folder will not run on a commit that moves a pin, though `just pre_commit` will.
