---
type: verdict
title: 'Verdict: hermes-runs-the-loop reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-runs-the-loop: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T22:08:46+00:00'
slug: hermes-runs-the-loop
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The image, role, job and config do what the plan says, and the gates are green. Four findings, none blocking. Three are short gaps in the skill's procedure, found by comparing it with loopctl 4.4.1. One is a missing decision record.

## Checked

- **Gates:** I ran `gate_stamp hermes-runs-the-loop`: green, fingerprint 4f89a4fc, nothing cached. Both gates and every command row passed.
- **Rows r1 to r14, r16, r17:** I read each test. Each asserts its row's fails_when. r1 and r2 run the real rendered config script. r11 evaluates the real justfile.
- **r15 (judgment):** holds. I read the skill against each clause. Setup, empty state and `--replace` all need a yes in the chat, and no answer is a no. The two "no" branches match the plan. A missing tool stops the work, and no way round a gate is offered. State is pushed after a landing, and divergence stops and asks. f1 to f3 are gaps beyond that row.
- **fetch_loop_harness.sh:** the `.git` test and the commit comparison keep `reset --hard` and `clean` inside its own folder, also when the folder is new, half made or inside this repository. It stores a credential helper, not a token. `.cache`, the wheel and constraints.txt are ignored by git.
- **Config step:** the check runs before any write. `rm -rf` on the link removes only the link.
- **MCP server:** compared with the harness's own page for Hermes over ssh at the pinned commit. The differences (strict host key, port, no PATH export) fit this sandbox.
- **Profiles:** Hermes's source keeps one plugin manager per profile home, so the claim that `ship` does not get the plugin agrees with it.
- **loopctl behavior:** I ran `init --land pr`, `state pull --none`, `state pull` and `state push` in a throwaway repository, and read landing.py and statesync.py.
- **Client data:** a search of the added lines for ticket-id patterns found nothing, and I saw no client names in the diff.
- **Not verified:** the playbook on the Mac, the amd64 image, a live Hermes, and that the image's package on ghcr.io is private. I did not rebuild the image. I found no page that claims a live run.

## Findings

- **f1:** `loopctl init` makes `loop-state` only in the clone, and with `land = "pr"` the config is not committed either. In my trial the remote had no branch after init, and `.loop/config.toml` was there, which is the Step 5 row. There `state pull --none` refused with "already exists in this clone", and a plain pull refused too. `loopctl state push` right after init worked. Fix: add that push to the end of the Yes branch in Step 4.
- **f2:** Hermes has to guess how to start empty. Name `loopctl state pull --none` in the Yes branch of Step 5.
- **f3:** the plan wants finished work to arrive as a pull request in any repository with the branch. `land` defaults to `merge`, and `land_prefix` has no effect then. The push proxy does not allow main, and `state push` refuses while a done ticket's commit is not on the remote, so the work ends stuck in the sandbox. Fix: in Step 3, read `land` in `.loop/config.toml` after the pull. When it is not `"pr"`, stop before building and ask the operator. In Step 6, say that the warning about gh is expected and that Hermes opens the pull request with the `github` tools instead.
- **f4:** ADRs 0066, 0088 and 0091 record comparable choices for Hermes. This one also has rejected alternatives: a public harness repository, or a token in the image build. Write a draft with kmctl's `new`; the operator accepts it.

## Notes

- Removing the leftover ADR 0080 link from the component page is right: that record is deprecated, and the same bullet cites ADR 0091.
