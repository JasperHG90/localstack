---
type: spike
title: Spike sandbox-reads-through-forage/1
description: Does the running forage return the whole page, with all its links, for the blog scraper's listings, as the skill asks for it and with engine trafilatura?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T18:12:53+00:00'
slug: sandbox-reads-through-forage
n: 1
outcome_written: true
---

# Spike sandbox-reads-through-forage/1

Does the running forage return the whole page, with all its links, for the blog scraper's listings, as the skill asks for it and with engine trafilatura?

The command exited 0:

```
bash /tmp/claude-1000/s/423458436875/scratchpad/scrape/spike1.sh
```

## Outcome

Settles R1, with a condition. Four of the seven listings came back whole either way. Uber, OpenAI and Mistral made forage use its browser, which then returned the main text only: 0, 1 and 8 links instead of 272, 243 and 168, and no error, so the scraper would not fall back. With `"engine": "trafilatura"` in the request all seven came back whole. So the scraper's skill needs that field before the port opens. Seven listings, one run on 2027-01-02; the pages of single articles were not tried.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike1.sh`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/scrape/spike1.sh`, which the command used
- `files/spike1.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/scrape/spike1.py`, which the command used
