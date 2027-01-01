---
type: verdict
title: 'Verdict: hermes-has-kmctl plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-has-kmctl: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T21:45:34+00:00'
slug: hermes-has-kmctl
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. The four points it rests on hold: the plugin through a link, the server as an MCP stdio process, one more entry in the role's source list, and the silent briefing. The plan lists no risks, and I found none that it should have listed.

## Checked

- **Plugin through a link, run.** With Hermes 1.1.2's own plugin manager and a scratch HERMES_HOME, `plugins/kmctl` as a link to kmctl's `packages/kmctl/apm` loaded as enabled without an error. It registered `kmctl:decision-gaps` and `kmctl:write-docs`. `skill_view` returned the first skill and its `references/judging.md`.
- **Silent briefing, run.** The section rendered nothing for the folders `/opt/data` and "". For a folder with `.okf/` it did render, so the silence comes from the folder. This machine has no `/opt/data/.okf`; I did not look on the Mac. Without `kmctl` on the Mac the plugin's code also returns "" and logs a warning.
- **Install by commit, run.** The peeled tag v1.5.0 is d0a94d5ba9b266f221f4b7f6575d1a2806c9acde, readable without a login. `uv tool install` from that commit with `#subdirectory=packages/kmctl` gave `kmctl 1.5.0`. This ran in the dev container, not in the image.
- **Server, run without ssh.** The MCP client in Hermes's venv, with the `initialize` handshake that `protocol: legacy` uses, listed nine tools. `new` and `accept` worked with an absolute path. `accept` asks for one required text field. Hermes's form code handles text fields (read, not run in Telegram).
- **ssh, read.** The `loopctl` server uses the same connection, and spike:hermes-runs-the-loop/2 ran `loopctl mcp` over ssh in the sandbox. I did not run kmctl over ssh or under gVisor.
- **Role, read.** The fetch task loops over `macos_hermes_sources` and takes any public repository and commit. The folder it makes is under `hermes_install`, which the job already has as a variable, so `services.tf` needs no change.
- **Facts against prose.** P1, G1 and O1 match the intent, and one outcome is right: the parts are of no use apart.
- **Not confirmed.** That no image 0.1.6 was pushed: my GitHub login may not read packages.

## Findings

None.

## Notes

For the build, none of these breaks the plan:

- Put the new source at the end of the list. Build steps read entries `[0]` and `[1]` by position.
- Set `timeout` and `elicitation.timeout` on the server `kmctl` too. Hermes's defaults are 300 seconds each, and `agent.clarify_timeout` is 900. Spike 4 showed that a Yes after the call ended approves nothing.
- Keep `cd /opt/data` before `kmctl mcp`. kmctl hands over to the release that an `apm.lock.yaml` in its start folder pins.
- In a clone that pins another release, `kmctl briefing` uses that release when uv has it cached, and otherwise 1.5.0 with a notice. Other commands fetch the pinned release through `uvx`. In a clone of this repository that is 1.2.0.
- Both skills call kmctl's MCP tools, and the command line has no `new` or `candidates`. Mail and other agents can load the skills, as the plan says, but cannot finish them. The component page could say so.
- The install resolves kmctl's dependencies afresh at each build, unlike loopctl's, which has constraints.
