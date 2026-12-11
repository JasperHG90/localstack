---
type: spike
title: Spike openobserve-model-provider/4
description: which TCP listeners on orangepi4a does ZO_SSRF_ALLOW_LOOPBACK put in reach of OpenObserve users who can set an outbound URL?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:20:56+00:00'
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

Listed orangepi4a's TCP listeners with `ss -ltnp`. A loopback URL reaches listeners bound to 127.0.0.1 and to all addresses. It does not reach the ones bound only to 192.168.2.29: Consul serf on 8301, SeaweedFS on 8333, and 9327.

The listeners bound to all addresses (sshd, rpcbind, Nomad 4646, Consul 8500 and 8600, node_exporter 9100, Alloy's UI 12345, oauth2-proxy 4183, OpenObserve 5080 and 5081, a node process on 4182) are reachable from any LAN host already. Nomad and Consul require ACL tokens. Loopback adds reach only to the 127.0.0.1 listeners:

- OpenFGA HTTP 8080 and gRPC 8081: closed by the preshared key (spike:openobserve-model-provider/3).
- OpenFGA metrics on 2112: read-only.
- Alloy's OTLP receivers on 4319 and 4320: they take spans and logs. A user who can set an outbound URL in OpenObserve is an editor or admin and can already ingest into OpenObserve directly.
- systemd-resolved on 53.

So with OpenFGA keyed, `ZO_SSRF_ALLOW_LOOPBACK` gives an OpenObserve user no write path they lack today. The decision record states this exposure.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/listeners.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/listeners.sh`, which the command used
