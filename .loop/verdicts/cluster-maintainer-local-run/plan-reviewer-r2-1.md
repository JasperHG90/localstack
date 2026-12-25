---
type: verdict
title: 'Verdict: cluster-maintainer-local-run plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of cluster-maintainer-local-run: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-25T12:27:11+00:00'
slug: cluster-maintainer-local-run
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revised plan can go ahead. All four round 1 findings are resolved, and I found no new risk that would break it. One dependency on the sandbox ticket, the proxy's host list, should be settled while that ticket is built. It is described in the notes.

## Checked

- Read the revised plan, the revised sandbox plan, the README of spike:cluster-maintainer-sandbox/3, the sandbox round 1 verdict, and the split and deploy plans. This ticket's eval still has no rows.
- Read the split ticket's work in progress in its worktree: cmd/maintainer/main.go, internal/maintainer/handler.go and the justfile, plus a search for the GitHub addresses and DRY_RUN. The hardcoded addresses and the DRY_RUN setting are in handler.go, and the dry-run branches are in repo.go. Those are the files O1 lists.
- The sandbox now needs Landlock ABI 4. The spikes measured ABI 10 on this machine's kernel, so the sandboxed images can start here.
- The outcomes match the prose: the dry-run preview is in O1, and O2 adds only live mode and needs O1.
- I ran no containers this round, and did not check that OpenObserve and agentgateway are reachable from here.

## Findings

- **p1**: resolved. Both GitHub addresses become settings, and another address is accepted only with DRY_RUN set, which limits where the token can go.
- **p2**: resolved. O1 names `cmd/fakes/main.go`.
- **p3**: resolved. The maintainer prints title, body and changed files, and O1 owns that with repo.go in its touches.
- **p4**: resolved. The plan says the local build is for this machine's architecture, and that the riscv64 image first runs on the board.

## Notes

Not findings:

- **Proxy host list.** The sandbox plan says "a fixed list of hosts per program". The fakes must be on the list the local run uses. If the sandbox ticket makes the list a setting, compose.yaml can supply it and this plan holds as written. If it compiles the list in, this ticket must also change `cmd/proxy/main.go`. A setting is the better choice.
- **Plain HTTP.** Spike 3 tested the proxy with HTTPS through CONNECT only. If the fakes speak plain HTTP, the proxy must forward that too, or the fakes need a test certificate.
- **Live mode and the token.** Live mode sets DRY_RUN, so it also accepts another GitHub address. Eval rows should check that live mode uses the real address, and that an address override without DRY_RUN is refused. A read-only token is safer still.
- **riscv64 gap.** The operator asked to test before deploying, and on the board that is not fully possible. Tell them. The deploy stub mentions checking the kernel, but not that the image's first run happens there.
- From round 1, still useful: use an OpenObserve login that cannot read traces, and keep the fake and live memory folders apart.
