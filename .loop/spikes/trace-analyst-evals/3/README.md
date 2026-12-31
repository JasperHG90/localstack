---
type: spike
title: Spike trace-analyst-evals/3
description: Which grants let an OpenObserve Enterprise v1.2.0 service account make, start, pause and stop its own online eval jobs and saved prompts (versions, labels, playground, prompt_ref experiments) and answer 403 on the operator's?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:04:21+00:00'
slug: trace-analyst-evals
n: 3
outcome_written: true
---

# Spike trace-analyst-evals/3

Which grants let an OpenObserve Enterprise v1.2.0 service account make, start, pause and stop its own online eval jobs and saved prompts (versions, labels, playground, prompt_ref experiments) and answer 403 on the operator's?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/846737983433/scratchpad/spike-evaljobs/r3.py
```

## Outcome

Yes, with one setup step by root, and this settles risk 3. Same local images as spikes 1 and 2.

- **A job the login makes itself does not work without root.** `eval_job:_all_default=AllowPost` creates it as a draft, then PUT, activate, pause, resume, archive and DELETE all answer 403 until root grants its id. `AllowPut` on the id opens all of these except DELETE, which needs `AllowDelete`. So start and stop always come together: the login cannot start a job it cannot stop.
- **Use job slots instead.** Root makes one or a few draft jobs once and grants `AllowPut` and `AllowGet` on each id. The agent rewrites a slot with PUT, starts it and pauses it. The slot scored a span sent over OTLP and added no score once paused. Rate 0.25 and the filter came back as sent.
- **Saved prompts are on the server**, with versions and labels, in folders. Grants on one folder cover every prompt in it, new ones too, so no root step per prompt. Create needs the folder id both in the query (`?folder=`) and in the body (`folderId`). An experiment ran version 2 of a saved prompt with `task: {type: "prompt_ref", id, version, providerId, paramsOverrides}`. The label `production` is protected and answered 403.
- **The operator's side held:** 403 on 8 calls on root's active job, 8 on root's prompt, and an experiment using root's prompt. Both read back unchanged.
- **Grants** (dropping any one broke a step): `eval_job:<slot id>` AllowPut, AllowGet; `pfolder:<folder id>` AllowPost, AllowGet, AllowPut, AllowList; `playground:_all_default` AllowPost; `traces:default`, `logs:_llm_scores`, `provider:<id>` and `scorer:_all_default` AllowGet. `AllowPut` on `_all_default` is not needed: it let the login pause root's job and add a version to root's prompt.

What the role does not limit: `AllowPut` on a slot also allows a sample rate of 1.0, archive (an archived job cannot be started again) and `manual_eval`. One `manual_eval` for a span that does not exist made the server retry about 70 to 90 times a second. Deleting the job did not stop it, a restart did. The agent's code must cap the rate and never call `archive` or `manual_eval`.

Limits: fake model, few spans, so the share of spans a rate below 1.0 picks was not measured.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-evaljobs/r3.py`, which the command used
- `files/jobs.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-evaljobs/jobs.py`, which the command used
- `files/common_objs.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-evaljobs/common_objs.py`, which the command used
- `files/o2.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-evaljobs/o2.py`, which the command used
- `files/stack.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-evaljobs/stack.py`, which the command used
- `files/fake_model.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-evaljobs/fake_model.py`, which the command used
