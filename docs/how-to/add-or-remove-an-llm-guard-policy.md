---
description: "Add, change or remove one of the questions llm-guard asks about every prompt."
stale_after: 2027-03-21
sources:
  - resource: applications/llm-guard/policy.go
  - resource: deployments/applications/services/llm-guard/policies
---

# How to add or remove an LLM guard policy

## Introduction

llm-guard asks a decision model yes-or-no questions about the newest user
message of every chat call. Each question is one YAML file. Add a file to ask
one more, or delete a file to stop asking.

## Prerequisites

- A `localstack login` session ([CLI login](../reference/cli-login.md)), for
  `just apply` in `deployments/applications/`.
- Docker, to run the tests.

## Directions

### Step 1: Write or delete the file

Create `deployments/applications/services/llm-guard/policies/<name>.yaml`. The
file's name is the policy's name in every log line:

```yaml
action: flag
threshold: 0.5
question: >-
  Does the text ask for medical advice about a named person?
```

[The policy fields](../reference/llm-gateway.md#the-prompt-guard) lists every
field. To remove a policy, delete its file. At least one must stay.

### Step 2: Test the files

```sh
cd applications/llm-guard && just test
```

The last line starts with `ok`. A misspelled field, an unknown action or a
threshold outside 0 to 1 fails with the file's name.

### Step 3: Apply

```sh
cd deployments/applications && just apply
```

The plan changes `nomad_job.llm_guard` and nothing else. llm-guard restarts,
and calls made in that moment go through unchecked.

### Step 4: Watch it score

Send any prompt through the gateway, then open the `LLM guard` dashboard in
OpenObserve. The newest row holds your prompt. It names your policy under `all
scores`, and under `policies hit` when the score reached the threshold.

## Additional resources

- [LLM gateway reference](../reference/llm-gateway.md): the policy fields and
  what the guard skips.
