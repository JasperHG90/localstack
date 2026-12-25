---
type: verdict
title: 'Verdict: cluster-maintainer-sandbox plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of cluster-maintainer-sandbox: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-25T12:27:02+00:00'
slug: cluster-maintainer-sandbox
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revised plan can go ahead. All three round 1 findings are resolved, and I found no new risk that would break it. The notes hold three points for the eval and the build, the first of which matters for security.

## Checked

- Read the revised plan in full, spike 3 (outcome, output, run record and the source of its Go probe), my round 1 verdict, and the local-run and deploy plans again.
- Spike 3 answers risk 3 as worded. With Landlock and the seccomp filter on, the listener returned 200 to another container and the allowed HTTPS host was reached through the proxy. Direct TCP, a UDP send, a DNS lookup and an unlisted host were refused.
- The same output supports the plan's claim about open listeners: with seccomp alone all four reuse attempts reached another host, and with Landlock's TCP rules all four were refused.
- The outcomes' kinds, goals, fixes and needs match the prose.
- The eval has no rows yet, so I could not compare it with the plan. I ran no code this round.

## Findings

- **p1**: resolved. The way out is now enforced inside the image, listed as a risk, and settled on arm64 by spike 3.
- **p2**: resolved. The floor is Landlock ABI 4 (Linux 6.7), older kernels are refused, and candidate nodes are checked before deployment. No node's kernel has been measured yet, so this may rule some out.
- **p3**: resolved. The proxy is its own outcome, O2, with its program and the HTTP client in touches, and the Grafeo file is in O1.

## Notes

- Make the seccomp refusal of `MSG_FASTOPEN` a requirement with its own eval row. Spike 3 used it as a second guard, and the plan does not mention it. Landlock refused fast open on the 7.2 kernel tested, but from memory, which I did not verify, older kernels let it bypass Landlock's connect rule. A kernel at the ABI 4 floor could then have a hole that tests on this machine cannot show. The spike tried the rule with `sendto` only, so test `sendmsg` and `sendmmsg` too.
- Both programs' `main.go` must change, to open the listener before applying the limits. O1's touches do not list them. This does not alter the split, so it is not a finding.
- The spike's filter supports arm64 and riscv64 only. An image for amd64, which firebat needs and local-run allows, also needs the x32 check the spike names.
- No spike ran Grafeo with the socket filter. Spike 2 blocked only execve and execveat, and says a stricter filter needs its own check. The O1 tests in the built diagnostician image should therefore open, write and reopen the graph with the full filter on.
- The deploy stub still mentions checking only the board's kernel. It should cover any candidate node, and ABI 4 in particular.
