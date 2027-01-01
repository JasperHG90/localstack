# OpenObserve evals

This folder defines OpenObserve's score configs, scorers, eval jobs, datasets
and prompt folders. Every apply of the applications root runs
`scripts/openobserve_push_evals.sh` (`terraform_data.openobserve_evals` in
`services.tf`), which makes OpenObserve match these files. Edit a file here,
not in the UI: the next apply undoes a UI edit.

One JSON file per object, in the folder for its kind. Files name each other
and never hold an OpenObserve id. The script looks each name up and sends the
id in its place.

## `score_configs/`

What shape of score a scorer returns.

| Key | Meaning |
|---|---|
| `name` | Unique name. Scorers point at it. |
| `dataType` | `numeric`, `boolean` or `categorical`. OpenObserve cannot change it once created, so the push refuses a file whose `dataType` differs from the stored one. |
| `description` | What the score means. |
| `numericRange` | `{"min": 0, "max": 1}` for a numeric score. |

## `scorers/`

An LLM judge that produces a score.

| Key | Meaning |
|---|---|
| `name` | Unique name. Eval jobs point at it. |
| `description` | What it judges. |
| `type` | `llm_judge`, the only type the push supports. |
| `scoreConfig` | The `name` of a file in `score_configs/`. |
| `provider` | The name of a model provider, such as `agentgateway decisions` for `ollama/clef:27b` (see `../providers/`). |
| `templateFile` | A text file beside the JSON holding the judge's prompt, with each input as `{{input}}`, `{{output}}` and so on. |
| `params` | Judge settings: `model` (the provider's default when absent), `temperature`, `output_parsing` (`structured`), `include_reasoning`. The script adds the provider's id. |

A decision model such as clef answers with a yes-probability, so its score is
the probability that the answer to the template's question is yes, and its
reasoning only repeats the number.

## `eval_jobs/`

Which spans to score, how often, and with which scorers.

| Key | Meaning |
|---|---|
| `name` | Unique name. |
| `description` | What it scores. |
| `stream`, `streamType` | Where the spans are: `default` and `traces`. |
| `targetScope` | `span`, `trace` or `session`. |
| `filterCondition` | Which spans qualify: a `group` of `condition`s, each a `column`, an `operator` and a `value`. |
| `scorers` | A list of `{"name": ..., "inputMapping": {...}}`. `name` is a file in `scorers/`. `inputMapping` fills each template variable from a span field, as in `{"input": "{{gen_ai_tool_call_arguments}}"}`. |
| `samplingMode`, `samplingValue` | `rate` and a fraction: `0.1` scores one span in ten. |
| `paused` | Optional. `true` keeps the job but stops it scoring. |

The filter allows the operators `=`, `!=`, `contains` and `not_contains`.
Before it writes anything, the push refuses any other operator, a condition
with no operator, an empty group, and a node that is neither a `group` nor a
`condition`. OpenObserve stores an
unknown operator without complaint and then scores every span.

## `datasets/`

A named set of items to evaluate against later. Only the definition is here;
the items are data, added from traces in OpenObserve. Nomad job
`openobserve-dataset-feeder` fills `viking_search_calls` with every OpenViking
tool call, `guard_prompts` with the prompts llm-guard scored, and
`loop_judgements` with the judgements loop harnesses ask through agentgateway.

| Key | Meaning |
|---|---|
| `name` | Unique name. |
| `description` | What the items are. |
| `tags` | A list of labels. |

The trace analyst fills `analyst_items` itself, when the operator asks it for an
experiment. Each item is a whole copy of a real call. Calls that held a known
form of secret are left out. **Treat every copy as permanent.** OpenObserve only
hides an item you delete: the text stays in the database, in older versions of
the dataset and in the results of experiments that used it. The analyst
therefore counts deleted items too, and stops at 200.

## `prompt_folders/`

A folder of saved prompts. The push only makes a missing folder. It never
changes one, and never touches the prompts inside.

| Key | Meaning |
|---|---|
| `name` | Unique name. |
| `description` | What the prompts are for. |

The trace analyst saves the prompts of its experiments in `analyst`. Its score
configs, scorers, experiments and prompts are named `analyst_...` and have no
file here, so do not use that prefix for a file.

## The shadow guard

Both jobs are paused since 2026-12-21: llm-guard now checks prompts at the gateway.
When on, the `guard_*` files score every model call for harmful content, secrets and prompt
injection, and block nothing. They read `guard_input` and `guard_output`, span
fields that hold one message each. See "The shadow guard" in
`.okf/components/openobserve.md`.

## What an apply does

1. Checks every file before the first write: names unique per kind, every
   name a file points at exists, every filter operator allowed, every
   provider exists in OpenObserve. A failed check stops the apply and changes
   nothing.
2. Creates an object whose name OpenObserve does not hold, and updates one
   whose stored fields differ from the file. It sends nothing for an object
   that already matches, because every update creates a new version in
   OpenObserve.
3. Points a scorer at its score config's latest version, so a changed score
   config also updates its scorers.
4. Activates every eval job that is not active, so a job paused in the UI is
   turned back on. To stop a job, set `"paused": true` in its file.

It never deletes an object that has no file.
