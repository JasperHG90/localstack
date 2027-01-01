---
type: spike
title: Spike hermes-forage/7
description: 'With forage''s plugin on and web.extract_backend: forage, who serves web_search in Hermes 1.1.2, and which setting keeps it on the free services in turns?'
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:50:45+00:00'
slug: hermes-forage
n: 7
outcome_written: true
---

# Spike hermes-forage/7

With forage's plugin on and web.extract_backend: forage, who serves web_search in Hermes 1.1.2, and which setting keeps it on the free services in turns?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r3b.py
```

## Outcome

**No setting does it. A one-line change to the plugin does.** The script's exit 0 comes from that change, not from a setting.

Confirmed: with forage's plugin on and only `web.extract_backend: forage`, all 8 searches went to forage. Without the plugin, 8 searches went round exa, parallel, firecrawl and keenable, one after the other.

| Added to `extract_backend: forage` | Who served 8 searches |
|---|---|
| `search_backend: exa`, or `backend: exa` | exa, every time |
| `provider_tier: {exa: free}` | forage |
| `search_backend: keyless`, a name that does not exist | nobody: an error |
| `search_backend: searxng`, with no SearXNG | exa, every time, with a note to the model that the search service failed |

From reading `keyless_mcp.py`: a service named in any of the three `backend` keys always goes first, so a pin always loses the turns. The others still step in when the pinned one refuses or limits us.

What works: forage's plugin with `is_available()` returning `False`, and only `web.extract_backend: forage`. Searches went round all four again and the page went to forage, because Hermes does not ask whether a named service is available. The change is one line in `provider.py`, made when the plugin is copied. The alternatives are to pin one free service, or a small plugin of our own around forage's.

Also found: when forage is down, Hermes gives the page's address to a free outside service. `web.keyless_rescue: false` stops that (the read then fails with an error), and searching still went round all four.

This settles risk 3, if the plan accepts that change. Run with the Mac's installed 1.1.2 code, a scratch home and an empty environment, and with recorders in place of forage and the outside services. So it assumes that the live Hermes has no key for a search service and no Nous login, which was not checked, apart from finding no such key's name in the job's files. The list of settings tried is not proof that no other exists.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3b.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r3b.py`, which the command used
