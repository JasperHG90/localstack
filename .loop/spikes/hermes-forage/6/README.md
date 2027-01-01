---
type: spike
title: Spike hermes-forage/6
description: Do five heavy pages rendered by forage's browser at once stay within 4 GB under gVisor, and do 4 searches and 2 pages, the load that was killed at 2 GB?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:47:11+00:00'
slug: hermes-forage
n: 6
outcome_written: true
---

# Spike hermes-forage/6

Do five heavy pages rendered by forage's browser at once stay within 4 GB under gVisor, and do 4 searches and 2 pages, the load that was killed at 2 GB?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r2c.py
```

## Outcome

Yes. At 4 GB nothing was killed, and forage's own counter confirms that the browser rendered every page. Each load had a fresh container.

| Load | Peak memory | Time |
|---|---|---|
| 5 heavy pages in one request | 2,713 MB | 37.9 s |
| 5 heavy pages in five requests | 2,935 MB | 37.6 s |
| 10 heavy pages in ten requests | 3,773 MB | 57.7 s |
| 4 searches and 2 pages (killed at 2 GB) | 2,083 MB | 30.1 s |

This settles risk 2 for five pages at once, with more than 1 GB to spare.

Ten pages at once is possible with forage's defaults: from reading `app/browser.py` and `app/config.py`, the limit of five pages is per worker, and there are two workers. That load stayed 323 MB under the limit, in one run. Setting `server.workers: 1` should bring the limit down to five pages, which was not run.

Limits: one run per load, one set of ten public pages, each container less than a minute old. Two pages gave little text (nasa.gov 622 characters, nationalgeographic.com 526), so they may have been lighter than they look. The VM had 19 GB available, because both sandboxes were almost idle.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py`, which the command used
- `files/lib.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/lib.py`, which the command used
- `files/r2c.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r2c.py`, which the command used
