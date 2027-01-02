---
type: spike
title: Spike sandbox-reads-through-forage/2
description: In forage's image, does FORAGE_REQLOG=0 leave the list that GET /admin/requests shows empty?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T18:12:58+00:00'
slug: sandbox-reads-through-forage
n: 2
outcome_written: true
---

# Spike sandbox-reads-through-forage/2

In forage's image, does FORAGE_REQLOG=0 leave the list that GET /admin/requests shows empty?

The command exited 0:

```
bash /tmp/claude-1000/s/423458436875/scratchpad/scrape/spike2.sh
```

## Outcome

Settles R2. In the image that runs now, forage's own code showed the recorded event with the log in a file, and none with `FORAGE_REQLOG=0`. The run called the functions behind `GET /admin/requests`, not the address itself, in a Python process of its own inside the running container.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike2.sh`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/scrape/spike2.sh`, which the command used
- `files/spike2.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/scrape/spike2.py`, which the command used
