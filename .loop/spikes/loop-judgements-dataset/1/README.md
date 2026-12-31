---
type: spike
title: Spike loop-judgements-dataset/1
description: Does agentgateway 1.8.1's span of a loop harness decision call hold the question names and answers as JSON an OpenObserve query can read, apart from llm-guard's calls?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:07:23+00:00'
slug: loop-judgements-dataset
n: 1
outcome_written: true
---

# Spike loop-judgements-dataset/1

Does agentgateway 1.8.1's span of a loop harness decision call hold the question names and answers as JSON an OpenObserve query can read, apart from llm-guard's calls?

The command exited 0:

```
uv run python /tmp/claude-1000/s/846737983433/scratchpad/spike-gateway/spike.py
```

## Outcome

Risk 1 does not hold. The installed harness client called agentgateway 1.8.1 with the committed tracing rules and path/accept-encoding transformations. Question names and answers were readable in the OTLP span and in OpenObserve OSS v1.2.0.

- Both attributes are JSON in a JSON string, so two `json.loads` calls read them: `[{"role":"assistant","content":"{\"plan.split\":{\"type\":\"noul\",\"noul\":0.8}}"}]`. The input's inner object is `{"state", "questions"}`. `review.hides-defect` and its `-quote` companion share one span.
- What to match: `url_path LIKE '%/systemone' AND strpos(gen_ai_output_messages, '\"plan.split\":') > 0`, one `strpos` per name, with the backslash. It found exactly the 4 answered loop calls. The operation name does not work: OpenObserve stores `decisions` as `chat`. Without the path, a chat reply quoting an answer matched too.
- llm-guard's calls (12 questions named after its policies) never matched, even when their text quoted a loop call. Bare names in the input did match 2 of them.
- A 401 from upstream leaves one span with the input, `http_response_status_code` `'401'`, `span_status` UNSET and no output attribute. A 503 then 200 inside the gateway gives one span with the answer. A bad gateway key gives a 403 span with neither input nor output.

Limits: fake upstream, synthetic text, 5 loop calls that reached it. `review.repeat` and `review.reviewers` were not sent. A collector stood in for Alloy, the live OpenObserve is the Enterprise build, and callers signed in with virtual keys, not Vault tokens. OpenObserve's own scorers were not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/spike-gateway/spike.py`, which the command used
