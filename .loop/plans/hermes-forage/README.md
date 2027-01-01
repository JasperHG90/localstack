---
type: plan
title: 'Plan: hermes-forage'
description: "Hermes reads web pages through forage, a service of our own on the MacBook, and searches as before."
tags:
- plan
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:08:01+00:00'
slug: hermes-forage
epic: null
depends_on: [hermes-market-plugins]
priority: null
schema_version: '2.0'
---

# hermes-forage

Relayed from: none

## Intent

On 2027-01-01 the operator asked for forage on the MacBook, and after the first spikes chose it for reading pages only.
Hermes now reads pages through free services of outside companies. Forage reads them itself: with plain HTTP, and in a
browser when a page needs one. Searching stays as it is, because forage took a median of 21.7 s for a search and only 33 of
60 results had the exact link (spike:hermes-forage/4).

It is a Nomad job of its own in the Mac's VM `sandbox`, under gVisor, with the image of release 1.4.5 pinned by digest. It
listens on the Mac's loopback only, and gets no token. Its plugin, from commit
`52a543779b259bfc77f2a94cacd0128a7f0d12aa`, comes with the deploy, in the way ticket hermes-market-plugins fetches its
plugins, and makes `web_extract` use it.

`web.extract_backend: forage` alone is not enough: Hermes then uses the plugin for searching too, and no setting stops that
without losing the free services' turns (spike:hermes-forage/7). So the deploy changes one thing in the copied plugin:
`is_available()` in `provider.py` returns `False`. Searches then went round the free services and pages went to forage.
When the change cannot be made, because the code no longer matches, the deploy keeps the last copy and warns.

When forage is down, Hermes reads the page through a free service, as it does today. `web.keyless_rescue: false` would stop
that, and the plan leaves it on, so that reading keeps working.

The image takes 3.9 GB of disk. Forage may use 4 GB of memory, which the operator asked to set higher than the 2 GB of the
first spikes. Five heavy pages at once took 2.9 GB at most (spike:hermes-forage/6). Forage opens five browser pages for each
of its two workers, and ten left only 0.3 GB, so the plan sets `server.workers: 1`. That this brings the limit to five is
read in its code, and the build checks it. The VM's 20 GB are already given out: 12 to `hermes-runtime`, 6 to
`hermes-ship-runtime`, 2 for the rest. So the 4 GB come out of `hermes-runtime`, which goes to 8.

Forage fetches any address the model names. Its own check refused four private addresses, but on Docker's default network it
could connect to both of Hermes's proxies and to the sandbox beside it (spike:hermes-forage/5). So it gets a Docker network
of its own, with the bridge `forage0`, whose firewall rules allow the internet and nothing private. That held in a temporary
VM, also after a restart (spike:hermes-forage/10). The container has to write its own name servers, as
`hermes-ship-runtime` does, or no name resolves.

The template `sandbox.yaml.j2` only reaches a new VM. In the running one the operator's Mac gets the rules first and the
network after, by steps on the page of the node, without a rebuild. The order counts: with the network and the old rules,
forage reaches both proxies. Do not rebuild the VM for this: a temporary one hung twice while it was set up
(spike:hermes-forage/8, spike:hermes-forage/9), for a reason not found.

## Problems

- P1: Hermes reads web pages through free services of outside companies, which see every page it asks for.

## Goals

- G1: Hermes reads web pages through a service the operator runs.

## Outcomes

### O1: web_extract answers through forage, web_search works as before, and forage reaches only the internet
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/services/hermes-forage.hcl`, `deployments/applications/services.tf`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes-runtime.hcl`, `bootstrap/roles/macos_node/templates/sandbox.yaml.j2`, `.okf/nodes/macbook.md`, `.okf/components/hermes.md`
- checked by: tests of the jobs, the configuration and the firewall rules, and live: a page read through Hermes, a search that does not reach forage, and refused connections from forage's container to the proxies, the sandboxes and the lab
- seen by: operator

## Could invalidate this plan

- R1: Chromium does not run in forage's image under gVisor with the capabilities we allow. Settled: it runs with none
  (spike:hermes-forage/1).
- R2: Five heavy browser pages at once, forage's limit for one worker, need more than 4 GB. Settled: 2.9 GB at most
  (spike:hermes-forage/6).
- R3: With forage's plugin on, `web_search` cannot be kept on the free services it uses now. Settled by the change in the
  copied plugin (spike:hermes-forage/7).
- R4: A Docker network of forage's own with its own rules still reaches Hermes's proxies, a sandbox, the VM or the lab, or
  does not reach the internet or answer on the Mac's loopback. Settled: with the rules loaded first, all of those were
  dropped, and the internet, DNS and the Mac's loopback worked (spike:hermes-forage/11). The run without rules is
  spike:hermes-forage/10, which exited 1 because its own script had just cleared Docker's rules.
