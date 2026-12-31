---
type: verdict
title: 'Verdict: hermes-update-1-1 reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-update-1-1: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T00:17:22+00:00'
slug: hermes-update-1-1
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The update itself is sound, and the live record supports row r8. The written way back fails at step 2, which matters because the copy is the only way back. Two small leftovers need a plain fix.

## Checked

- **Gates:** `gate_stamp` is green on fingerprint 054cedee: `pre_commit`, `cli_tests`, and rows r1 to r7, r9 and r10.
- **Row tests:** I read each one. They assert their `fails_when`. r7's test only looks for the text of the commands, so it could not catch f1.
- **ssh wrapper:** in 1.1.2, `terminal_backends/ssh.py` `cleanup()` is the only place that backend uses `-O`, always as `ssh -o ControlPath=X -O exit -- TARGET`, also for the extra sockets it opens per SendEnv set. The wrapper turns that into `-O stop -- TARGET`, still handles 0.23.4's form, and passes ordinary commands on unchanged. The file on the Mac matches the tree.
- **`security.allow_lazy_installs: false`**, by reading the source:
  - `ensure_import` returns before the policy check when the package is already there. Pillow and firecrawl-anydoc are core dependencies and are in the Mac's 1.1.2 environment, so vision resizing and documents keep working.
  - Voice in and out are command providers, so they need no extra. Mail needs none.
  - Hermes's own launcher for `npx`, `node` and `uv` in MCP servers does call `pm.ensure`, but the lab's servers start with `sh` and MacTools, so they do not reach it.
  - Web search and extract completed in the live log.
  - What it does turn off: extras that are not installed (ddgs, the exa and firecrawl SDKs, cloud voices, faster-whisper), Chromium, tools a skill names in `deps:`, and plugins from the catalog. No skill on the Mac has `deps:`. The two environments have the same packages by name, and the 0.23.4 data copy holds no environment Hermes made itself, so nothing had been installed that way before.
- **New defaults:** I compared `config_defaults.py` of both versions. Every changed default the plan lists is set.
- **Maintainer:** the pattern matches the role once and matches the line in the fake. The YAML anchor `&image` moved to openviking and is not used elsewhere in the part I read.
- **r8 (judgment):** I read the record and its scripts, and on the Mac checked the log, the folders, the ownership of the data and the installed packages. All points of the row are there.
- **Other mentions of 0.23.4:** the rest are history, the radxa image, or cited spikes.

## Findings

- **f1** (blocking): `ls -ld /opt` on the Mac gives `root wheel drwxr-xr-x`, and all of `/opt/data` belongs to `localstack`. So step 2 needs sudo, and the copy must keep its owner. For example `sudo mv /opt/data /opt/data-1.1.2`, then `sudo cp -Rcp /opt/nomad/hermes/data-0.23.4 /opt/data`. I read this from the permissions and `man cp`, and did not run it. Please try the exact commands on a small folder under `/opt`, check the owner of a nested folder, and change the string in `test_the_way_back_to_0_23_4_is_written_down` with it.
- **f2**: say 18.1.1.
- **f3**: replace the Dockerfile with the role's defaults file in the pattern. A Hermes bump usually also touches `deployments/`, which hides this.

## Notes

- Spike 2 says ten plugins were dropped and names eleven. None of them is one the lab uses.
- The new pin in `components.yaml` is embedded in the maintainer's binary, so it takes effect only after that image is rebuilt and deployed.
