---
type: verdict
title: 'Verdict: hermes-update-1-1 plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-update-1-1: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T23:18:35+00:00'
slug: hermes-update-1-1
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both findings are answered, and no open risk could break the plan. The pinned values match 0.23.4, except one that is stricter and does no harm.

## Checked

By reading source only.

- Defaults in 0.23.4's `hermes_cli/config_defaults.py`: `prepare_ahead` False (line 683), `max_iterations` 250 (1310), goals `max_turns` 20 (1355), `auto_apply` False (1674). `cron.proactive` and `display.prompt_suggestions` have no default there, so false is right.
- `plugins.auto_update_check_hours` was 24 in 0.23.4, not 0. That version checked daily and applied nothing. 0 also stops the check.
- `plugins.disabled`: the installer matches the catalog name and treats a disabled plugin as settled, so it fetches nothing.
- The config migration: step 57 of v1.1.2 deletes `delegation.max_iterations` when it is 250. It does not run on a file without `_config_version` (it is not in `LEGACY_KEY_STEPS`), and the repo's `config.yaml` has none. So the pin survives a deploy.
- Pins: v1.1.2 locks Node 26.15.1 (`pm/lock.json`) and av 18.1.1 (`uv.lock`).
- Facts against prose: `components.yaml` is now in `touches`, and the outcome matches the text.

## Findings

- **p1**: resolved. The switch named is one that works.
- **p2**: resolved. All three values are the old defaults.

## Notes

Not findings; for the builder.

- `delegation.max_iterations: 250` is lost on a config stamped 54, such as a clone of the live `/opt/data/config.yaml`. Give the test copy the repo's unstamped file, and never add `_config_version` to it. The live record should read the value back from `/opt/data/config.yaml` after the start.
- In `components.yaml`, Hermes's `why` defines the YAML anchor `&image` that openviking uses. Its text also stops being true for Hermes. Move the anchor when changing it.
- `components.yaml` is embedded in the maintainer's binary, so the new pin works only after that image is rebuilt and deployed. `cmd/fakes/world.go:47` holds a line for each pin and has to follow.
