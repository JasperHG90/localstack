---
type: spike
title: Spike hermes-market-plugins/3
description: Does a pre_tool_call hook in Hermes 1.1.2 refuse another plugin's tool (market_add_file), also through tool_call, and does the page of market-desk still add a file?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:17:34+00:00'
slug: hermes-market-plugins
n: 3
outcome_written: true
---

# Spike hermes-market-plugins/3

Does a pre_tool_call hook in Hermes 1.1.2 refuse another plugin's tool (market_add_file), also through tool_call, and does the page of market-desk still add a file?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-market/driver.py remote_r3.py
```

## Outcome

A hook can refuse `market_add_file`, also through `tool_call`. This settles risk 3.

- The hook was a copy of `mac_tools_guard.py` with one extra check, before its session checks: refuse when `market_add_file` is in `asked`.
- Six ways were tried: a direct call, three forms of `tool_call`, and two real agent turns against a local stand-in for the model (direct and `tool_call`). Without the check all six added the file. With it all six were refused, and the file was not in the desk's library.
- `market_sql` did not read the same file with `read_text`, `read_csv_auto` or the path as a table. DuckDB's file access is off there.
- With the hook on, a file posted to the page's route (`/api/plugins/market-desk/file`) was added and listed. The page sends the file's bytes and does not use the tool.

Limits: the scheduled-job and A2A sessions of outcome O2 were not run. The hook covers only a home that has the plugin: a profile that gets `market-desk` needs it too. The tracebacks in `stderr.txt` come from the stand-in model, which got a request without messages; the turns finished.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/driver.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/driver.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/common.py`, which the command used
- `files/remote_r3.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/remote_r3.py`, which the command used
