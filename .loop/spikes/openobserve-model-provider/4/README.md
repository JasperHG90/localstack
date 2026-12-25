---
type: spike
title: Spike openobserve-model-provider/4
description: which TCP listeners on orangepi4a does ZO_SSRF_ALLOW_LOOPBACK put in reach of OpenObserve users who can set an outbound URL?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:23:23+00:00'
slug: openobserve-model-provider
n: 4
outcome_written: true
---

# Spike openobserve-model-provider/4

which TCP listeners on orangepi4a does ZO_SSRF_ALLOW_LOOPBACK put in reach of OpenObserve users who can set an outbound URL?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/spike/listeners.sh /home/vscode/workspace/.ssh/id_rsa
```

## Outcome

Listed orangepi4a's TCP listeners with `ss -ltnp`. A loopback URL reaches listeners bound to 127.0.0.1 or to all addresses. It does not reach the ones bound only to 192.168.2.29: Consul serf on 8301, SeaweedFS on 8333, and 9327. It also skips the node's firewall, which denies incoming traffic by default. So "reachable from the LAN" is not the right test.

The right test is whether each listener needs a login or serves only reads. The plan-review round 2 reviewer checked the ones bound to all addresses:

- Need a login: Nomad on 4646 and Consul on 8500 and 8600 (ACL tokens), oauth2-proxy on 4183, the ov-dash node process on 4182 (its own Vault login), OpenObserve on 5080 and 5081.
- Serve only reads: node_exporter on 9100, Alloy's UI on 12345.
- sshd and rpcbind: sshd needs a key, and an HTTP client cannot drive rpcbind.

The 127.0.0.1 listeners:

- OpenFGA HTTP 8080 and gRPC 8081: closed by the preshared key (spike:openobserve-model-provider/3).
- OpenFGA metrics on 2112: read-only.
- Alloy's OTLP receivers on 4319 and 4320: they take spans and logs, ingest that an OpenObserve editor or admin, the only users who can set an outbound URL, already has.
- systemd-resolved on 53.

So with OpenFGA keyed, `ZO_SSRF_ALLOW_LOOPBACK` gives an OpenObserve user no write path they lack today. The decision record states this exposure.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/listeners.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/listeners.sh`, which the command used
