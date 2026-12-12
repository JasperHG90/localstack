---
type: spike
title: Spike openobserve-proxy-removal/1
description: 'R1: does OpenObserve on 192.168.2.29:5080, asked from firebat with Host openobserve.lab, serve its login page and a /config/dex_login that leads through Dex to Vault?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T09:53:42+00:00'
slug: openobserve-proxy-removal
n: 1
outcome_written: true
---

# Spike openobserve-proxy-removal/1

R1: does OpenObserve on 192.168.2.29:5080, asked from firebat with Host openobserve.lab, serve its login page and a /config/dex_login that leads through Dex to Vault?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/spike/edge_hop.sh
```

## Outcome

From firebat, HAProxy's node, with the edge's `Host: openobserve.lab.orangecluster.nl`, OpenObserve on `192.168.2.29:5080` answers `/` with a relative `308 location: /web/`, so the browser stays on the edge's host. `/web/` is 200 with `<title>OpenObserve</title>`. `/config/dex_login` returns Dex's `/dex/auth` URL for client `openobserve` with redirect `https://openobserve.lab.orangecluster.nl/config/redirect`; Dex answers 302 to `/dex/auth/vault`, and that answers 302 to Vault's `lab` authorize page. The proxy on 4183 answered 403 (its sign-in) for contrast.

Settles R1: pointing the edge at 5080 gives the browser OpenObserve's own login page and an SSO flow that reaches Vault. It does not exercise the code exchange at `/config/redirect`; the operator's browser sign-in on 2026-12-12 already went through that path on 5080 behind the proxy, which forwarded it unchanged.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/edge_hop.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/edge_hop.sh`, which the command used
