---
type: verdict
title: 'Verdict: sandbox-reads-through-forage reviewer round 1'
description: 'reviewer verdict for round 1 of sandbox-reads-through-forage: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T19:12:19+00:00'
slug: sandbox-reads-through-forage
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. The firewall, the relay, the switched-off list and cache, and record 0095 hold up. Two small text fixes remain, and neither needs a second look.

## Checked

- **Gates.** I ran `gate_stamp` again: green on fingerprint e4a42c61, with pre_commit, cli_tests and r1 to r9 all exit 0.
- **Checklist.** The briefing named no entries, and the round's placeholder verdict has `checklist: null`.
- **Firewall.** Read every chain. Only `docker0` jumps to `fence`, which has 3672 before the private drop. `ship_fence` allows 1936 only, and `forage_fence` no port. The VM's own `output` chain also jumps to `fence`, so the VM itself may dial 3672 too, as it may 1934 and 1936. I ran the extraction `sed` of step 1 on the node page against the new template, and it prints the full new table.
- **The sed and grep lines.** Ran them on a copy of forage's `config.example.yaml`, which its Dockerfile copies to `/etc/forage/config.yaml`. Exit 0, and the diff is exactly `workers: 1` and the cache's master switch. The second grep looks inside the cache section only, so another section's `enabled: false` does not pass it.
- **The removed tmpfs mount.** In forage's `app/`, only `reqlog.py` names `/var/lib/forage`, and `record()` returns first when the log is off. The mount is unused. Its comment on addresses in the task log is still on the Hermes page.
- **What forage still shows.** Read its routes. With the list and cache off, `/admin/requests` is empty. `metrics.py` says that no URL, query or hostname becomes a label, as record 0095 says.
- **Eval rows r1 to r9.** Read each test against its `fails_when`. Each asserts the behavior. The refactored `start()` reads the output until every stub has closed it, so it waits for background relays without a timer, and the old fixture's users keep their inputs.
- **Docs and record 0095.** Compared with the code and spikes 1 to 3. The dated lines in 0066, 0078 and 0091 are true. The deploy order is right: apply first, then load the rules.
- **Not done.** I planned to break the code in a throwaway copy to see the tests fail. The review freeze guard refused the command and I did not work around it, so test strength is judged by reading. I did not touch the Mac or anything live, so the live path to 3672 is unproven, as the plan says.

## Findings

- **f1** (nit, not blocking): the comment on the stub's rename points at a loop that this change deleted. Say what the rename is for now, or drop the comment.
- **f2** (docs, not blocking): `SOUL.md` lists what the sandbox reaches and leaves out forage. Add `http://127.0.0.1:3672`. The file is not in the plan's `touches`. The same line says 16 GB of memory, while the job has 8 GB. That was wrong before this change, and can be fixed with it.

## Notes

- The node page does not say that image 0.1.7 must be pushed before the apply, or that the scraper's skill needs `"engine": "trafilatura"` before the rules are loaded. The plan puts the second in the pull request, so make sure it is there: without it, some lists silently lose their links.
