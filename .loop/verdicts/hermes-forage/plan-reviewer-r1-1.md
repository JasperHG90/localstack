---
type: verdict
title: 'Verdict: hermes-forage plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-forage: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T20:41:53+00:00'
slug: hermes-forage
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk breaks the plan. R1 to R4 are each settled by a spike whose output answers the risk, and the other questions raised for this round have workable answers in the repository or the sources. All of this was read, not run.

## Checked

- **Memory.** The node offers Nomad about 28 GB (32 GB less the 4 GB reserved in `nomad.hcl.j2`). The reservations come to about 18 GB with forage at 4 GB and `hermes-runtime` at 8, and to about 22 GB if forage is placed before the runtime shrinks, so the order of the two updates does not matter. In the VM the caps are 8 + 6 + 4, which leaves the 2 GB that `test_the_runtime_keeps_its_limits_under_docker` demands.
- **The changed plugin.** `is_available()` appears once in `provider.py`, and spike 7 case 8 ran the changed form: searches took turns, pages went to forage. In Hermes 1.1.2, `web_tools.py` reaches a plugin for search only through `is_available()`, and `extract_backend` is used without asking it.
- **A failed first deploy.** Search cannot move to forage: with no plugin there is nothing to move to. See Notes for page reading.
- **`server.workers: 1`.** Forage reads the value from YAML only, at the path in `FORAGE_CONFIG`. The container's command can write or edit that file, as it must already do for `/etc/resolv.conf`, so the VM seeing no file of the Mac is no obstacle.
- **The network.** Spike 11 loaded the rules and then made the network in a running VM. `hermes-ship-runtime` already uses `network_mode` with a network made this way. If Terraform applies first, I expect forage's container to fail to start, not to fall back to another network. The VM's existing rules and the other jobs are not touched.
- **A key.** From reading the rules, a container on `docker0` or `ship0` cannot reach forage: `fence` and `ship_fence` drop 172.16.0.0/12 and every port of 192.168.5.2 but the proxies', and `input` drops new connections to the VM. That leaves programs on the Mac itself. Spike 11 lists connections from the sandboxes to forage as not tested.
- **Pull request 282.** The plan depends on that ticket. Its fetch block names its own archive and folder, so a second block can follow it.
- **Facts.** Problem, goal, outcome and `touches` match the prose.

## Findings

None.

## Notes

For the build, none of them blocking:

- If the download or the change fails on the very first deploy, `web.extract_backend: forage` names a service that is not registered. Hermes then answers `web_extract` with an error and does not use a free service (`_resolve_extract_provider` and `selection_exists`). Page reading stays off until a deploy succeeds. It is loud, but the plan's "reading keeps working" does not cover it. Setting `extract_backend` only when the plugin is there would.
- The change has to be made and checked in the downloaded copy before the old plugin is removed.
- The plugin also registers the tool `forage_full_extract`, in a toolset `forage` that Hermes turns on by default for each platform. It skips `web_extract`'s check for secrets in an address and has no free service behind it. The plan does not mention it. `agent.disabled_toolsets` can turn it off.
- The free service also steps in when forage is up but every page of a request fails for a reason other than the site's own HTTP error, not only when forage is down.
- The image's own `config.yaml` differs from the defaults in the code, for example in its per-site settings. Change `workers` in that file instead of replacing it.
- Tests that pin today's values need the change too: `MemoryMB == 12288` and the sum of the caps in `test_hermes_on_macbook.py`, and the `forward` and `input` chains in `test_macbook_node.py`. `touches` does not list them.
- The live check could add a connection from each sandbox to forage's port.
