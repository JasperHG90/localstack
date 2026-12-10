---
type: verdict
title: 'Verdict: openobserve-watcher reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-watcher: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-10T06:25:44+00:00'
slug: openobserve-watcher
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. The jobspec renders and parses correctly through templatefile, then Nomad HCL2, then consul-template. The check script passes through byte for byte. The token reaches curl only through a `-K` config file under `secrets/`. The write-only KV copy validates against vault provider 5.3.0. The state tests run the real script against a fake server and would catch each failure their eval rows name. One non-blocking hardening note, so the verdict is pass.

## Checked

- Gates: I ran `gate_stamp openobserve-watcher` myself. It came back green with fingerprint 14c509684c6d8ae90c43ec77e2cd1378b84ef6ee677874136254de916a26b1a0. pre_commit and cli_tests passed, r1 ran 4 tests, r2 3, r3 6, r4 6, and r5 exited 0 (1418 tests, kmctl check and the grep all passed).
- Escaping: I rendered the jobspec with real `templatefile` in a scratch Terraform root under /tmp. Then I ran `nomad job validate` and `nomad job run -output` on the result. Validation succeeded. The first template's EmbeddedTmpl matches check.sh exactly. The second template comes out as `url = "https://api.telegram.org/bot{{ with secret "secret/data/default/openobserve-watcher/telegram" }}{{ .Data.data.bot_token }}{{ end }}/sendMessage"`. The constraint LTarget is `${attr.unique.hostname}`. Periodic is `*/5 * * * *` with ProhibitOverlap true. User is root. RestartPolicy has Attempts 0 and Mode fail, and ReschedulePolicy has Attempts 0 and Unlimited false. check.sh holds no `${`, `%{` or `{{`, and a test enforces that.
- curl flags: `-sf --max-time 10 --retry 2 --retry-delay 1 --retry-connrefused` meets the plan. curl applies `--max-time` to each attempt and retries timeouts, connection refusals and 5xx. `-f` counts 3xx as success, but /healthz does not redirect, so that is not worth a finding.
- Restart and prohibit_overlap: no restart or reschedule happens inside a child, so a failed child ends and the next period launches. The comment explains why.
- Vault: `terraform validate` on deployments/applications passes with the ephemeral `vault_kv_secret_v2` and `data_json_wo`/`data_json_wo_version`, and validate would reject an ephemeral value in a non-write-only attribute. The source path `default/grafana/telegram` and the key `bot_token` match the Grafana and alert-push precedents. `.path` feeds consul-template the `secret/data/...` form other jobs use. The chat id comes from `var.telegram_alert_chat_id`.
- Network: 192.168.2.29 is orangepi4a, and the openobserve ufw entry already admits 192.168.2.46 (jetson) on 5080.
- Eval rows: r1 checks the period, overlap, constraint, digest, network mode and user. r2 checks the plugin, node and name in infrastructure services.tf, that no host volume is declared in the applications root, and the mount and STATE_FILE path. r3 checks the template path, that config and env carry no token or template, `-K` in the script, write-only with no `data_json`, and the chat id variable. r4 runs the script. A missing file counts as up: a missing-as-down script would send "back", which the no-message assert catches. The down, quiet, back, quiet sequence is asserted. A Telegram 500 leaves the state untouched and the next run retries. An unreachable healthz counts as down. Each test would fail if its row's fails_when happened.
- Docs: the infrastructure root has 16 `nomad_dynamic_host_volume` resources, matching "sixteen" in both pages. The host-volumes table names all 16, including the `openobserve_data` row that was missing before. Ten application volumes with nine mounted is correct. The openobserve.md Alerts section no longer says Grafana is the only cover. The placement, jetson and cluster-c4 pages agree. Decision 0050 says a watcher is still to come, but it is an accepted record and stays as written.
- Repo rules: the Terraform blocks are in the subsystem files (secrets.tf, services.tf), and no feature file was added. Comments record reasons the code cannot carry. The tests and docs hold no client data.

## Findings

- f1 (hardening, non-blocking): check.sh does not check its write to `STATE_FILE`. If the write fails, the script still exits 0 and re-sends the message every run while Nomad shows success. `user = "root"` on rootful podman makes this unlikely, but `echo "$current" >"$STATE_FILE" || exit 1` (or similar) would make the failure show.

## Notes

r6, the Telegram check after apply, cannot be judged until the applies run. The `.loop/` lines in `git diff --cached main` come from main moving ahead, not from this ticket.
