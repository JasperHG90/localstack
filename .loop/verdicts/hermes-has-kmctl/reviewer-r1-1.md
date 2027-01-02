---
type: verdict
title: 'Verdict: hermes-has-kmctl reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-has-kmctl: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T02:19:24+00:00'
slug: hermes-has-kmctl
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says, and each eval row's test checks its `fails_when`. One sentence on the component page is wrong about which kmctl release runs in a clone with a pin. It is a plain wording fix that need not come back.

kmctl here needs no decision record of its own.

## Checked

- **Gates, run.** `gate_stamp` is green on 8fc1735d6cc2: `pre_commit`, `cli_tests` and r1 to r8, none cached.
- **Rows, read.** I read each test against its row, with the helpers it uses. I made no mutation runs.
  - r1 and r2 compare the Dockerfile and the role with the same full commit. r2 also follows the real link that the config task makes.
  - r3 and r4 run the rendered config task. r4 has the loop plugin in place and only kmctl missing, and checks that config.yaml was not written.
  - r5 compares the command, protocol and all arguments but the last with loopctl's. r6 and r7 read the rendered config. r8 looks for the words in one paragraph.
- **Config task, read.** The check for folders comes before any write. `rm -rf` on the link removes the link and not the fetched files.
- **Role, read.** The new source is last, so the steps that read entries 0 and 1 are unaffected. The fetch task takes any public repository and commit.
- **Plugin updates, read.** kmctl's guide says Hermes updates plugins by itself. `auto_apply: false` and `auto_update_check_hours: 0` are already set.
- **kmctl's release choice, run.** With 1.5.0 and an empty cache, on this worktree: `check --path` would hand over to v1.2.0, `mcp` started outside the clone hands over to nothing, and `briefing` did not hand over. In the source, only the command line's entry point hands over; no MCP tool does.
- **Accepting a decision, read.** The tool writes only after the dialog is accepted, and refuses a client without dialogs.
- **Decision record, judged.** Not needed. The commands run in the sandbox by ADR 0066, and the split of plugin on the Mac and tool in the image, with its limits, follows ADR 0093. This repository already uses kmctl. Tests enforce the details: one commit, root's folders, a stop when files are missing, and Telegram only.
- **Not checked.** The playbook on the Mac, the full new image, ssh to the server under gVisor, and a live Hermes.

## Findings

- **f1** (docs, not blocking): "A clone that pins another release of kmctl runs that one" holds for the command only. Hermes's tools are always 1.5.0, also on a clone of this repository, which pins 1.2.0. The briefing uses 1.5.0 too until the pinned release is in uv's cache. A reader who debugs a difference between the two would be misled. The comment in config.yaml is right.

## Notes

- The image resolves kmctl's dependencies afresh at each build, so two builds of one tag can differ. The plan review said this too. It asks for nothing now.
- After the apply, a first check in Telegram is to ask Hermes for `decisions` on a clone with `.okf/`, by absolute path.
