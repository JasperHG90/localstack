---
type: verdict
title: 'Verdict: hermes-runs-the-loop plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-runs-the-loop: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T21:25:38+00:00'
slug: hermes-runs-the-loop
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, and the three listed risks are settled by their spikes. One unlisted effect needs a decision in the plan: the commit gate also applies to work outside the loop in any repository that has a `.loop` folder. This repository is one, and its gates cannot pass in the sandbox. This needs a revision, not a rethink.

## Checked

Read, not run: the plan and its facts, spikes 1 to 4 (outcomes and output), loopctl 4.4.1's `hermes_plugin.py`, `entries.py`, `gate.py` and the two how-to pages, the runtime image, the role `macos_hermes`, both job files, `config.yaml`, the two profiles, and Hermes 1.1.2's `plugins.py`.

- R1: spike 2 measured the real plugin code over ssh under gVisor, 1.2 s and at most 2.7 s against a limit of 25 s. It answers the delay. Its own refusal check also shows p1.
- R2: spikes 3 and 4 used the real gateway and answer it, with a stub for loopctl. The ticket's own check from Telegram covers the rest.
- R3: spike 1 answers it.
- Route for the plugin's files: sound. The plugin resolves its link and reads `skills` and `agents` beside its real folder, so a link from `/opt/data/plugins` to the role's copy works when all three folders are copied. The `config` task rebuilds only the plugins it names, so it does not remove the link by accident. The role must run before the job is applied. A missing copy stops Hermes until it has run, which the plan intends.
- Profiles: Hermes keeps one plugin manager per profile home, so the gates do not reach `triage` or `ship`. The build of an issue is unaffected, though it uses the same image.
- ssh: the wrapper in `bin/ssh` changes only `-O exit`, so the plugin's and the server's calls pass through it unchanged.
- The image is private: ghcr.io refuses a pull token without a login.
- Facts and prose agree. One outcome is right, because no part is useful alone.

## Findings

**p1.** `pre_commit_gate` in loopctl's `hooks/entries.py` looks only for a `.loop` folder in the repository. It does not ask whether a ticket is in flight or whether loop state was pulled. Without HALT or a green stamp it refuses. Spike 2 shows it in a clone of this repository: "refused: no green stamp for the current tree".

This repository tracks `.loop/config.toml`, so every clone has the folder. Its gates are `just pre_commit` and the CLI tests, and the plan says the sandbox lacks the tools for them. So no stamp can turn green there. Today Hermes can commit in such a clone and push a `hermes/` branch through the push proxy, which was built for that. After this deploy it cannot, from Telegram, mail, other agents or scheduled jobs. Mail and other agents do not get the loopctl server either.

It also breaks a step of the skill. Step 4 covers a repository with a config and no `loop-state`, and has Hermes ask the operator. When the operator says no, Hermes cannot work without the loop, because the plugin still refuses its commits.

To settle it, the plan should say what happens to ordinary commits in a clone that has `.loop`, and the skill should match. Possible answers: the operator accepts that Hermes's chat no longer commits in this repository until the sandbox has the gates' tools, and uses the issue build, which has no gates; or the operator turns the loop off or halts it in that clone, as root in the sandbox; or the tools come into the image. The first needs only an accepted risk and a line in the skill that says to stop and tell the operator.

## Notes

The plugin also refuses typed input to a background process (`process_manage` write and submit) everywhere, in and out of a repository. Worth one line in the component page; it does not threaten the plan.
