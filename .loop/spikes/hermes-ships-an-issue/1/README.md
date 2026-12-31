---
type: spike
title: Spike hermes-ships-an-issue/1
description: In Hermes 1.1.2, does a webhook run in a second profile use that profile's own terminal section, so that its shell, file tools and execute_code run over SSH and never on the machine Hermes runs on?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T21:04:15+00:00'
slug: hermes-ships-an-issue
n: 1
outcome_written: true
---

# Spike hermes-ships-an-issue/1

In Hermes 1.1.2, does a webhook run in a second profile use that profile's own terminal section, so that its shell, file tools and execute_code run over SSH and never on the machine Hermes runs on?

The command exited 0:

```
unshare -rnm sh -c 'ip link set lo up && mount --bind /tmp/claude-1000/s/726457985712/scratchpad/spike-r1 /mnt && mount -t tmpfs tmpfs /tmp && mkdir -p /tmp/claude-1000/s/726457985712/scratchpad/spike-r1 && mount --bind /mnt /tmp/claude-1000/s/726457985712/scratchpad/spike-r1 && cd / && uv run --no-project --python 3.12 python /tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/drive_r1.py /tmp/claude-1000/s/726457985712/scratchpad/spike-r1'
```

## Outcome

Settles R1: the risk does not hold when the new profile's own `config.yaml` has the full `terminal:` section with `backend: "ssh"`. Without that section it does hold, also when the main profile is on ssh. The real gateway of Hermes 1.1.2 (commit d8778557) served several profiles from one process, with a made-up model and an `ssh` stand-in that ran commands under another host name and with other files. 26 of 26 checks held.

- **With the section:** `terminal` (also in the background), `read_file`, `write_file`, `patch`, `search_files`, `execute_code` and the tools called inside it, a subagent, and a cron job made by the run all went over ssh, with that profile's own user and host. This also held with runs of three profiles side by side.
- **Without it:** all of those ran on Hermes's own machine. A profile gets Hermes's default (`local`), and nothing from the main profile. `triage_profile.yaml` has no such section, which fits the shell that its cron turn had.
- **Wrong settings failed closed:** an ssh host that is down, no `ssh_host`, an unknown backend, and a file that no longer parses. None ran anything on the host.
- **Sharing:** the environment is cached per profile and session, and each webhook delivery had its own. A second run did not see the first one's shell variables or folder, but it did see its files, because the sandbox is the same machine. So each run needs a work folder of its own.
- **Guard:** a `pre_tool_call` hook can refuse unless `terminal_env("TERMINAL_ENV", "local") == "ssh"` (from `terminal_backends.terminal_scope`). It stopped all eight calls of the profile without the section and let those of the ssh profile through. `os.environ["TERMINAL_ENV"]` is no use: it said `ssh` in the profile that ran on the host.
- **Pin:** a `config.yaml` with the `terminal:` section in the folder that `HERMES_MANAGED_DIR` names put the profile without a section on ssh too.

Limits: Linux and not the Mac, and no real ssh, so keys, known hosts, ControlMaster and copying files with scp were not tried. The cron job was started by hand, and a `bot-chat:` delivery was not tried. Tools that never use the terminal's settings, such as MCP servers and `browser_exec`, were not tried, so the guard still has to name the tools that it allows.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive_r1.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/drive_r1.py`, which the command used
- `files/fakes.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/fakes.py`, which the command used
- `files/ssh`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/shim/ssh`, which the command used
- `files/__init__.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/plugin/__init__.py`, which the command used
- `files/plugin.yaml`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/drive/plugin/plugin.yaml`, which the command used
