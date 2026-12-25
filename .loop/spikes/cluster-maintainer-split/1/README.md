---
type: spike
title: Spike cluster-maintainer-split/1
description: do gofmt, go vet and go test pass on PR 23's cluster-agent module (be787ae8, no grafeo tag) with the Go 1.27.4 that prek fetches for the pre-commit hooks, with and without cgo?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:06:48+00:00'
slug: cluster-maintainer-split
n: 1
outcome_written: true
---

# Spike cluster-maintainer-split/1

do gofmt, go vet and go test pass on PR 23's cluster-agent module (be787ae8, no grafeo tag) with the Go 1.27.4 that prek fetches for the pre-commit hooks, with and without cgo?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/852205602085/scratchpad/spike-split/check.py
```

## Outcome

With prek's own Go 1.27.4 (linux/arm64, `GOTOOLCHAIN=local`), PR 23's module at be787ae8 passes `gofmt -l .`, `go vet ./...` and `go test -count=1 ./...`: 14 tests pass, 2 skip, 0 fail. The result is the same with cgo on (this container has gcc) and with `CGO_ENABLED=0`, so the hook needs no C compiler.
This rules out that the pre-commit Go cannot build or test the module, and settles risk 1. An unrecorded first run with empty caches, module downloads included, took 28 s for all checks.
Not covered: `graph_grafeo.go` and `memory_test.go` are behind the `grafeo` build tag, so the hook neither compiles nor vets them, and `TestRememberAndRecall` and `TestAConversationSurvivesARestart` do not run. The Grafeo memory code needs its own check. `TestLive` and `TestRealOpenObserve` skip without `LIVE=1` and `OPENOBSERVE_TEST_URL`.
Limits: the three commands ran directly on prek's toolchain, not through a prek hook (spike:ov-sync-consumer/1 showed that a hook works), and on the module as it is in the pull request, not on the split port. `TestEveryPinIsFoundInThisRepository` reads files at `../../..`, so the port must fix that path for its new folder depth.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-split/check.py`, which the command used
