---
type: spike
title: Spike ship-has-kmctl-and-gate-tools/1
description: Do localstack's gates run and pass in the live ship sandbox under gVisor, with prek, Terraform and Nomad added?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T19:12:35+00:00'
slug: ship-has-kmctl-and-gate-tools
n: 1
outcome_written: true
---

# Spike ship-has-kmctl-and-gate-tools/1

Do localstack's gates run and pass in the live ship sandbox under gVisor, with prek, Terraform and Nomad added?

The command exited 0:

```
ssh -o BatchMode=yes -i /home/vscode/workspace/.ssh/id_rsa localstack@192.168.2.32 '/opt/nomad/hermes/1.1.2/src/.venv/bin/python -' < /var/tmp/spike-gates/drive.py
```

## Outcome

Settles R1: both gates run in the live ship sandbox under gVisor (6 GB, image 0.1.6) once prek 0.5.5, Terraform 1.16.5 and Nomad 2.0.4 are there, and nothing ran out of memory.

- `just pre_commit` passed in 368 s, on a cold cache.
- All of pytest, first run: 2723 passed, 9 failed, 3 errors, in 742 s. No failure came from gVisor or memory.
  - 8 of the 12 came from the probe: it put TMPDIR under `/opt/data`, a path that the start-script tests rewrite, and too deep for gpg's socket (the likely cause of the 3 errors). With the default TMPDIR they pass.
  - 4 are a flaw of the repository: `test_no_memex.py` and `test_no_ov_carry_over.py` read `.okf/log.md` from commits that no branch holds, so they fail in every fresh clone. `edc330d32` and `dfcb6c782` are on main and hold the same file. With them the tests pass.

Limits: the whole suite was not run a second time in one go, only the files that had failed. Peak memory could not be read. Both gates together take about 19 minutes there, one after the other, so a build must allow for it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive.py`: a copy of `/var/tmp/spike-gates/drive.py`, which the command used
- `files/inner.sh`: a copy of `/var/tmp/spike-gates/inner.sh`, which the command used
- `files/first_run.sh`: a copy of `/var/tmp/spike-gates/first_run.sh`, which the command used
