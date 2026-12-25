---
type: verdict
title: 'Verdict: cluster-maintainer-orchestrator plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of cluster-maintainer-orchestrator: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-25T22:04:37+00:00'
slug: cluster-maintainer-orchestrator
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works and follows ADR 0069, and Hermes asking the diagnostician directly still meets what the operator asked. Two gaps sit on the boundary the plan exists to hold: the version field can carry private text out (p1), and the source of the links coming back is not fixed (p2). One outcome's facts are also wrong (p3). All three are small revisions, not a rethink.

## Checked

Read, not run: the plan and its facts, ADR 0069, the spike, the two sibling stubs, the code in the cluster-maintainer-write-limits worktree, and a2a-go v2.9.0.

- Listed risk, a task ending with its call: settled. The spike answers it. It used a 3-second task, but the library runs the task on a context made with `context.WithoutCancel`, and its inactivity limit is off unless configured. Nothing in the library ends a 45-minute task.
- Time limit per caller: possible. `runTimeout` is one constant, applied in `Execute`, where `call.User.Name` is already known.
- Component: safe. It must equal a name in the public `components.yaml`.
- Choice of task: safe. It is one of two words. A tricked orchestrator can start public work, but it cannot put text in it.
- Conversation: safe. The session key holds the caller's name, so the orchestrator cannot open the operator's conversation. Its own holds only fixed fields and the maintainer's answers.
- Hermes: the diagnostician already answers Hermes and the maintainer refuses it, so "a diagnosis only" holds without the orchestrator. "Only the cause and the next step" is the job of cluster-maintainer-hermes-answer, which the deploy ticket waits for. Keeping Hermes away from the program that can start public work is the safer reading, and ADR 0069 allows it.

## Findings

**p1: the version field can carry private text.** The orchestrator's model reads text from private logs and picks the version. `10.0.0.5` is digits and dots, and so is any long number. The maintainer's model then sees it, and `file_issue` takes a free title and body, so "version 10.0.0.5 was asked for but does not exist" can become a public issue. `open_update_pr` checks the version against the real releases, but `file_issue` does not. That breaks G1. Fix: before the model runs, the maintainer's code checks that the version is one of the component's releases after the pin (`Repo.Releases` already lists them) and refuses anything else with a fixed text. Leaving the version out and always taking the newest also works. O1's tests should send an IP address.

**p2: the links must come from code.** The server returns the model's last message as the answer. The plan promises a status and links only, but not how. Links picked out of that message can be ones a release note told the model to write, and a URL can carry text. The safe source is the address GitHub returns, which `openPR` and `fileIssue` in `internal/maintainer/maintainer.go` receive. Say that the run records those addresses and the answer is built from them, and add that file to O1's touches. Also say what a dry run answers, since it files nothing and the local run always sets `DRY_RUN`.

**p3: O2 is not support.** `loopctl schema plan-facts` defines support as serving another outcome. O2 serves none. It adds something the operator sees and needs O1 first. Mark it `behaviour` or `follow-up`, and give it a goal about checks starting by themselves, or widen G1. If the split rule then asks for a second ticket, that is the right question for the operator.

## Notes

Not findings:

- "A restart neither skips nor repeats a check" cannot hold fully in a program that stores nothing. If it is down at the hour, it either skips the check or risks a repeat. Saying which one is meant saves an argument at code review.
- The operator's question to the orchestrator has the same 8-minute limit as the diagnosis inside it, so a slow diagnosis leaves no time to answer. Starting the diagnosis and asking for it later, as for a check, avoids that.
- Only final answers are saved in a conversation, so the orchestrator has to keep the id of a running task itself.
- `programs_test.go` keeps one agent's package out of the other's program. The orchestrator should get the same test, so it cannot read `components.yaml` by importing the maintainer.
- The local run also needs the `justfile`, `compose.live.yaml` and `local_test.py`.
