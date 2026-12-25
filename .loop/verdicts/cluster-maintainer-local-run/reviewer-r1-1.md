---
type: verdict
title: 'Verdict: cluster-maintainer-local-run reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-local-run: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-25T21:30:18+00:00'
slug: cluster-maintainer-local-run
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. One command starts the deployable images against the fakes, a question gets an answer, and an update check prints the title, body and changed lines while filing nothing. Another GitHub address is refused without DRY_RUN. Three non-blocking findings remain: two in the README and one weak test.

Live mode was not run. I checked it through its resolved configuration in r4 and by reading the code.

## Checked

- Gates: `gate_stamp` is green on tree 911aa21a, with pre_commit, cli_tests, r1, r2, r3, r4 and r6 all exit 0 and not cached.
- By hand, from a scratch copy in fakes mode: `ask` with a quote and a semicolon in the question, `ask` to the maintainer, `check`, `logs` and `down -v`. All worked, and no container, volume or network was left.
- Mutations in the scratch copy:
  - r3 fails when the address refusal is removed.
  - r2 fails when DRY_RUN is ignored.
  - r1 fails without the seccomp filter, and when the outside network is open.
  - r4 fails when DRY_RUN is taken from the shell.
  - r1 still passes without Landlock (f3). `just test-sandbox` fails on that same mutation.
- r5 (judgment): passes. The README shows both modes, asks for a GitHub token that can only read this repository and an OpenObserve login that cannot read traces, and says the riscv64 images are not tested here. The claim that `viewer` can read traces matches `.okf/components/openobserve.md`. f2 is about what else the section should say.
- C4 diagrams, read against the settings, handlers, proxy and compose files: callers, the Hermes refusal, one proxy per agent, the optional Nomad link, the memory and the credentials each agent holds all match. The color key does not (f1).
- Code read: repo.go, handler.go, cmd/fakes, both compose files, the justfile, the Dockerfile, sandbox.go, the proxy. Every write path (`OpenIssue`, `OpenPR`) returns before posting in a dry run.
- ADR 0069 and 0070: only the status and the acceptance record changed.
- Private data: none found in the diff. The lab host names and model names are already in tracked files, and `local/` is in both .gitignore and .dockerignore.

## Findings

- f1: only `scope` and `ext` have a class. The other nodes take the theme's color, so "white is the lab's own" is false on GitHub. I know this from Mermaid's default theme and did not render it. Give those nodes a class of their own, or reword the key. In the container diagram, the arrow from the maintainer's proxy to GitHub should also mention reading this repository, which every run downloads.
- f2: add three short facts to the live mode section. Say live mode has not yet given a real answer. Say the token is a Vault identity token with audience `agentgateway` (`gateway.yaml` checks a JWT or a virtual key). Say `just mode=live down` stops it, because each mode is its own Compose project.
- f3: assert one Landlock effect in the local run, or say in the test that `just test-sandbox` covers Landlock. Not blocking, because that suite catches the removal on the same images.

## Notes

- `just ask QUESTION maintainer` works but is not in the README. In that case the dry-run text goes to the maintainer's log and not to the answer.
