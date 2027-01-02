---
type: verdict
title: 'Verdict: hermes-forage reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-forage: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T02:14:48+00:00'
slug: hermes-forage
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks: pages go to forage, searches stay on the free services, and forage's network has its own fence. I found no defect in the job, the firewall rules or `setup.sh`. Four plain text fixes remain, none of which needs a second look.

## Checked

- **Tests.** I ran `test_hermes_forage.py`, `test_macbook_node.py` and `test_hermes_asks_diagnostician.py`: 84 passed. I did not run the full gates again. The dispatcher said they are stamped green on this tree, and I did not check that stamp.
- **Rows r1 to r25.** I read every test in `test_hermes_forage.py` against its `fails_when`. Each asserts the behavior on the rendered job, the template or a real run of the script.
- **r26 (judgment): holds.** The page says to write the rules into the VM's file first, to do it before the job is deployed, that forage reaches both proxies with the old rules, and not to rebuild the VM. f1 is about how two commands are typed.
- **r27 (judgment): holds.** The page has the split between pages and searches, the change to `is_available()` and why, the free service that gets an address, 8 GB for the runtime and 4 for forage. f4 is about the exact condition.
- **setup.sh.** Terraform writes `config.yaml` with `yamlencode`, which quotes the key, so the grep matches. What is left is `web: null`, and Hermes reads that as `or {}` in the paths I read. The sed, run on the pinned `provider.py`, changes one line. Its syntax, `cmp -s` and `grep -v` are also valid for BSD tools, by reading; nothing ran on macOS.
- **The container's command.** The sed, run on the pinned commit's `config.example.yaml`, which the Dockerfile copies to `/etc/forage/config.yaml`, changes only `server.workers`. The image has no USER or ENTRYPOINT, so root writes files it owns and needs no capability. A restart gets a fresh container.
- **Nomad options.** Port, network, `command` and `security_opt` have the shape `hermes-ship-runtime` uses. `init` and the tmpfs mount are new here and were read only. The memory and CPU requests fit the node.
- **Firewall.** `forage0` is in the forward, input and output chains, and its fence has no accept for 192.168.5.2. The sed in step 1 of the node page prints the whole table, without the heredoc's end.
- **Hermes 1.1.2.** A named extract backend is used without asking `is_available()`, and `web.extract_backend` does not steer searches.
- **Diagram.** The PNG shows forage and its arrow, as the source does.

## Findings

- **f1**: steps 2 and 3 in `.okf/nodes/macbook.md` need `/opt/nomad/lima-2.3.2/bin/limactl`. The role adds no link and no PATH entry. It fails loudly, so it is not blocking. While there, consider a check between the two steps that `forage0` is in the loaded table: an empty file also loads without an error, and the network would then open with the old rules.
- **f2**: `requests.jsonl` is on the tmpfs, but `app/main.py` sets the root logger to INFO. httpx logs `HTTP Request: GET <url>` at that level, and `app/extract.py` logs addresses too. `macbook-observability/config.alloy` ships every allocation's stdout and stderr. This is from reading the code, not from a run. Correct the comment, or turn off this task's log collection if the addresses should not be kept.
- **f3**: add a dated line under Corrections in ADR 0088: 8 GB since this change, because forage gets 4.
- **f4**: `_fetch_with_rescue` in Hermes's `tools/web_tools_extract.py` rescues on an exception, a timeout or a failure of the whole batch. Say that in the bullet in `.okf/components/hermes.md`.

## Notes

- Not proven anywhere: the real image started by Nomad on the Mac. The first deploy has to show it.
- On a VM without the image, the 1.1 GB compressed download has to finish within Nomad's default five minutes, or the first apply reports a failed deployment. The spikes ran this digest in the live VM, so it may still be there.
- The alert `HermesDown` does not cover `hermes-forage`, and `docs/reference/monitoring.md` says so correctly. Reading falls back to the free services meanwhile.
