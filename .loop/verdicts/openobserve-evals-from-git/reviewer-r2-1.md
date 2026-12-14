---
type: verdict
title: 'Verdict: openobserve-evals-from-git reviewer round 2'
description: 'reviewer verdict for round 2 of openobserve-evals-from-git: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-14T14:00:38+00:00'
slug: openobserve-evals-from-git
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed. The push script now walks the whole filter tree with a recursive jq function. Each node must be a non-empty group or a condition whose operator is a string in the allow-list, and anything else stops the run before it writes. Gates are green and the live-seeded run still sends zero writes.

## Checked

- Gates: `gate_stamp openobserve-evals-from-git` came back green with fingerprint 9cf44daf…. pre_commit and cli_tests passed. r1 to r5 passed (5, 7, 12, 2 and 2 tests), and r6 passed with 1912 tests plus kmctl check.
- Code: I read scripts/openobserve_push_evals.sh lines 87 to 112. `set -euo pipefail` is on, so a jq error (for example a file that is not JSON) also stops the script. The `problems` function returns a message for each of these: a node that is not an object, a group whose conditions is not a non-empty array, a condition whose operator is not an allowed string, and any other filterType. Messages go to a file, and the script refuses when that file is not empty, so the null-joined-to-empty-string bug cannot come back.
- Edge cases: I ran the jq program by hand against inputs the tests do not cover. A nested group holding `==` gave `operator "==" on null`. A non-object sibling gave `a node that is not an object`. An operator given as an array `["="]` was refused. A group whose conditions was an object, not an array, gave `a group with no conditions`. jq's `index` returns null for near misses ("contain", "ontains", "", "not") and 0 for "=", which jq treats as true, so the allow-list check is exact.
- r3 tests: `test_validate_refuses_a_filter_node_it_cannot_check` covers a missing operator, a null operator, a misspelled filterType, an empty group and a missing filter. Each case asserts a non-zero exit, a specific stderr message and `fake.writes() == []`, which matches the row's fails_when.
- Round-1 repro: nullop2.py now exits 1 with `operator null on "gen_ai_tool_name"`. The fake holds no job afterwards, which is why the script's later print raises IndexError.
- Live adoption: I ran my round-1 harness (livecheck.py, which unwraps the `list` key) seeded with the live GET rows. It exits 0 with `writes []`.
- Docs: the README filter paragraph lists what the push refuses, and that list matches the code. The okf page's "checks every operator" is now true.

## Findings

- f1: resolved. The recursive `problems` check at scripts/openobserve_push_evals.sh:92 to 105 refuses every case the round-1 finding named, and the new parametrized test pins each case.

## Notes

The implementer's live_check.py reports `rc 1` with `Cannot index array with string "name"`. It also prints `writes: 0`, so its zero-writes result holds only because the run failed. It seeds the raw `{"list": [...]}` replies without unwrapping them, so that harness is broken, not the script. The round-1 harness, livecheck.py, seeds correctly and shows a clean exit 0 with no writes. No code change follows from this.
