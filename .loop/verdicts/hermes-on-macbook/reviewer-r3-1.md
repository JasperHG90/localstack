---
type: verdict
title: 'Verdict: hermes-on-macbook reviewer round 3'
description: 'reviewer verdict for round 3 of hermes-on-macbook: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T17:34:52+00:00'
slug: hermes-on-macbook
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

Both fixes made after the switch are right, and I checked both on the live Mac. f4 is fixed. One sentence in hermes.md is now out of date (f5); it does not need a second look.

## Checked

- `gate_stamp` is green on fingerprint 086208c7: pre_commit, cli_tests and every command row.
- **ssh key setting.** Hermes 0.23.4's `tools/terminal_scope.py` reads config.yaml with `read_config_doc_readonly` and applies `terminal` without expansion. My round 1 claim that the expansion reaches this setting was wrong for chat turns. The live config.yaml now holds a full path.
- **Other values read raw.** The live config.yaml has one `$` left, in `mcp_servers.github`. `_load_mcp_config` reads it through `load_config`, which expands it, then interpolates again. The raw readers of `mcp_servers` I read use only its presence and `trust`. A secret scope falls back to the process environment unless the turn serves a routed profile, and this config has no profiles. The running MCP server has a token that is not empty (length only read).
- **Dashboard.** It runs as the same user as the hermes task, which owns the 0400 key. As that user I logged in to the runtime with the path from config.yaml, host key checking on, and got `agent`. I did not run a terminal command through the dashboard itself.
- **r7.** It still tests its signed row. It renders the Nomad template, checks 0400 and compares the path with the hermes task's template. It also refuses any `$`, so Hermes's own expansion changes nothing; that is stricter than the row.
- **Resolvers.** The live container's resolv.conf is Docker's own and names 1.1.1.1 and 9.9.9.9. The new test checks that the group has no DNS block and that the VM template names both.
- **f4.** devcontainer.md names Hermes beside driftwatch, and neither image is deployed.

## Findings

- **f1**, **f2**, **f3**: resolved in round 2; not checked again here.
- **f4**: resolved in `.okf/components/devcontainer.md`.
- **f5**: `.okf/components/hermes.md`, about line 93: "Hermes fills those into config.yaml itself" is false for `terminal.ssh_key`. Say that Nomad writes that path and why, and that the dashboard reads the hermes task's key file.

## Notes

Not seen: a voice note, a cron run, a signed maintainer report.
