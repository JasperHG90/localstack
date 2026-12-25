---
type: verdict
title: 'Verdict: cluster-maintainer-local-run plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of cluster-maintainer-local-run: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-25T12:21:33+00:00'
slug: cluster-maintainer-local-run
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

"No risks" is not right. The idea is sound and small enough for one ticket, but as written a justfile and a compose file cannot deliver it. The images cannot be pointed at a fake GitHub, the fakes are not runnable programs, dry run hides what it would file, and a riscv64 image cannot start on this machine with its sandbox on. All four can be fixed by revising the plan.

## Checked

- Read this plan, the sandbox, split, deploy and orchestrator plans, the three spike READMEs with the end of their output, and the split verdicts. This ticket's eval has no rows yet.
- Read PR 23's main.go, repo.go, api.go, justfile and README, maintainer.go from its tools down, and the fakes in agent_test.go and maintainer_test.go.
- Docker 29.9.1, buildx and compose work in this container, which is arm64. I did not check whether CI could run the end-to-end check.
- Ran one probe, `docker run --rm --platform linux/riscv64 python:3-alpine`, making the system calls directly. The Landlock version call returned -1 with errno 38 (ENOSYS). Loading an allow-all seccomp filter after no_new_privs returned -1 with errno 22 (EINVAL). I removed the image afterwards. The probe is not recorded as a spike.
- I did not run PR 23's code, build an image, or test whether OpenObserve and agentgateway are reachable from here.

## Findings

- **p1**: main.go reads MODEL_URL and OPENOBSERVE_URL from the environment, so those two can point at fakes. The GitHub API and archive hosts are literals, and split and sandbox do not plan to change that. Two ways out. (a) Make both addresses settings, and let compose give the proxy a different host list. Then add the changed Go file and the proxy's list to `touches`, and say who may set them, since the GitHub token goes to that address. (b) Leave the images untouched and answer for those host names inside the compose network, which needs a test certificate the sandboxed program can read. I recommend (a). If (b) is chosen, it needs a spike: "Can an unchanged, sandboxed image reach a fake api.github.com over TLS through the forward proxy?"
- **p2**: add the fakes program and its image to O1's `touches`. It must also serve a repository archive holding the files components.yaml pins, or the update check finds only errors.
- **p3**: `OpenIssue` and `OpenPR` in repo.go need to output the title, body, branch and changed files in dry run. Add that file to `touches`, and decide which outcome owns it. O1 fits best, because the Intent expects the preview in the default mode and O2 already needs O1.
- **p4**: the deploy ticket has not chosen between the riscv64 board and an existing node. Say that the local run builds the same Dockerfile for the host's architecture. For riscv64, the binary, its statically linked Grafeo and the board's sandbox are then checked only at deployment. List this as a risk, settled by that wording or by the operator accepting it, because the operator asked to test before deploying.

## Notes

Not findings, for the builder and the eval:

- `DRY_RUN` counts as set for any non-empty value, so `DRY_RUN=0` still means dry run. That errs on the safe side.
- Live mode can use a read-only GitHub token, which keeps writes off even if DRY_RUN is lost.
- PR 23's README warns that the OpenObserve login must not read traces. Live mode should use a narrow login, not the root one.
- Live answers write to MEMORY_DIR. Keep the fake and live data folders apart, or invented facts will show up in live answers.
