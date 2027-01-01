---
type: eval
title: 'Eval: hermes-runs-the-loop'
description: 'Definition of done for hermes-runs-the-loop: 17 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T21:31:14+00:00'
slug: hermes-runs-the-loop
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: f09537d38a51aed8f14c6da64a4cf9f2fba7fa99ddcfc0c9eb7d898675d0c4df
  at: '2027-01-01T21:31:14+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The job's config task links the loop plugin from the role's folder into Hermes's plugins folder.
  Fails when: After the rendered config task ran in a temp folder with a stand-in role folder that holds hermes/, skills/ and agents/, DATA/plugins/loop-harness/plugin.yaml is not the stand-in's file, or the resolved plugin folder has no skills/ and agents/ beside it. The builder writes this test.
- r2: The config task stops the deploy when the role has not copied the plugin's files.
  Fails when: The rendered config task exits 0 when any one of hermes/, skills/ or agents/ is missing from the role's folder (one case for each), or exits nonzero when all three are there. The builder writes this test.
- r3: The role copies the plugin's folders from the operator's machine to the place the config task reads.
  Fails when: The tasks of macos_hermes do not copy all three of hermes, skills and agents from the controller (a copy with remote_src, or a download on the Mac, fails) into one parent folder, or that folder, filled in from the role's defaults, is not the one the rendered config task links from. The builder writes this test.
- r4: Hermes's main profile enables the loop plugin, and the profiles triage and ship do not.
  Fails when: plugins.enabled in the main config.yaml lacks loop-harness or plugins.disabled has it, or triage_profile.yaml or ship_profile.yaml enables it, or the config task puts loop-harness in the plugins folder of either profile. The builder writes this test.
- r5: The MCP server loopctl starts in the sandbox, over the same ssh connection settings as Hermes's shell.
  Fails when: In the config.yaml the config task wrote, mcp_servers.loopctl is missing or not enabled, its command is not ssh, its arguments lack terminal's own ssh_port after -p, ssh_key after -i or ssh_user@ssh_host, or its last argument does not change to terminal.cwd and run `loopctl mcp --host hermes`. The builder writes this test.
- r6: The server loopctl waits long enough for a gate run and for an operator's answer.
  Fails when: mcp_servers.loopctl.timeout is not 7200, or mcp_servers.loopctl.elicitation.timeout is not 7000, or agent.clarify_timeout is set to 3600 or more. The builder writes this test.
- r7: Of all the toolsets and profiles the config names, only Telegram gets the server loopctl.
  Fails when: platform_toolsets.telegram lacks loopctl, or email, a2a or any other list there has it, or email or a2a no longer names github (a list that names no server gets all of them), or a webhook route's toolsets, triage_profile.yaml or ship_profile.yaml names a loopctl server. The builder writes this test.
- r8: The image installs loopctl where the agent's user cannot write, and its build runs loopctl as that user.
  Fails when: applications/hermes-runtime/Dockerfile does not install the loop_harness wheel with uv as root, or its tool, Python or bin folder is left at uv's default or is under /opt/data, or uv's .lock in the tool folder is not removed, or no build step after the install runs loopctl as uid 10000. The builder writes this test.
- r9: The image has a root-owned machine file that marks Hermes as the agent and sets its land prefix.
  Fails when: What the Dockerfile puts at /etc/loopctl/machine.toml does not parse to exactly agent = "hermes" and land_prefix = "hermes/land/", or the file or its folder is given to another user than root or is writable by group or others. The builder writes this test.
- r10: Only root can write start.sh, browse and sshd_config in the image, whatever their modes in the checkout.
  Fails when: For any of the three, the Dockerfile sets no explicit mode, or sets one with a write bit for group or others, or gives the file to another user than root, or start.sh or browse loses its execute bit. The builder writes this test.
- r11: The image recipe, the role and the devcontainer use one release of the harness.
  Fails when: The image recipe (applications/hermes-runtime/justfile or Dockerfile), the macos_hermes role and .devcontainer/Dockerfile do not all name the same 40-character harness commit, or the version the recipe gives the wheel is not 4.4.1, or the role names another version. The builder writes this test.
- r12: The wheel of the private harness cannot be committed by accident.
  Fails when: git does not ignore applications/hermes-runtime/loop_harness-4.4.1-py3-none-any.whl, or git tracks any .whl file.
- r13: Both sandbox jobs run a new tag of the image, so the deploy pulls the one with loopctl.
  Fails when: nomad_job.hermes_runtime and nomad_job.hermes_ship_runtime in services.tf name different versions, or either still names 0.1.5. The builder writes this test.
- r14: Hermes has a skill run-the-loop that names the exact loop commands.
  Fails when: deployments/applications/services/hermes/skills/devops/run-the-loop/SKILL.md is missing, its front matter has another name than run-the-loop or no description, or its text lacks any of: loop-state, .loop/config.toml, loopctl state pull, loopctl state push, loop-harness:init-loop, land = "pr". The builder writes this test.
- r15 (judgment): The skill run-the-loop gives the plan's seven steps, and asks the operator before it sets up the loop or replaces state.
  Fails when: The skill lets Hermes run init-loop, start an empty state or use `loopctl state pull --replace` without the operator's yes in the chat; or treats no answer as a yes; or does not work without the loop on a no when the repository has neither the branch loop-state nor .loop/config.toml; or does not, on a no when there is a config and no such branch, leave the clone unchanged and say that loopctl refuses its commits; or does not stop and name the missing tool when a gate cannot run, or suggests a way round the gate; or does not push the state after a ticket lands; or does not stop and ask when loopctl says two clones diverged.
- r16: SOUL.md tells Hermes that it cannot commit in a clone with .loop/ without a green stamp.
  Fails when: No single paragraph of deployments/applications/services/hermes/SOUL.md holds all of: .loop/, commit, and green stamp; or SOUL.md does not name the skill run-the-loop. The builder writes this test.
- r17: The component page states what Hermes loses with the plugin.
  Fails when: .okf/components/hermes.md has no paragraph that holds all of .loop/, commit and green stamp, or no paragraph that holds both loop-harness and background process (the plugin refuses typed input to one). The builder writes this test.
