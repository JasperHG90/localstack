---
type: spike
title: Spike sandbox-reads-through-forage/3
description: Does one line of sed in the job switch forage's cache off, and does a cookie set while forage reads one page come back when it reads the next?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T18:15:52+00:00'
slug: sandbox-reads-through-forage
n: 3
outcome_written: true
---

# Spike sandbox-reads-through-forage/3

Does one line of sed in the job switch forage's cache off, and does a cookie set while forage reads one page come back when it reads the next?

The command exited 0:

```
bash /tmp/claude-1000/s/423458436875/scratchpad/scrape/spike3.sh
```

## Outcome

The cache goes off with one line of sed on the image's settings, and forage's own loader then reads `cache.enabled` as false. Its code then neither reads nor fills the cache and answers `X-Forage-Cache: disabled`. Cookies are shared: a cookie that one browser read got on httpbin.org came back in the next read. So a site can show one caller traces of what the other opened there. No setting was found that stops this, and a second forage would need 4 GB more, which the VM does not have. The operator has to accept it or refuse the port.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike3.sh`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/scrape/spike3.sh`, which the command used
- `files/spike3a.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/scrape/spike3a.py`, which the command used
- `files/spike3b.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/scrape/spike3b.py`, which the command used
