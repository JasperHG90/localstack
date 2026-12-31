---
type: spike
title: Spike trace-analyst-evals/1
description: can an OpenObserve Enterprise v1.2.0 service account with a custom role create, run, read and compare experiments (dataset, LLM-judge scorer, two models) over the API, and with which routes and grants?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:10:28+00:00'
slug: trace-analyst-evals
n: 1
outcome_written: true
---

# Spike trace-analyst-evals/1

can an OpenObserve Enterprise v1.2.0 service account with a custom role create, run, read and compare experiments (dataset, LLM-judge scorer, two models) over the API, and with which routes and grants?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/r1.py
```

## Outcome

Yes, it works, and this settles risk 1. On the pinned OpenObserve Enterprise v1.2.0 and OpenFGA images, a service account in a custom role ran two experiments (one per model, 3 items each, one LLM-judge scorer) and read mean scores 0.25 and 0.75, the values the fake judge gave. With no grants the same call answers 403.

- **Routes**, under `/api/{org}/experiments`: `POST` creates and starts in one call. `POST /preview` starts nothing and returns `costEstimate.dimensions[].callCount` (here 3 task and 3 judge calls), which a call limit can check first. `GET /{id}` has `executionStatus`, `scoringStatus`, `scoreOutcomes.scored` and `scoreSummaries[].value.mean`. `GET /{id}/rows` has the score per item. `GET /compare?baselineId=&candidateId=` has both means and `counts.commonRows`.
- **Body**: `name`, `datasetId`, `datasetVersion` (the `snapshotVersion` from `GET /datasets/{id}/rows`), `scorers: [{id: <entityId>}]`, `datasetFilter: {tags: [...]}` and `task: {type: "inline_prompt", providerId, model, messages}`, with `{{input}}` in the message. The image's `/api-doc/openapi.json` calls the key `provider_id`, but the server refuses that with 422 and wants `providerId`.
- **Grants**: `AllowGet` and `AllowPut` on `dataset:<id>`; `AllowPost` on `score_config:_all_default`; `AllowPost` and `AllowGet` on `scorer:_all_default` and `experiment:_all_default`; `AllowGet` on `provider:<id>`. `/compare` also needs `experiment:_all_default=AllowList`. In a scratch run not kept here, dropping any one of the first eight broke a step.

Limits: local containers, a fake model server on loopback, telemetry off, 3 items. Not measured: how often OpenObserve retries a failed model call, so real calls may exceed `callCount`, and a real gateway or decision model as judge.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/r1.py`, which the command used
- `files/common_objs.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/common_objs.py`, which the command used
- `files/o2.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/o2.py`, which the command used
- `files/stack.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/stack.py`, which the command used
- `files/fake_model.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/fake_model.py`, which the command used
