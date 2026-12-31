---
type: spike
title: Spike price-local-and-jev-models/1
description: Is a price in an OpenObserve v1.2.0 model definition per token or per million tokens, and does one pattern price every Jev version?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T13:04:47+00:00'
slug: price-local-and-jev-models
n: 1
outcome_written: true
---

# Spike price-local-and-jev-models/1

Is a price in an OpenObserve v1.2.0 model definition per token or per million tokens, and does one pattern price every Jev version?

The command exited 0:

```
python3 /tmp/claude-1000/s/846737983433/scratchpad/price_unit.py
```

## Outcome

A price is per token. On the production image of OpenObserve v1.2.0, a definition with input 4.2e-08 and output 0 gave a span with 1,000,000 input and 1,000,000 output tokens a cost of $0.042. That is the list price on docs.typesafe.ai/models, read on 2026-12-31: $0.042 per million input tokens for Jev 1.13, 1.14 and 1.16, with free output.

One pattern, `^(?:[^/]+/)?jev\-(?:latest|preview|\d+(?:\.\d+)*)$`, priced `jev-1.14.0`, `jev-1.16.0` and `jev-latest`, and left the invented `jev-mini` unpriced.

A fresh install has no built-in definition that names Jev, and all four spans sent before the push were `unpriced`. So the docs were wrong that Typesafe keeps a built-in price. A priced span has no cost status, only a cost.

Limits: a fresh install without the online price updates, and spans sent over OTLP without the gateway.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/price_unit.py`: a copy of `/tmp/claude-1000/s/846737983433/scratchpad/price_unit.py`, which the command used
