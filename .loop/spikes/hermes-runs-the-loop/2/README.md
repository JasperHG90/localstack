---
type: spike
title: Spike hermes-runs-the-loop/2
description: Do the Hermes plugin's five loopctl 4.4.1 checks, run over ssh before each shell command, work and answer well within 25 seconds in our sandbox image under gVisor?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:02:08+00:00'
slug: hermes-runs-the-loop
n: 2
outcome_written: true
---

# Spike hermes-runs-the-loop/2

Do the Hermes plugin's five loopctl 4.4.1 checks, run over ssh before each shell command, work and answer well within 25 seconds in our sandbox image under gVisor?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/133574640528/scratchpad/spike-r1/run.py compiled nocompile
```

## Outcome

Yes, the checks work and are fast enough, so this settles risk 1. loopctl's own plugin code drove real ssh into `hermes-runtime` 0.1.5 plus loopctl 4.4.1, under runsc on the Mac's amd64 VM. A shell call's five checks took a median of 1.2 s and at most 1.5 s, cold included, and about the same outside a repository, in a clone without the loop and in this repository with its state. Four calls at once took at most 2.7 s, and 2.2 s with 6 of 12 CPUs busy. The plugin's limit is 25 s. All `ls` were allowed. So every shell command costs Hermes about 1.2 s more, of which 0.27 s is the ssh connection.
The commit in the loop clone was refused for a missing stamp, also as `cd CLONE && git commit` from `/opt/data`, and allowed in the clone without the loop. `loopctl mcp --host hermes` answered initialize and listed 49 tools after 4.2 to 4.4 s. The agent's user could not change loopctl or the machine file, and `delegate grant --allow all` was refused with and without an agent marker.
`files/Dockerfile` holds the lines that worked. They add 79 MB unpacked, about 23 MB compressed, and use Debian's Python 3.13. Keep `--compile-bytecode`: without it a call took 1.6 s, 3.8 s at worst with four at once. Remove uv's `.lock`, which is writable by all.
**The harness repository is private** (GitHub answers 404 without a login), so `uv tool install git+https` failed in the image build. The spike installed a wheel built from commit c0bfcd29 (`SETUPTOOLS_SCM_PRETEND_VERSION=4.4.1 uv build --wheel`), with versions from `uv export --no-dev --no-emit-project --no-hashes`. The real build, and the job's task that fetches the plugin's files, need a credential or a copy of the files.
Not tested: Hermes itself (its modules were stand-ins, and ssh started in the VM, not on the Mac), a call in a ticket's worktree, a sandbox short of memory (peak here 420 MB of a 4 GB cap, the job has 12), a VM with all CPUs busy, and a VM just booted: cold means a new container with the VM's file cache warm.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r1/run.py`, which the command used
- `files/probe.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r1/probe.py`, which the command used
- `files/prepare.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r1/prepare.py`, which the command used
- `files/Dockerfile`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r1/Dockerfile`, which the command used
