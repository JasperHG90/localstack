---
type: verdict
title: 'Verdict: hermes-triages-github-issues reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-triages-github-issues: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T10:39:31+00:00'
slug: hermes-triages-github-issues
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The boundary mostly holds: the allowlist, the repository check, the event binding, the operator check and the public path all stood up to what I tried. One hole breaks the central promise that the operator reads what GitHub gets. A draft can carry hidden characters that the check lets through, and the triage run has the operator's memory and profile in its prompt. The posting code also mishandles three failures of GitHub, one of which can double a comment.

The gate stamp I ran is red. `pre_commit` failed because `/tmp` (7.9 GB, 93% full) had no space for the Go linker: `final link failed: No space left on device`. `cli_tests` and all 20 eval rows were green. I ran `just pre_commit` again on the same tree with TMPDIR on another disk and every hook passed, exit 0. So the change does not cause the red, but there is no green stamp yet: free space in `/tmp` and stamp again.

## Checked

- **Tool allowlist.** Read `allowed` and `wrapped` against `tools/deferral.py` and `tools/calls.py` in the pinned Hermes. Hermes unwraps `tool_call` and fires the hook again on the inner tool, so a shape that `wrapped` read differently would still be checked. The background review fork copies the session context, and a skill review needs `skill_manage`, which the run does not have.
- **Reads outside the repository.** Read the GitHub MCP server's URL building. `path` and `branch` are pasted raw, and the character list and the `..` check cover them. `list_issues` encodes its options. `owner` and `repo` must equal the event's.
- **Offline driver in the real Hermes.** All its checks passed: one read reached the server, terminal and another plugin's tool did not run, nothing was posted before approval, and no model ran for the command. I ran it again with canary text in `memories/USER.md` and `memories/MEMORY.md`: both were in the model's request (f5).
- **Failures of GitHub.** Ran the plugin against a loopback server for a missing token, a refused connection, a 502 and a 301 (f2, f3, f4).
- **Public path.** The gateway's match is exact and POST only. The Funnel task runs only for `manager`, which is firebat alone, and a rerun sets the same path. The radxa firewall already lets firebat reach port 8090.
- **Eval rows.** Opened the test of each row r1 to r20. Each asserts its `fails_when`. r13 tries only U+202E, as the row asks, which is why f1 passes it. r16 uses a 500 that the made-up GitHub never took, so it does not see f2.
- **Docs and rules.** The how-tos keep the skeleton, the Terraform blocks are in the right files, `kmctl check` passes, and I saw no client data.

## Findings

- **f1** (blocking). `problem("Looks fine." + variation selectors that encode a text, [])` returns None. Unicode variation selectors are a known way to hide bytes in plain text: 256 of them, one per byte, and they show nothing. With f5 this is a way out for private data: a hostile issue asks the model to encode its memory that way, the operator sees a harmless comment, and approval puts it on a public issue. The error text in `problem` and the ADR's "sees the whole text" promise the opposite. Refuse the default-ignorable characters and the blank ones as well. U+FE0F after an emoji is common, so allow it only there, or strip it before the draft is kept and shown. Add these to the r13 test.
- **f2** (blocking). The code already says of a timeout that GitHub may have taken the request, so it is not sent again. The same is true of a 502, 503 or 504 from GitHub's front end, but those take the "refused" branch, and the reply says "To send what is missing: /triage approve". In my run two POSTs of the comment went out. Treat an unclear 5xx like a timeout for the comment. Labels are safe to repeat.
- **f3** (not blocking). With no token file or no connection, nothing left the machine, yet both parts are marked done and the draft is finished. "Look first." suggests a second try that the plugin then refuses with "There is no such draft". Read the token before the state changes, treat a failed connection as not sent, and for the truly unclear case say that the draft will not be sent again.
- **f4** (not blocking). GitHub documents a 301 for issues that moved. `urlopen` follows it with a GET, gets 200, and the reply says "Posted". Do not follow redirects on a POST, and report it as refused.
- **f5** (not blocking). `agent/agent_init.py` loads the memory store unless the session ignores rules, whatever toolsets the route names. So the run knows more than the issue's repository. Either keep memory out of this run, if Hermes has a way, or name the risk in ADR 0083, in `.okf/components/hermes.md` and in step 2 of the how-to: check the draft for private facts, not only links.

## Notes

- The plan says the role upgrades firebat when it has to. The role refuses and names the command instead. Row r7 allows that and the pages say it.
- `tailscale version` prints the version of the program, not of the running daemon. After an upgrade without a restart they differ. `tailscale version --daemon` shows both.
- An issue that the operator moved to a private repository still answers under its old number by a redirect, which the MCP server follows. The guard cannot see that. The text would reach only the draft.
- Step 4 of the how-to for turning on expects any 4xx, and a wrong route gives 404 too. The `ping` in step 6 is the real check.
