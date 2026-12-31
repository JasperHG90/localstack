---
type: verdict
title: 'Verdict: hermes-ships-an-issue plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-ships-an-issue: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T21:17:00+00:00'
slug: hermes-ships-an-issue
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The three findings are resolved, and I found no new risk that invalidates the plan. The second sandbox rests on evidence from the live VM. What the spike did not cover, a published port under Nomad and memory for two sandboxes, can be fixed in files the plan already touches.

## Checked

- **Spike 3, script and output.** On a network of its own the container reached the internet and port 1936. OpenViking's proxy, the lab's edge, port 8644 and the main sandbox's ssh were closed. The control on the default bridge reached OpenViking and the main sandbox, so the new rules did the closing. The rules fence forwarded and incoming traffic, and drop IPv6.
- **The new design against the repo.** I read `sandbox.yaml.j2`, `hermes-runtime.hcl`, `start.sh` and the runtime's part of `services.tf`. A second job, network and volume fit there. I ran nothing on the VM myself.
- **The other settled points.** Branch name, `build` after `approve`, the count of tries, one run at a time and the report of a run without a pull request agree with each other and with the Hermes source I read in round 1.
- **Facts against prose.** The kinds, needs, fixes and touches match what the prose says changes. The ticket still does not need a split.

## Findings

- **p1.** Resolved. The plan now says the run may be steered and limits the cost with a sandbox that has its own disk and no way to OpenViking or the main sandbox. R3 lists the risk and spike 3 answers it. What remains, public `hermes/` branches, is stated.
- **p2.** Resolved. The plan names the rule of ADR 0085, says what goes out unread and why, and lists the new record 0088.
- **p3.** Resolved. Both files are in O1, with the files for the second sandbox.

## Notes

For the builder. None of these changes the approach.

- The `output` chain in `sandbox.yaml.j2` accepts only `lo` and `docker0`, and then drops 172.16.0.0/12. Traffic from the VM to a published port on the new bridge would probably be dropped there, so Hermes could not reach the second sandbox over ssh. The spike did not publish a port. Add the new bridge to that line and try ssh from the Mac first.
- The provision script stops early on a VM that exists. The new rules and the network need a step by hand, as `.okf/nodes/macbook.md` describes for the last change, and that page needs an update.
- The main sandbox reserves 16 GB of the VM's 20 and may use 18. Choose the second one's limit, and perhaps a lower one for the main, so that two builds at once do not run the VM out of memory.
- Give the second sandbox a host key and a known-hosts line of its own, and leave `OV_PROXY` empty there.
- Its disk stays between runs, so a steered run can leave files for a later one, also outside the work folder. Clearing it between pull requests would limit that.
