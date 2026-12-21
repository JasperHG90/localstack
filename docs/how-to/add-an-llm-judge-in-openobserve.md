---
description: "Write an OpenObserve LLM-judge scorer that scores through the lab's LLM gateway, and test it before saving."
stale_after: 2027-03-11
sources:
  - resource: deployments/applications/openobserve/providers/agentgateway.json
  - resource: deployments/applications/openobserve/providers/agentgateway_decisions.json
  - resource: scripts/openobserve_push_providers.sh
  - resource: scripts/openobserve_push_evals.sh
  - resource: deployments/applications/openobserve/evals/README.md
---

# How to add an LLM judge in OpenObserve

## Introduction

An LLM judge is a scorer that asks a model to grade an LLM response. In
OpenObserve, every judge calls the default provider, `agentgateway`. A judge can use any Ollama model
the gateway serves, and uses `ollama/deepseek-v4.1-flash` when you
pick none. Follow these steps to add a judge that returns a score you can
chart, and to test it before you save it.

## Prerequisites

- An OpenObserve login at <https://openobserve.lab.orangecluster.nl>. The root
  login is in Vault at `default/openobserve/root`
  ([How to log in to Vault](log-in-to-vault.md)).
- The `agentgateway` provider, which every Terraform apply registers with every
  Ollama model in the gateway's list. It is listed under Settings, Providers.

## Directions

### Step 1: Create a score config

Open Evaluate, then Score Configs, and choose New score config. Pick the
`numeric` type with a range of 0 to 1, or `boolean` or `categorical` if your
question has fixed answers. Save it. The score config tells the judge what
shape of score to return.

### Step 2: Create the LLM judge

Open Evaluate, then Scorers, choose New scorer, and pick the LLM judge. Select
`agentgateway` as the provider and the score config from step 1. Pick a model from
the list, or leave it empty to use `ollama/deepseek-v4.1-flash`. A model the
gateway added since the last apply of the applications root is not in the list yet,
and OpenObserve refuses a model outside it.
To score with a decision model, such as `ollama/clef:27b` or
`local/d1-2B-MLX-4bit`, select `agentgateway decisions` instead and pick from its
list. Decision models answer only on the gateway's decisions route, which that
provider calls.

### Step 3: Write a template that names the output keys

Write the instructions, with each input as a variable in double braces. End
the template with a line that names the keys the judge must answer with:

```text
Rate from 0 to 1 how well the answer answers the question.
Question: {{input}}
Answer: {{output}}
Reply as JSON with keys "score" (a number from 0 to 1) and "reasoning" (one sentence).
```

Keep that last line. OpenObserve asks for `score` and `reasoning`, but
deepseek-v4.1-flash does not follow that request alone, and other models may
not either: without the line it often answers `{"rating": 1}`, and the judge
records no score.

### Step 4: Run a test

In Test this scorer, fill in a value for each variable and choose Run test.
The panel shows Success, a Score, the Reasoning and the Model you picked,
without its `ollama/` prefix. If Score is empty, open Raw response: a key
other than `score` means step 3's last line is missing. Save the scorer once
the test scores.

### Step 5: Keep the judge in git

A judge made in the UI lives only in OpenObserve. Write it as files under
`deployments/applications/openobserve/evals/`: the score config in
`score_configs/`, the scorer in `scorers/` with its template in a `.txt` file
beside it, and, to score spans as they arrive, an eval job in `eval_jobs/`.
The [evals README](../../deployments/applications/openobserve/evals/README.md)
lists each file's keys. Use the same names as in the UI, so the push takes
over the objects you made instead of adding copies. Then apply the
applications root:

```bash
cd deployments/applications && just apply
```

The apply prints `creating scorer <name>` or `updating scorer <name>` for each
object it writes, and nothing for one that already matches its file. A file
with an unknown filter operator or a name no other file defines stops the
apply before it writes anything.

## Additional resources

- [OpenObserve component notes](../../.okf/components/openobserve.md#the-model-provider):
  why the provider reaches the gateway through a loopback sidecar.
- [OpenObserve component notes on evals from git](../../.okf/components/openobserve.md#evals-from-git):
  why the push compares before it writes.
