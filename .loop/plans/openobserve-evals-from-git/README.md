---
type: plan
title: 'Plan: openobserve-evals-from-git'
description: Keep OpenObserve's AI eval objects (score configs, scorers, eval jobs, datasets) in git and push them by name on every apply of the applications root.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:14:15+00:00'
slug: openobserve-evals-from-git
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-evals-from-git

Relayed from: none

## Intent

The operator built an OpenObserve AI eval by hand through the API: score
config `viking_search_hit` (numeric 0..1), an LLM-judge scorer
`viking_search_hit` on provider `Bifrost decisions` (systemone,
`ollama/clef:27b`, defined in
`deployments/applications/openobserve/providers/bifrost_decisions.json`)
that asks whether at least one returned OpenViking search result is
relevant to the query, eval job `[TEST] viking_search relevance` on the
`default` traces stream, and dataset `viking_search_calls`. None of it is in
git, so a wiped volume or a UI edit loses it, and a new eval means more
hand-written curl.

This ticket moves the four objects into files under
`new:deployments/applications/openobserve/evals/README.md` and its sibling
folders, and adds `new:scripts/openobserve_push_evals.sh`, run by a new
`terraform_data.openobserve_evals` in `deployments/applications/services.tf`
(no new `.tf` file, per `.claude/rules/terraform-file-layout.md`) on every
apply. It follows `scripts/openobserve_push_providers.sh`,
`scripts/openobserve_push_alerts.sh` and
`scripts/openobserve_push_genai_settings.sh`: SSH tunnel, root login from
Vault on stdin, health wait, validate every file before the first write,
find each object by name, POST a missing one, PUT a changed one.

Files cross-reference each other by name, never by id: a scorer names its
score config and its provider, an eval job names its scorers. The script
resolves names to ids at push time, so no live id lands in git and the same
files rebuild a fresh OpenObserve.

The outcome that shows it worked: `terraform apply` of the applications root
adopts the four live objects by name, a second apply with no file change
sends no PUT, and the eval job keeps scoring only `viking_search` spans.

### API facts (OpenObserve Enterprise v1.2.0, verified live by the operator)

- Score configs: `GET`/`POST /api/default/score_configs`,
  `PUT /api/default/score_configs/{entityId}`. Create body
  `{name, dataType, description, numericRange: {min, max}}`; the PUT body
  refuses `dataType` with 422 (spike:openobserve-evals-from-git/3). Answers
  carry `id` and `entityId`. Score configs are versioned. A second POST with
  an existing name answers 409.
- Scorers: `GET`/`POST /api/default/scorers`, `PUT /api/default/scorers/{entityId}`
  (the row `id` gives 404, spike:openobserve-evals-from-git/3). GET flattens
  the create body: `scorer.type` comes back as `scorerType`, and `template`,
  `producesScoreConfig*` and `params` sit at the top level
  (spike:openobserve-evals-from-git/4).
  Create body `{name, description, scorer: {type: "llm_judge", template,
  producesScoreConfigId, producesScoreConfigVersion, params: {provider_id,
  temperature, output_parsing: "structured", include_reasoning}}}`. The
  scorer points at the score config by `entityId` and version, and at the
  provider by provider id.
- `POST /api/default/scorers/test` with `{name, scorer: {...},
  inputVariables: {input, output}}` returns `valueNumeric`. clef returns a
  yes-probability; its reasoning is boilerplate.
- Eval jobs: `GET`/`POST /api/default/eval_jobs`,
  `PUT /api/default/eval_jobs/{id}`, `POST /api/default/eval_jobs/{id}/activate`
  and `/pause`. A new job starts in `draft` and must be activated. A job
  names its scorers by scorer `entityId`, and its `inputMapping` is keyed by
  scorer `entityId`; it pins no scorer version. A second POST with an
  existing job name answers 200 and makes a duplicate, so the script never
  POSTs a job whose name exists. PUT keeps an active job active; activate on
  an active job answers 400, so the script activates only a job that is not
  `active` (spike:openobserve-evals-from-git/3).
- Danger: `PUT eval_jobs` accepts an unknown filter operator with 200, and
  an unknown operator makes the filter match every span (it scored
  unrelated spans live). The script must check every operator against an
  allow-list (`=`, `!=`, `contains`, `not_contains`, the ones seen working)
  before any write.
- Datasets: `GET`/`POST /api/default/datasets` with `{name, description,
  tags}`, `PUT /api/default/datasets/{id}`.
- Live ids today, for the adoption check only (they must not go into the
  files): score config entityId 7538223771384020993, scorer entityId
  7538223874157051905, eval job 7538223902053367808, dataset
  7538223875306291200, provider `Bifrost decisions` 7537605513240903680.

The eval job today: `targetScope` span, `filterCondition` v2 AND of
`gen_ai_operation_name = execute_tool`, `gen_ai_tool_name = viking_search`,
`gen_ai_tool_call_result contains "results"`, `gen_ai_tool_call_result
not_contains persisted-output`; `samplingMode` rate 0.1; `inputMapping`
input=`{{gen_ai_tool_call_arguments}}`, output=`{{gen_ai_tool_call_result}}`.

### Non-goals

- The dataset's items. They are data; git holds only the definition.
- The feeder that copies judged spans from `_llm_scores` into the dataset
  as a Nomad periodic job. The operator registers it as a separate stub.
- Deleting objects that exist live but have no file. Like the other pushes,
  this one creates and updates only.

## Problems

- P1: The score config, scorer, eval job and dataset exist only in OpenObserve, so a wiped volume or UI edit loses them and a new eval needs hand-written API calls
- P2: OpenObserve stores the live ids that link scorer to score config and provider and eval job to scorer, so files cannot carry those links as they are
- P3: `PUT eval_jobs` accepts an unknown filter operator and then matches every span, so a typo in a file would score unrelated spans
- P4: Nothing tells an operator how to write an eval as files: the fields per kind, the name references, what the push does and which operators are allowed

## Goals

- G1: Every apply of the applications root makes OpenObserve's eval objects match the files under `deployments/applications/openobserve/`, without churn when nothing changed
- G2: A file with a bad filter operator or a dangling name reference never reaches OpenObserve
- G3: An operator can add an eval by writing files, without reading the script

## Outcomes

### O1: The four live objects are files under the evals folder, linked by name
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/openobserve/evals/score_configs/viking_search_hit.json`, `new:deployments/applications/openobserve/evals/scorers/viking_search_hit.json`, `new:deployments/applications/openobserve/evals/eval_jobs/viking_search_relevance.json`, `new:deployments/applications/openobserve/evals/datasets/viking_search_calls.json`
- checked by: a test in `new:cli/tests/test_openobserve_evals.py` that loads each file, finds no numeric id field, and finds every scorer's score config and provider name and every job's scorer name among the files
- seen by: nobody

### O2: A push script creates or updates each object by name, resolving names to ids, and sends no PUT when stored matches file
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O1, O3
- touches: `new:scripts/openobserve_push_evals.sh`, `deployments/applications/services.tf`
- checked by: tests in `new:cli/tests/test_openobserve_evals.py` that run the script against a fake API (as `cli/tests/test_openobserve_providers.py` does) and assert POST on an empty store, adoption of existing objects by name, ids resolved in bodies, a new job activated, and no PUT on a second run with unchanged files; and a test that `terraform_data.openobserve_evals` has `depends_on` naming `terraform_data.openobserve_providers`, so on a fresh OpenObserve the evals push runs after the `Bifrost decisions` provider exists
- seen by: operator

### O3: The push validates every file before the first write and refuses an unknown filter operator or an unresolved name
- kind: support
- goal: G2
- fixes: P3
- needs: O1
- touches: `new:scripts/openobserve_push_evals.sh`
- checked by: a test that gives the script an eval job with operator `like` (and one naming a missing scorer) and asserts a non-zero exit with no write request in the fake API's log
- seen by: operator

### O4: The evals folder has a README that documents each kind's file format, name references, the push and the operator allow-list
- kind: support
- goal: G3
- fixes: P4
- needs: O1, O3
- touches: `new:deployments/applications/openobserve/evals/README.md`
- checked by: a test that the README exists, names each of the four kinds, lists each operator in the script's allow-list, and mentions every top-level key the four example files use; the README also says an apply activates a job that is not `active`, so a job paused in the UI is turned back on
- seen by: operator

### O5: The component page and the how-to describe evals as code
- kind: support
- goal: G3
- fixes: P4
- needs: O2
- touches: `.okf/components/openobserve.md`, `docs/how-to/add-an-llm-judge-in-openobserve.md`
- checked by: `kmctl check` and `cli/tests/test_how_to_skeleton.py` pass
- seen by: operator

## Could invalidate this plan

- R1: A PUT of an unchanged score config or scorer may still bump its version, and the scorer pins `producesScoreConfigVersion` while the eval job may pin a scorer version. If every apply bumps versions, the job keeps scoring against an orphaned version or must be rewritten each apply. Spiked: every PUT bumps the version, even an identical one, so compare-before-PUT is required; GET returns the create fields comparably once the scorer's flat shape is mapped back; a score config change is followed by a scorer PUT with the new `producesScoreConfigVersion`, and the eval job, which pins no scorer version, needs no PUT (spike:openobserve-evals-from-git/4). The changed claim holds (spike:openobserve-evals-from-git/6): mapping each GET row back to the file's shape, dropping server fields, treating a null field as absent on both sides, and dropping the scorer's derived `referenceBased` and `variables`, a second run compares all three objects unchanged and sends no PUT; a real score config change is caught, the scorer re-points, and the eval job stays byte for byte the same. The script must keep both mapping rules; tried on a numeric config and an llm_judge scorer only.
- R2: Adopting the live objects by name assumes GET lists each object once by name (or lets the script pick the latest version), and that a PUT of an active eval job keeps it active. If GET returns one row per version, or PUT drops the job to draft, the push must recreate or reactivate instead, which changes the script's shape. Spiked: GET lists one row per name at its latest version with a fixed `entityId`, and PUT keeps an active job active; two guards follow, no POST for an existing job name and no activate on an active job (spike:openobserve-evals-from-git/3). Settled.
