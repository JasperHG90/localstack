---
type: verdict
title: 'Verdict: hermes-market-plugins plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-market-plugins: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T19:22:48+00:00'
slug: hermes-market-plugins
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: copying from the pinned archive, turning the plugins on in `config.yaml`, and refusing `market_add_file` with our hook all hold up against the spikes and the code. One part has no owner. Nothing in the plan starts the build of `market-desk`'s data environment, and the plugin does not start it by itself. The plan can be revised without a rethink.

## Checked

Read, not run: the plan and its facts, the four spikes' outcomes and stdout, the plugins at commit 114e41d3, `hermes.hcl`, `config.yaml`, `mac_tools_guard.py`, the plugin test, ADRs 0066 and 0090, and parts of the Hermes 1.1.2 source.

- R1: spike 4 loads both plugins from the pinned archive. The plan is open about O3 resting on source until the operator follows it.
- R2: spike 2 shows the build works with `allow_lazy_installs: false`. It ran `hermes market-desk setup` by hand, and says the build from the Nomad job was not tested.
- R3: spike 3 refuses the direct and `tool_call` routes. In the plugin's code, `add_file` is called only by that tool and by the page's upload route. `market_sql` runs with external access off and the configuration locked, and the board's query panel uses the same function.
- Two processes, the gateway and the dashboard, will each start a worker on one DuckDB file. The worker opens short connections and waits up to 20 seconds for the lock, so this is handled.
- The environment and the plugin's data are outside the plugin folder, so replacing that folder on a deploy keeps them.
- `inbox` opens its databases with `mode=ro` and registers no tool. Hermes's A2A code says it keeps remote peers from slash commands.

## Findings

**p1.** `desk.python()` only looks the environment up. `desk.install()` is called from two places: the `setup` command and the page's `/install` route. Without it `_worker()` raises `NOT_READY`. So after O1 as written, the operator asks for a price and is told to install the data tools. The prose describes the build, and no outcome, check or step of the how-to has it.

To fix it, say who starts the build, put it in an outcome, and add a check that a price comes back on the live Hermes. Two ways:

- The operator presses Install on the page, or runs the setup command once. That is the smaller change, and is how the plugin is meant to be used. The same step can take the SEC address.
- The deploy does it. Then say what happens when the build fails, because `setup.sh` runs with `set -e` before Hermes starts and the build took 89 seconds. This way needs a spike that asks: does `hermes market-desk setup` build the environment from the job's prestart task, with that task's environment?

Either way, say what happens when the pinned commit changes the lock file. `environment_python` returns the environment selected earlier and does not compare it with the new lock, so new worker code would run on the old libraries until setup runs again.

## Notes

Not findings. A file the operator adds on the page can be searched afterwards by every session that has the `market_*` tools, scheduled jobs and other agents included. That is the operator's choice per file, but the how-to could say so. Spike 2 also shows that filings are refused without an address, which is firmer than "may not".
