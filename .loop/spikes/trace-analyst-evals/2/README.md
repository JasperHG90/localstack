---
type: spike
title: Spike trace-analyst-evals/2
description: can an OpenObserve Enterprise v1.2.0 role let a login create score configs, scorers and experiments and change only the objects granted by id, with 403 on changing a scorer, score config, dataset or experiment another user made?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:11:10+00:00'
slug: trace-analyst-evals
n: 2
outcome_written: true
---

# Spike trace-analyst-evals/2

can an OpenObserve Enterprise v1.2.0 role let a login create score configs, scorers and experiments and change only the objects granted by id, with 403 on changing a scorer, score config, dataset or experiment another user made?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/r2.py
```

## Outcome

Roles can protect the operator's evals, and this settles risk 2. OpenObserve has no "objects I made" rule, though: the limit comes from grants on single ids. Same local images as spike 1.

- **The negative case holds.** The login that makes its own evals got 403 on all 19 calls tried against root's objects: PUT and DELETE on the score config, scorer, dataset and provider, the by-name `PUT /score_configs`, reading the dataset, adding, changing and deleting its items, baseline, cancel, retry and DELETE on the experiment, and making an eval job. The score config, scorer and dataset read back unchanged.
- **Making an object gives no right to change it.** PUT on its own new score config and scorer answered 403 until root granted `AllowPut` on `score_config:<entityId>` and `scorer:<entityId>`. Then it answered 200. The login cannot grant itself anything (403 on PUT roles).
- **Datasets are the catch.** Adding an item needs `AllowPut` on that dataset's id. With `dataset:_all_default=AllowPost` the login can make a dataset but not fill it.
- **A design that needs no root step per experiment:** make one dataset for the agent up front, grant its id, and pick each experiment's items by tag with `datasetFilter` (shown in spike 1). To change a scorer or score config, the agent makes a new one under a new name.
- **Never grant `AllowPut` or `AllowDelete` on `_all_default`**: that would cover the operator's objects too (inferred from what `_all_default` means, not run).

What it can still do: read every scorer and experiment, and use the operator's scorers in its own runs. An experiment on the operator's dataset answers 403. The role does not enforce the `analyst_` prefix, so only the agent's code does.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/r2.py`, which the command used
- `files/common_objs.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/common_objs.py`, which the command used
- `files/o2.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/o2.py`, which the command used
- `files/stack.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/stack.py`, which the command used
- `files/fake_model.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-openobserve/fake_model.py`, which the command used
