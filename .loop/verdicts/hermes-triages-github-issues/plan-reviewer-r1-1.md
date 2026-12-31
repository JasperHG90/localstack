---
type: verdict
title: 'Verdict: hermes-triages-github-issues plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-triages-github-issues: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T09:47:03+00:00'
slug: hermes-triages-github-issues
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. The three spikes answer R1 to R3 with real Hermes 1.1.2, tailscale and agentgateway code. I found no unlisted risk that would make the approach fail. The scope matches what the operator asked: triage only, one webhook on the GitHub App, and approval on Telegram before anything is posted.

## Checked

- **R1, spike 2.** The output shows the published path reaching the gateway with body and signature intact. `P/` and `P/x` also pass Funnel, and the gateway's exact match stops them. The hang on `*` shows on 1.94.2 and not on 1.106.6. The plan carries both limits. The other safe version numbers come from reading source at tags, not from a run. In the repo, radxa's firewall lets only 192.168.2.30 dial 8090, so firebat can reach the gateway, and the documented edge ports (80, 443, 8404) do not include 8443.
- **R2, spike 3.** The driver ran a real gateway with a plugin. The guard, the draft outside the chat's history and the command without a model all held. The cron escape is covered, because the guard allows only named tools. The spike did not try MCP tools under the guard; `mac_tools_guard` already relies on the same hook for MCP tools.
- **R3, spike 1.** Filters, signature, replay and the shared rate limit are shown over HTTP. The unsigned event name is covered by the `issue.number` filter. Not shown: that a real GitHub event changes `updated_at` when a label is put back. The plan's test issue covers it.
- **Risks not listed.** The webhook adapter keeps the payload on the event, defaults `deliver` to `log`, and does not treat the prompt as a command. The background memory and skill review depends on turn counts and on `skill_manage` being offered, so a one-turn triage run should not start it. The App's permission set already has `issues: write`, and the tunnel already carries port 8644.
- **Facts against prose.** One problem, one goal, one behaviour that cannot ship without its two support outcomes. `needs` and `kind` are right, and there is nothing to split.
- **Dependency.** `main` already holds the merge of `alerts-trigger-diagnosis` (pull request 211).

## Findings

None.

## Notes

For the implementer. None of these changes the approach or the split.

- O2's secret also needs `hermes.hcl` (the environment, and the check in `start-hermes.sh` that refuses a missing secret) and `services.tf`. O3's plugin needs the copy step in `hermes.hcl`. Both files are listed under O1 only. The plugin also needs a `plugin.yaml` source beside it, as the other plugins have, and O2's route and version checks need a test file. No outcome lists these.
- A run that ends without handing in a draft leaves the operator with no message, because the route delivers to the log.
- Not shown until the deploy: firebat's tailscale version, the tailnet's Funnel and HTTPS settings, and GitHub reaching port 8443.
- The operator has not seen the public endpoint in detail. The decision record is the place to show it to them before Funnel goes on.
