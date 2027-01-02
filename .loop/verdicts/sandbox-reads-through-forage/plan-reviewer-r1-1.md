---
type: verdict
title: 'Verdict: sandbox-reads-through-forage plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of sandbox-reads-through-forage: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T18:14:50+00:00'
slug: sandbox-reads-through-forage
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, and both listed risks are settled for the questions they ask. Two things must change first. The goal promises more privacy than switching off the request list gives, and the plan changes an accepted security decision without a record. Both are small revisions, and the ticket does not need a split.

## Checked

- Spike 1: the output and script support R1. With `engine: trafilatura` all seven listings kept at least 95% of their links. The request's engine wins over the image's per-domain override for openai.com.
- Spike 2: the output and `app/reqlog.py` support R2. `FORAGE_REQLOG=0` sets `ENABLED` to false, so `record` writes nothing.
- Forage's routes, in the source in the scratchpad: `/health`, `/search`, `/extract`, `/metrics`, `/admin/metrics`, `/admin/cache/purge`, `/admin/requests`, the Firecrawl and SearXNG routes, and `/mcp`. I read `main.py`, `cache.py`, `metrics.py`, `reqlog.py` and `netguard.py`, and parts of `extract.py` and `browser.py`. I read the example configuration, not the file in the running image.
- What a steered sandbox gains: no way to the lab. `forage_fence` drops private ranges, and forage refuses private targets itself. The sandbox already has the internet, so fetching pages through forage adds little. Metrics have no addresses in their labels, but show how many pages were read and when.
- `sandbox.yaml.j2`, `start.sh`, the two jobspecs, `services.tf`, `hermes.md`, `macbook.md`, and ADRs 0066, 0078, 0080, 0088 and 0091. The ship sandbox has a chain of its own, so the new rule does not reach it.
- I ran nothing against the Mac or any live service.

## Findings

**p1: the cache still tells the sandbox what Hermes read.** `_run_extract_inner` in `app/main.py` keeps results in one `extract_cache` for all callers. `/extract` returns its state in the header `X-Forage-Cache`. The example configuration has the cache on with a 60 second life. Code in the sandbox can send a guessed address in the shape Hermes's plugin uses, and a `hit` says Hermes just read it. It has to guess the address, so this leaks less than the list, but G1 says "nothing new".

A cheap fix exists. The plugin's `provider.py` reads `FORAGE_BYPASS_CACHE`. When it is true the plugin sends `Cache-Control: no-cache`, and `_run_extract_inner` then neither reads nor writes the cache. Turning the extract cache off in forage's configuration also works. Otherwise the operator accepts the leak and G1 is reworded.

The revision should also say what it does about the browser. `browser.py` keeps one `AsyncStealthySession` for all renders, so the two callers may share cookies. A site that shows recently viewed items could then show the sandbox what Hermes opened, and the sandbox could change what Hermes gets. I did not run this. Either accept it, or have a spike answer: does a cookie set in one `/extract` render come back in the next caller's render?

**p2: a dated correction line alone is not enough.** The repository's rule is that a stale fact gets a correction and a changed decision gets a new record. Which ports the sandbox may reach is a MUST in ADR 0091, and it is the boundary that ADR 0066 calls the barrier. Port 1936 is the precedent: it got ADR 0080, and the correction lines in 0066 and 0078 point to that record.

The plan should name a new draft record. It should say that the chat sandbox may reach 3672, which API it gets there without a key, and which risks are accepted: the busy forage, and whatever remains of p1. It replaces only the ports rule of 0091, as ADR 0088 did for one rule of 0085. ADRs 0066 and 0078 then get a dated line that links to it. `touches` of O1 needs `.okf/decisions/`.

## Notes

These do not block.

- The new image can arrive before the rules are loaded. The relay then accepts a connection on 127.0.0.1:3672 while the firewall drops its dial, so a script waits for its timeout where it was refused at once before. Load the rules soon after the apply, or give `socat` a short `connect-timeout`.
- Load the rules after the apply that turns the list off. Loading them first opens the list to the sandbox.
- Step 2 in `macbook.md` greps for `forage`, which also matches the old rules. For this change, check for 3672.
- The comment in `hermes-forage.hcl` that Hermes is the only caller becomes wrong.
- Spike 1 did not try pages of single articles, as its outcome says.
