---
type: plan
title: 'Plan: ship-runs-the-loop'
description: "The loop moves from Hermes's main agent to the ship agent, which builds an issue under it in each repository that has it."
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T18:54:57+00:00'
slug: ship-runs-the-loop
epic: hermes-macbook
depends_on: [ship-has-kmctl-and-gate-tools, hermes-hands-code-to-ship]
priority: null
schema_version: '2.0'
---

# ship-runs-the-loop

Relayed from: none

## Intent

The operator's rules: "the main hermes agent should not have loopctl or kmctl, only ship should have them", and "If loop
and/or kmctl used in a repo, then it should use it, else it should not use it". This ticket moves the loop from the main
agent to ship. `ship-has-kmctl-and-gate-tools` does the same for kmctl, and a repository's use of each is decided by itself.

A repository has the loop when GitHub has its branch `loop-state` or the file `.loop/config.toml` on the default branch.
There the ship agent must work under it. Elsewhere it builds as today, gets none of the loop's tools, and never sets the
loop up or asks to.

It works when `/triage build` on a small issue in a repository with the loop ends with one pull request from
`hermes/issue-N`, whose commit passed the gates and a review by a fresh context, without a question to the operator. And
when no session of the main agent has a loopctl tool.

**Code decides, not only the prompt.** A fresh clone can lack `.loop/`, and the harness's gates say nothing until the
state is pulled. So the gateway does three things:

- It asks GitHub whether the repository has the loop before each run, and keeps the answer with the run. When GitHub
  does not answer, the run waits for the next look.
- The guard allows the loop's tools only in a run with that answer.
- In such a run `github_ship_done` checks what the loop's tools answered during the run, which a hook sees. It opens the
  pull request only after `ticket_done` succeeded, and only when the last commit of `hermes/issue-N` on GitHub is that
  ticket's commit. loopctl closes a ticket only on a green stamp and a passed review. In a later run it needs a green
  `gate_stamp`.

**A first run**, which has no pull request yet:

1. It clones, runs `loopctl state pull`, and registers one ticket in the epic `hermes-ship`. The plan is the text that
   the operator approved.
2. It takes the ticket through the harness's own skills: plan review, eval, build, review, commit.
3. It pushes the ticket's commit to `hermes/issue-N` and calls `github_ship_done`. It does not use `ticket_land`, which
   would push a second branch.

**A later run**, for a failed check, a conflict or a comment, clones and pulls the state again. It commits on
`hermes/issue-N` with a green stamp and no ticket, which the commit gate allows. The operator asked for the review
before the pull request opens, and reads later commits there.

**The approval.** `/triage build` approves the plan, and the eval is its definition of done. The operator gives one
grant in each repository with the loop: `loopctl delegate grant --allow eval-sign --epic hermes-ship --until never`. It
reaches the sandbox with the state, so the operator has to push the state once after it. loopctl records the signature
as delegated. Without the grant loopctl has to ask, and a webhook run gets a refusal at once
(spike:hermes-runs-the-loop/3). The run then stops. The guard does not allow `delegate_grant`, and the image's machine
file makes loopctl refuse the same command in the shell.

**Stopping.** A new tool, `github_ship_stop`, ends a run and sends its reason to the operator on Telegram. The run uses it when
the grant is missing, the ticket is blocked, a gate cannot run, the state cannot be pulled, or `land` in the config
is not `"pr"`. With another `land` the loop's own commits would end up in the pull request.

**The state is only pulled, never pushed.** The operator's machine pushes it on each commit, and a push from two sides is
refused (spike:hermes-runs-the-loop/1). The task tells ship not to push it. The push proxy would still let it through, a
risk that ADR 0091 accepts. What is lost: the operator's ledger has no record of the ticket, its eval or its verdicts,
and the next run deletes them with the clone. The pull request's text therefore has the eval's rows, the gates' result
and the review's verdict.

**What ship gets.** The harness's plugin, the MCP server `loopctl` in ship's own sandbox, and the toolsets for both, for
skills and for delegation in the profile and in the route `github-ship`. The guard also allows `delegate_task`, and
`skill_view` for names that start with `loop-harness:`. Of the loop's tools it allows those a ticket needs up to
`ticket_done`. It refuses the ones that grant, promote, drop, land, or change the config.

**The reviews are delegated children of the run** (spike:ship-runs-the-loop/1). Each starts with a fresh context, under
the same guard and the same gates.

- The profile sets `delegation.gateway_mode: "inline"`. The child's result is then the answer of `delegate_task`, and the
  run goes on. By default the result comes in a new session that does not know the task.
- Hermes's `on_session_end` also fires for a child, with the run's chat. `ended` ignores it when
  `is_delegated_child_context()` is true. Today it would close the run at the end of the first child.
- The guard allows `review_verdict` only to a child, and `github_ship_done` and `github_ship_stop` only to the parent.
  That makes a child submit the verdict. It does not prove that the review is independent, because the builder writes
  the child's task. The operator's merge stays the boundary.

`is_delegated_child_context` is Hermes's own code and can move with an update. When the plugin cannot read it, the guard
refuses `delegate_task` and `review_verdict`, so the run stops instead of skipping the review.

**What the main agent loses.**

- The MCP server `loopctl`, its entry in the toolsets of Telegram, the plugin `loop-harness` and the question timeout
  that was set for loopctl. Scheduled jobs and Hermes Desktop lose the tools with it.
- The link to the plugin that an earlier deploy made. The `config` task removes it, and links the plugin in ship's
  profile. It still stops the deploy when the plugin's files are missing.
- The skill `run-the-loop`. Ship cannot use most of it, because it asks the operator. The steps that ship needs become
  part of the task, and code adds them only in a repository with the loop.
- The lines on the loop in SOUL.md. One line replaces them: the main agent commits nothing in a repository that has
  `.loop/` or the branch `loop-state`, because no gate checks it there.

Both sandboxes run one image, so the program loopctl stays in the main agent's sandbox. Nothing tells the agent of it.

A new decision record supersedes ADR 0093, which gave the loop to the main agent.

## Problems

- P1: The ship agent builds in a repository that has the loop without its gates, its plan or its review.
- P2: Hermes's main agent has the loop, which the operator wants only ship to have.
- P3: A run that cannot go on ends without telling the operator why.

## Goals

- G1: The ship agent uses the loop in each repository that has it, and nowhere else.
- G2: Only the ship agent has the loop.
- G3: The operator's approval of the plan is the only one a build needs, and a run without the grant stops and says so.

## Outcomes

### O1: A build in a repository with the loop opens its pull request only after the gates and a fresh review
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2, O3
- touches: `deployments/applications/services/hermes/github_ship.py`, `deployments/applications/services/hermes/config.yaml`, `.okf/components/hermes.md`, `docs/how-to/hand-a-github-issue-to-hermes.md`
- checked by: tests on the GitHub lookup, the guard, what `github_ship_done` checks, the end of a child and a repository without the loop, and one live build
- seen by: operator

### O2: The profile ship has the harness's plugin and loopctl in its own sandbox
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/ship_profile.yaml`, `deployments/applications/services/hermes.hcl`, `cli/tests/test_hermes_loop.py`
- checked by: tests on the rendered profile and the config step
- seen by: nobody

### O3: A run that cannot go on stops and sends the operator the reason
- kind: support
- goal: G3
- fixes: P3
- needs: none
- touches: `deployments/applications/services/hermes/github_ship.py`, `cli/tests/test_hermes_github_ship.py`
- checked by: a test that the tool ends the run with one message, and a test that the guard refuses `delegate_grant`
- seen by: operator

### O4: The main agent no longer has the loop
- kind: behaviour
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/SOUL.md`, `deployments/applications/services/hermes/skills/devops/run-the-loop/SKILL.md`, `deployments/applications/services/hermes.hcl`, `.okf/components/hermes.md`, `cli/tests/test_hermes_loop.py`
- checked by: tests on the rendered config, on a config step that finds the old link and on SOUL.md
- seen by: operator

## Could invalidate this plan

- R1: In a webhook run of the profile `ship`, a `delegate_task` child escapes the guard, its result does not come back to the run, or the harness's gates run in the wrong sandbox. Settled by spike:ship-runs-the-loop/1: none of it happens with `inline` and an `ended` that ignores a child.
- R2: The ship agent's model cannot take one small ticket through the whole loop within 90 turns, 128,000 tokens of context and three hours. PENDING
