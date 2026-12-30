---
type: verdict
title: 'Verdict: hermes-update-1-1 plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-update-1-1: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T23:16:47+00:00'
slug: hermes-update-1-1
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: build beside the old version, copy the data, switch. The spike settles R1 to R3. Two claims under "Behaviour stays as it is" are not true with what the plan and the spike name: one plugin still installs itself, and three changed defaults that can spend model requests are missing. Both are small config changes, so the plan needs a revision, not a rethink.

## Checked

All by reading source; nothing was run. `o` is 0.23.4, `n` is 1.1.2.

- Spike 1: outcome, stdout and scripts. It ran the gateway only, without Telegram, mail, webhook, A2A, cron or the dashboard.
- Defaults: compared `DEFAULT_CONFIG` in `hermes_cli/config_defaults.py` of both versions, key by key, and read the config migrations 54 to 61.
- A2A: peer tokens, trusted peers and loopback binding stay. New: a named peer owns its contexts and tasks. The other-OS-user refusal is Linux only and only without tokens.
- Webhook: the route shape, `deliver_only` and signature families stay. A failed delivery now releases its id.
- Dashboard: `--host`, `--port`, `--no-open`, `trusted_proxies`, `public_url` and the OIDC variables are still read. `dashboard.sessions: legacy` exists and does what the plan says. The self-hosted OIDC plugin barely changed.
- Mail: only SMTP login retries changed. Telegram: I only searched the diff for new settings and gates, and found none that need config.
- Cron: v1 refuses merges, releases, `gh api` writes and pushes to main in turns nobody asked for. The push proxy already allows only `hermes/` branches, so little changes.
- Provider profile: `build_api_kwargs_extras` has the same signature and is still called by the chat transport.
- Health check and HermesDown: a TCP check on 8642 and a count of running groups. Neither depends on the version. `API_SERVER_PORT` still has its own default.
- `approvals.tools: ask` is documented in `approval/gate.py` as holding under yolo and mode off, so the reason for the update stands.
- ssh: `-O exit -- TARGET` is confirmed in `n/terminal_backends/ssh.py`.

## Findings

**p1.** `n/hermes_cli/default_plugins.py` installs and enables every catalog entry marked `default: true`. `n/plugin-catalog/hermes-mobile-app-connector.yaml` is the one such entry, for Hermes 0.23.6 and newer; 0.23.4 does not have it in its catalog. `n/gateway/run.py:4725` runs the boot step, and `boot_bootstrap._recheck_default_plugins` repeats the check on later starts. Only `security.allow_lazy_installs: false`, `HERMES_DISABLE_LAZY_INSTALLS`, or the plugin's name in `plugins.disabled` stops it. The files never read `auto_apply` or `auto_update_check_hours`, the two switches in the spike's `try11.sh`. The connector brings 16 `mobile_*` tools, 13 hooks, dashboard routes and a `push` platform. `.okf/components/hermes.md` already records that Hermes turns a plugin's tools on everywhere. The config task also rewrites `config.yaml` on every deploy, which drops the installer's own record. The plan should name the switch, and the live record should show that the plugin is absent.

**p2.** From the comparison of defaults: `compression.prepare_ahead` goes from False to True and writes summaries in the background, which are wasted when the chat never compacts. `delegation.max_iterations` goes from 250 to no cap. `goals.max_turns` goes from 20 to 250. `config.yaml` sets none of them. Building will not show this, because the drift tests only check settings the plan lists. Either pin the old values, or say in the plan which of them the operator accepts.

## Notes

Not findings; for the builder.

- The dashboard was never started in v1.1.2. It shares a group with the gateway, so a dashboard that keeps failing can take the gateway down. Starting it on the test copy with `dashboard.sessions: legacy` and the OIDC variables, before the switch, answers that cheaply.
- `cli/tests/test_hermes_on_macbook.py:857` ties the role's version to `applications/hermes/Dockerfile`, which is kept at 0.23.4 for going back. The builder has to cut that tie or move the Dockerfile. If the tie is cut, `applications/cluster-maintainer/internal/components/components.yaml:90` still reads Hermes's version from the Dockerfile and would keep reporting 0.23.4.
- The spike's clone, `/opt/nomad/hermes/try`, holds a copy of the operator's data and `.env`, and its gateway was answering on port 18642 when the spike was recorded. Stop it and delete it before the switch.
- The role builds one `/Applications/MacTools.app` against the version's own Python, so running it for 1.1.2 also changes the app the old version uses. Going back needs the 1.1.2 folder to stay, or the role run again.
