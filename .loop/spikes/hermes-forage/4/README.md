---
type: spike
title: Spike hermes-forage/4
description: Do Google, Bing and DuckDuckGo answer forage from the lab's address for 12 ordinary English and Dutch queries, how fast, and how many results have a URL?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:30:07+00:00'
slug: hermes-forage
n: 4
outcome_written: true
---

# Spike hermes-forage/4

Do Google, Bing and DuckDuckGo answer forage from the lab's address for 12 ordinary English and Dutch queries, how fast, and how many results have a URL?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r3.py
```

## Outcome

Blocking was rare. Google answered all 12 queries (6 English, 6 Dutch). It showed a challenge on 2 of the 14 result pages asked, and forage's retry got through both times. Bing and DuckDuckGo were never asked, because forage only tries them when Google falls short, so nothing is known about them from this address.

It is slow: median 21.7 s, 35.0 s when a retry was needed.

The links are the weak point. Of 60 results, 33 had the exact URL, 23 had only the address Google shows on the page, and 4 had none. Some of those 23 are wrong: `https://en.wikipedia.org/wiki` for an article, `https://www.bbcgoodfood.com/How%20to` for a recipe. The script's "56 with a URL" and its exit 0 count these as good.

This settles the blocking in risk 3 for light use: blocking does not make forage answer worse. It does not show that forage is as good as what Hermes has now, which was not measured, and the time and the links are reasons to compare them. Limits: one burst of 12 queries in about 5 minutes, one day, no sustained use.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py`, which the command used
- `files/lib.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/lib.py`, which the command used
- `files/r3.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r3.py`, which the command used
