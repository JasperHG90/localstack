---
type: eval
title: 'Eval: ship-has-kmctl-and-gate-tools'
description: 'Definition of done for ship-has-kmctl-and-gate-tools: 17 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T19:21:53+00:00'
slug: ship-has-kmctl-and-gate-tools
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus
  hash: 42854bd4525e0a3639a863ca7580e34a9eb529f4660b03ed8c174e4b6bc98de8
  at: '2027-01-02T19:21:53+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The rendered ship profile has the MCP server kmctl, which runs in ship's own sandbox.
  Fails when: In the rendered ship profile, mcp_servers.kmctl is missing or not enabled, its ssh arguments do not use the same host, port and key as the profile's terminal section (so it reaches the main sandbox), or its last argument does not end with `exec kmctl mcp`. The builder writes this test.
- r2: The webhook route github-ship is the only place in the main config that gives a run kmctl's tools.
  Fails when: The toolsets of the route github-ship in config.yaml lack `kmctl`, or any other route or any list in platform_toolsets (telegram included) names `kmctl`. The builder writes this test.
- r3: The guard lets a build run call eight kmctl tools and refuses accept, directly and through tool_call.
  Fails when: In a build run the guard blocks mcp__kmctl__ followed by new (without draft), supersede, mv, check, review_due, schema, decisions or candidates, or it lets through mcp__kmctl__accept or an invented mcp__kmctl__ tool. Each is tried directly, in every shape of `shapes()` through tool_call, and accept also in one `calls` list after an allowed tool. The builder writes this test.
- r4: The guard lets a build run call kmctl's new only when the record it writes is a draft.
  Fails when: The guard blocks mcp__kmctl__new with `draft` absent, null or true, or it lets it through with `draft` set to false, 0, 1, "false", "true" or "no". Each is tried directly and in every shape of `shapes()` through tool_call. The builder writes this test.
- r5: A check that failed on a commit starts no second run on that commit after a run that pushed nothing, also when the operator comments in between.
  Fails when: With a failed check on commit c1: after look, a finished run without a push, and look again, there is not exactly 1 start; or after an operator's comment, look, a finished run without a push, and look again, there are not exactly 2 starts, or the second start's task names the failed check. The builder writes this test.
- r6: The prompt of a build run says what to do when only a draft record is left: change nothing, leave it a draft, and still finish with github_ship_done.
  Fails when: The prompt of the route github-ship has no numbered step or paragraph that holds all of: a draft record is the only thing left, change nothing, call `github_ship_done`, and say there that the record waits for the operator; or the prompt does not forbid `kmctl accept`, also in the shell, and setting a record's status by hand. The builder writes this test.
- r7: The prompt of a build run makes kmctl a must in a clone that has .okf/, and forbids it in a clone that has none.
  Fails when: The prompt of the route github-ship lacks one of these: in a clone with `.okf/`, run `kmctl briefing`, write a draft record when a choice meets the repository's bar, run the tool `check` without `fix` before each commit, and make an index with the command or hook that the clone pins; in a clone without `.okf/`, do not use kmctl and do not set it up. The builder writes this test.
- r8: The main profile's rendered config has no kmctl server, plugin or toolset.
  Fails when: The config.yaml that the config task writes names `kmctl` in mcp_servers, in plugins.enabled or in platform_toolsets. The builder writes this test.
- r9: The main agent's SOUL.md does not mention kmctl.
  Fails when: The SOUL.md that the config task writes for the main profile contains `kmctl` in any case. The builder writes this test.
- r10: The config task removes the kmctl plugin link that an earlier deploy left, and needs no kmctl files on the Mac.
  Fails when: With a link at plugins/kmctl in the data folder before the config task runs, and no kmctl folder in the install folder, the task exits nonzero, or plugins/kmctl still exists afterwards, as a dangling link too. The builder writes this test.
- r11: The role macos_hermes no longer fetches kmctl.
  Fails when: An entry of macos_hermes_sources in the role's defaults has the name `kmctl` or the URL https://github.com/JasperHG90/kmctl. The builder writes this test.
- r12: The image recipe installs prek, Terraform and Nomad at the versions of the CI workflow, each checked against a SHA-256 and changeable only by root.
  Fails when: For prek, Terraform or Nomad, the Dockerfile does not name the version that .github/workflows/ci.yaml names (0.5.5, 1.16.5, 2.0.4), does not download the x86-64 Linux archive, does not check it with `sha256sum -c` against a 64-digit hex checksum written in the Dockerfile before it is unpacked, or does not put the program in /usr/local/bin owned by root. The builder writes this test.
- r13: Both sandboxes run the image with the tag 0.1.7.
  Fails when: The version of nomad_job.hermes_runtime or nomad_job.hermes_ship_runtime in deployments/applications/services.tf is not 0.1.7. The builder writes this test.
- r14: The prompt of a build run, the skill run-the-loop and the component page each say what the sandbox needs before this repository's gates run.
  Fails when: The prompt of the route github-ship, run-the-loop/SKILL.md or .okf/components/hermes.md lacks one of: an empty `.ssh/id_rsa`, `NOMAD_ADDR`, the default `TMPDIR`, or running the tests in the background because a foreground command ends after 600 s. The builder writes this test.
- r15: No text says any more that the sandbox lacks Terraform or Nomad, or that localstack's gates cannot run there.
  Fails when: With line breaks read as spaces, SOUL.md contains `The sandbox has no Terraform` or `cannot commit in a clone of JasperHG90/localstack`, run-the-loop/SKILL.md contains `such as Terraform`, or .okf/components/hermes.md contains `It has no Terraform`. The builder writes this test.
- r16: test_no_memex.py reads the past log from a commit that a fresh clone has.
  Fails when: `git merge-base --is-ancestor BASE HEAD` fails for the BASE of cli/tests/test_no_memex.py, or .okf/log.md at BASE has no line that names memex. The builder writes this test.
- r17: test_no_ov_carry_over.py reads the past log from a commit that a fresh clone has.
  Fails when: `git merge-base --is-ancestor BASE HEAD` fails for the BASE of cli/tests/test_no_ov_carry_over.py, or .okf/log.md at BASE has no line that names the carry-over. The builder writes this test.
