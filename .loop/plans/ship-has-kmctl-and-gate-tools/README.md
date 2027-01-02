---
type: plan
title: 'Plan: ship-has-kmctl-and-gate-tools'
description: "kmctl moves from Hermes's main agent to the ship agent, and the sandbox image has the tools this repository's gates need."
slug: ship-has-kmctl-and-gate-tools
schema_version: '2.0'
epic: hermes-macbook
depends_on:
- hermes-hands-code-to-ship
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T18:51:35+00:00'
---

# ship-has-kmctl-and-gate-tools

Relayed from: none

## Intent

The operator's rule: "the main hermes agent should not have loopctl or kmctl, only ship should have them". Today it is
the other way round. This ticket moves kmctl, and gives the sandbox the tools whose absence kept the loop out of ship.
The ticket `ship-runs-the-loop` then moves loopctl, and `hermes-hands-code-to-ship` lets the main agent hand ship work.
It works when a build run can read and write a clone's knowledge with kmctl, and when `just pre_commit` and the cli tests
pass in the sandbox on a clone of this repository.

- The image `hermes-runtime` gets prek 0.5.5, Terraform 1.16.5 and Nomad 2.0.4, the versions of the CI workflow, each
  archive checked against a SHA-256 in the Dockerfile. Only root can change them. Both sandboxes run this image, and
  the new tag is 0.1.7.
- The profile `ship` gets the MCP server `kmctl`, in its own sandbox, because kmctl's command cannot write a record. Its
  guard allows the tools `new`, `supersede`, `mv`, `check`, `review_due`, `schema`, `decisions` and `candidates`. It
  does not allow `accept`, and it refuses `new` with `draft: false`, which would write an accepted record: nobody
  answers during a run, and a record is the operator's to accept on the pull request. This is a rule with two locks on
  the tools, and no wall: ship has a shell, so it could still run `kmctl accept` there or edit the file. The prompt
  forbids that too, and the boundary is the operator, who reads and merges the pull request.
- A draft record makes the check of a ready pull request fail until the operator accepts it, and `follow()` starts a run
  for a failed check. The prompt says what to do then: when the only thing left is a draft record, change nothing, leave
  the record a draft, and end the run. `follow()` starts no second run for a check that failed on the same commit, so
  this costs one short run and cannot repeat. A test holds that second part.
- The route `github-ship` in `config.yaml` names `kmctl` in its toolsets, as the profile does.
- The main profile loses the MCP server `kmctl`, its plugin and the lines on it in SOUL.md. The `config` task removes
  the link of an earlier deploy. The role stops fetching kmctl, because ship uses only the image's.
- The operator's second rule: "If loop and/or kmctl used in a repo, then it should use it, else it should not use it". So the
  prompt of a build run makes kmctl a must in a clone that has `.okf/`: run `kmctl briefing`, write a draft record when a
  choice meets that repository's bar, and run the tool `check`, without `fix`, before each commit: the newer kmctl of the sandbox would rewrite old pages.
  An index comes from the command or hook that the clone itself pins. In a clone without `.okf/` the run
  does not use kmctl, and never sets it up.
- The prompt, the skill `run-the-loop` and the component page say what the sandbox needs before the gates run on this
  repository, and no longer say that Terraform and Nomad are missing. SOUL.md does not say it any more either. What it
  needs: an empty `.ssh/id_rsa`, `NOMAD_ADDR`, the default `TMPDIR`, and the tests in the background, because Hermes ends
  a foreground command after 600 s and the tests take longer there.
- Two tests read a file from commits that no branch holds, and fail in every fresh clone. They get the commits on main
  with the same file.

Left out: kmctl's two skills for ship, whose toolset `skills` stays off, and everything of the loop.

## Problems

- P1: The ship agent cannot read a repository's knowledge with kmctl, or write a decision record for what it builds.
- P2: Hermes's main agent has kmctl, which the operator wants only ship to have.
- P3: The sandboxes lack prek, Terraform and Nomad, so nobody can pass this repository's gates there.

## Goals

- G1: A build run of the ship agent leaves the knowledge of the repository as complete as its code.
- G2: Only the ship agent has kmctl.
- G3: This repository's gates run in the ship sandbox.

## Outcomes

### O1: A build run uses kmctl where the repository does, and its kmctl tools accept no record
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/ship_profile.yaml`, `deployments/applications/services/hermes/github_ship.py`, `deployments/applications/services/hermes/config.yaml`, `.okf/components/hermes.md`
- checked by: tests on the rendered profile, the guard and the prompt
- seen by: operator

### O2: The main agent has no kmctl
- kind: behaviour
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/SOUL.md`, `bootstrap/roles/macos_hermes/defaults/main.yml`, `.okf/components/hermes.md`
- checked by: tests on the rendered config task and main config
- seen by: operator

### O3: The sandboxes' image has the tools of the gates
- kind: behaviour
- goal: G3
- fixes: P3
- needs: none
- touches: `applications/hermes-runtime/Dockerfile`, `deployments/applications/services.tf`, `deployments/applications/services/hermes/skills/devops/run-the-loop/SKILL.md`, `deployments/applications/services/hermes/SOUL.md`, `.okf/components/hermes.md`, `cli/tests/test_no_memex.py`, `cli/tests/test_no_ov_carry_over.py`
- checked by: tests on the image recipe and its tag, and a run of the gates in the live sandbox
- seen by: operator

## Could invalidate this plan

- R1: The gates fail or run out of memory under gVisor in the ship sandbox, even with the tools there. Settled by spike:ship-has-kmctl-and-gate-tools/1: both run and pass there. It takes two corrected commit hashes in `cli/tests/test_no_memex.py` and `cli/tests/test_no_ov_carry_over.py` (O3), which fail in every fresh clone today.
