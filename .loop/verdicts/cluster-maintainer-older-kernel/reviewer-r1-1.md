---
type: verdict
title: 'Verdict: cluster-maintainer-older-kernel reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-older-kernel: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-26T22:16:38+00:00'
slug: cluster-maintainer-older-kernel
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. The filter alone refuses every connect of 16 bytes or more, bind, and a send with MSG_FASTOPEN, and Landlock ABI 3 is enough. Every attack is refused on this machine and on the board. Two small fixes remain, and neither needs to come back to me.

## Checked

- Gates: `gate_stamp` is green on fingerprint 9b77f404: pre_commit, cli_tests, r1 to r5 and r8.
- r6: I ran `just test-sandbox-on orangepi@192.168.2.48` on the staged tree, with the `addCleanup` edit in it. The board is Linux 6.6.63-ky, riscv64. All 6 tests ran in 149 s and passed, with none skipped. The README has the command and what the board needs.
- r1, by mutants in a copy outside the repo, with image tags of their own (removed since). I ran the direct-connection and orchestrator classes on each:
  - Connect rule removed: fails in all three programs, on the listener and on the accepted connection.
  - Connect limit raised to 28 bytes: fails on the accepted connection in all three.
  - MSG_FASTOPEN check disabled: all three sends fail on both sockets in all three.
  - Bind rule removed: these image attacks still pass. By reading, the interpreter test's `bind` case (r4) covers it; I did not run that test on the mutant.
- r1, short addresses: a probe of this machine's kernel shows what f2 says. An IPv4 socket refuses 15 bytes and takes 16. An IPv6 socket refuses an IPv4 address at both lengths.
- r2, r3, r4: read the tests. They assert each row's `fails_when`, including 12 against 13 characters, 15 against 16 bytes, and ABI 2 refused by name.
- Filter code: jump offsets, the unsigned length comparison and the low half of the length argument are right. The two-byte disconnect stays allowed and reaches nobody.
- r7: README and error texts name Linux 6.2 and ABI 3. ADR 0070 got only a dated correction. A search for Landlock and the old socket path found one stale text, f1.
- Test isolation: the cleanup removes the real diagnostician, which mounts the same data volume as the memory test. That fits the explanation given for the red first stamp. I did not reproduce that red.

## Findings

- f1: `server.Listen` still explains plain TCP by a Landlock rule that is gone. Plain TCP can stay; give the reason that holds now, or drop the sentence.
- f2: also run the short IPv4 lengths on an accepted IPv4 connection, prepared before the limits as the listener is. The limit itself is sound: the spike's `probe.py` tried IPv4 sockets and its outcome says the kernel wants 16 bytes. ADR 0071's "The attacks try every length, for IPv4 and IPv6" becomes fully true with this fix.

## Notes

- Row r7 and the plan say a draft decision, and ADR 0071 is already accepted. The briefing says the operator pre-approved it in chat. I raise no finding, but the operator should know the record carries their name on that basis.
- Seccomp now holds the connection rule with no second layer on newer kernels. ADR 0071 states that as an accepted risk.
