---
type: verdict
title: 'Verdict: live-names-from-tfvars plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of live-names-from-tfvars: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-02T10:35:36+00:00'
slug: live-names-from-tfvars
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The plan works as written. One alphanumeric suffix variable rebuilds the
Bifrost provider key name, its env var and its Vault path exactly, and one
string variable replaces the shared placeholder in both Grafana files. No
test, worktree or CI path breaks on a variable with no default. The
`terraform plan` check in r3 is the right proof, and it fails safe.

## Checked

- Live Bifrost job (`nomad job inspect bifrost`, read-only, compared with a
  script that printed only true/false): the non-personal Ollama key has one
  lowercase alphanumeric suffix S. The Vault path ends `ollama-S`, the key
  name is `ollama-S`, and both the env line and the `env.` reference are
  `OLLAMA_KEY_` plus `upper(S)`. So `ollama-${v}` and
  `OLLAMA_KEY_${upper(v)}` give the original strings. Terraform's
  templatefile allows built-in functions such as `upper()` inside
  `${...}`.
- Live Grafana job: the excluded-key regex shows up twice (rule and
  dashboard), with one value of two alphanumeric names joined by `|`, in
  the same `ollama-(...)` form as the tracked placeholder `globex|acme`.
  Running `replace()` on the `file()` output is safe. The value has no quote
  or backslash, so the YAML single-quoted string and the escaped JSON string
  both stay valid. templatefile inserts variable values literally, so the
  text is not interpreted a second time.
- `cli/tests/test_bifrost_router.py:44` swaps `${[a-z_]+}` for a word and
  then calls `json.loads` on the config heredoc. An unmatched
  `${upper(x)}` stays inside a JSON string value, so the JSON still parses.
  No test checks the `ollama-work` key name, the env var or the Grafana
  regex. `test_observability_s3_clients.py` reads `alert-rules.yaml` only
  for the ScrapeJobMissing expression.
- `terraform validate` does not read tfvars, so CI (`ci.yaml` runs prek
  with no prod.tfvars) and worktrees whose old copy of prod.tfvars lacks the
  new variable still pass r1. The applications root already has several
  variables with no default.
- The primary prod.tfvars does not set either variable yet. `terraform
  plan` stops on a missing variable rather than applying anything, so the
  operator has to add them before r3. That order is safe.

## Findings

None.

## Notes

- Watch during the build, not a blocker: `bifrost.hcl:97` has the comment
  "(personal + work accounts)". If the scrub changed that word too, the
  rendered jobspec text differs from what was last applied. The repo's own
  notes say a jobspec comment edit re-registers the job. The r3 plan shows
  it if so. Re-registering a job whose parsed content is the same does no
  harm. Check the Grafana files' comments the same way.
- I could not read Terraform state (the Consul token lacks `key:read` on
  the state path), so only the operator's r3 plan can rule out text
  differences outside the four named spots.
