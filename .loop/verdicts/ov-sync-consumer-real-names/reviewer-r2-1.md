---
type: verdict
title: 'Verdict: ov-sync-consumer-real-names reviewer round 2'
description: 'reviewer verdict for round 2 of ov-sync-consumer-real-names: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-02T10:32:14+00:00'
slug: ov-sync-consumer-real-names
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

The two findings sent back are fixed for this ticket. This branch, its
history, the ticket's own `.loop` files and every ref pushed to GitHub hold
none of the scrubbed names, and the component page now names the kept
characters correctly. The round still fails on two things the scrub itself
caused. A loop event committed to local main after the rewrite writes the
employer name again (f4); it is not pushed yet, so it must go before the next
push. And the "renames" in the inherited base are not inert: they change a
hand-seeded Vault path, an environment variable and an alert regex that the
running cluster depends on (f5). The next `terraform apply` of the
applications root re-registers bifrost against a secret path nobody has
seeded.

## Checked

- Gates: `loopctl gate stamp` from the worktree gave `stamp green:
  0c9390ea4655e0f54c7627b37077965049ec7b3685e39a8b737710a0829cc2ee`, with
  pre_commit, cli_tests and rows r1 to r7 (with r6b) all passing.
- Names, current trees: `git grep -iE` with the briefing's pattern (word
  match for the short one) over the worktree and a plain `grep -rI` over its
  files: zero hits. Same over the main checkout and `git grep main`: one hit,
  f4.
- Names, history: `git log -p` and commit messages of
  `loop/ov-sync-consumer-real-names`: zero. Of local `main`: messages zero,
  patches one hit, the f4 file, added by commit d697fea4 (`loop: ask route`).
- This ticket's `.loop` files (`evals`, `events`, `plans`, `spikes`,
  `tickets`, `verdicts` for the slug) in the main checkout: zero files match.
- GitHub, read only via `git ls-remote origin`: `heads/main` a862ca4b is an
  ancestor of local main (local is 19 commits ahead, and d697fea4 is not
  in the pushed range). `hermes-add-gh-cli`, `worktree-add-nats-mlflow`,
  `worktree-fix-localstack-3-hermes-memex`, `worktree-revert-tool-output-cap`
  and tag `cli-v0.2.0` (tag object and commit) match local refs. Each pushed
  ref's history and messages: zero hits.
- f3: `.okf/components/ov-sync-consumer.md` now matches `keepRune` in
  `mapping.go` (U+0080 to U+02AF, Cyrillic 0400-052F, Arabic 0600-077F, and
  CJK, kana and Hangul ranges, plus `\w`, `-`, `.`).
- Diff between round trees outside `.loop` and the Go package, read word by
  word: every change is a name swap, plus the one-space realignment in
  `deployments/applications/services.tf` that `terraform fmt` wants after the
  shorter local name. No other attribute moved. The swaps in
  `services.tf`, `services/bifrost.hcl`, `grafana/alert-rules.yaml` and
  `grafana/bifrost.json` change runtime values, which is f5.

## Findings

- f1, resolved. The ticket's spike, verdict and findings files and the
  branch history are clean, as are all refs pushed to GitHub.
- f2, resolved. `TestResponseLocationRecorded` now deletes both keys and
  fails unless both recorded locations are empty.
- f3, resolved at `.okf/components/ov-sync-consumer.md:130`. One remark, not
  a finding: the edited line now runs well past 80 columns.
- f4, open, blocking. d697fea4 on local main adds
  `.loop/events/untracked/judgement-inputs/ba15d05d...json`, whose `ask` text
  names the old local name of the work Ollama key, employer name included.
  It defeats f1's purpose the moment main is pushed. Reword or drop the event
  through loopctl and rewrite that unpushed commit before any push, then
  re-run the history grep on main.
- f5, open, blocking. `services.tf` documents the Ollama work key as
  "Externally seeded in Vault (not Terraform-managed)", and the scrub changed
  its path to `default/bifrost/ollama-work`, the template variable, and the
  `OLLAMA_KEY_*` env name in `services/bifrost.hcl`. The live secret is still
  at the old path, so on the next apply the bifrost template waits on a
  missing secret and the allocation does not start. The Grafana alert at
  `grafana/alert-rules.yaml:522` and the panel at `grafana/bifrost.json:196`
  now exclude `ollama-(globex|acme)`, placeholder names that match no live
  key, so the keys the regex used to silence will page. The two `.okf` pages
  (`components/bifrost.md:50`, `components/terraform-roots.md:156`) now state
  the new Vault path as fact. Fixing this needs the operator: copy the secret
  to the new path before apply (and say so where the seed commands live), and
  either rename the excluded keys in their live config or choose a regex that
  does not depend on their names. This came from the rewritten base, not this
  ticket's diff, and it is already on remote main, so blocking this ticket
  does not stop it reaching an apply. I mark it blocking so it is not lost.

## Notes

The local-only `refs/loop/*` snapshot trees still hold names: 174 of 176
refs match, including `refs/loop/ov-sync-consumer-real-names/r1` (30 files).
`r1-fixed` and `r2` for this slug are clean. GitHub also still serves
`refs/pull/4/head` to `refs/pull/7/head` at the old, unrewritten commits;
each holds the client name eight times (a NATS guide from April 2026). A
force push cannot change `refs/pull/*`. Removing them needs a GitHub support
request to purge those refs and cached views. `refs/pull/12/merge` points at
an object not present locally, so I could not check it.
