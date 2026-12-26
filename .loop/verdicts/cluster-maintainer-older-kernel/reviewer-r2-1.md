---
type: verdict
title: 'Verdict: cluster-maintainer-older-kernel reviewer round 2'
description: 'reviewer verdict for round 2 of cluster-maintainer-older-kernel: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-26T22:45:00+00:00'
slug: cluster-maintainer-older-kernel
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f2 is fixed: the short IPv4 lengths now run on an IPv4 socket, where the test can fail. The new marker in the Hermes tests still catches a leak. Nothing is left to fix.

## Checked

- Gates: the existing `gate_stamp` for this round's fingerprint, f876fc1c, is green on pre_commit, cli_tests, r1 to r5 and r8. I read it and did not run the gates again.
- f2, by a probe of this machine's kernel, without limits, in a copy outside the repo. The socket from `accepted` is AF_INET: it refuses 0, 2, 8 and 15 bytes and connects with 16. The listener is AF_INET6: it connects with 24 bytes of an IPv6 address and with no length of an IPv4 one.
- f2, by a mutant: `shortAddresses` with one more length (16), on an accepted socket without limits, fails with "connected with 16 bytes".
- Hermes tests, by two mutants in copies: Hermes gets the whole answer, and the check for copied log text is removed. On both, TestHermesCannotAskAgainForWhatWasWithheld and TestARememberedCauseReachesHermes fail. The second names "4242 (web)" as the text that leaked.
- Hermes tests, by reading: TestHermesGetsTheCauseAndTheNextStep also forbids "Killed process" and "Evidence". Every private line in these tests holds "4242 (web)", and the operator case asserts that the marker survives JSON encoding. A UUID cannot contain it.
- Not run: anything on the board or the Nomad cluster, as briefed. The board pass after the fix is the implementer's report.

## Findings

- f1: resolved. The docstring of `server.Listen` now says the attacks try no multipath TCP socket, which is true.
- f2: resolved in `connections`, which prepares an accepted IPv4 socket and the IPv6 listener before the limits and tries each family's short lengths on its own socket.

## Notes

- The short-length test checks the kernel's own minimum address size, which is what the filter's limit of 15 bytes relies on. The filter's side is covered by `turnAround`.
- The new marker would miss a leak of the bare number 4242 alone. That is a fair trade for a test that no longer fails on a random task id.
