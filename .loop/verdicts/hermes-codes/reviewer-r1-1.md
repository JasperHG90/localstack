---
type: verdict
title: 'Verdict: hermes-codes reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-codes: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T18:51:22+00:00'
slug: hermes-codes
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

I found no way to push a ref outside `hermes/`, to reach a private or foreign repository, or to get the token out of the proxy. Two things block. One header lets sandbox code fill the Mac's memory through the proxy, and the live record for r14 does not show the chat tools on the gateway, which the row asks for.

## Checked

- **Gates.** I ran `gate_stamp hermes-codes`: green, fingerprint `0f2263743fb9`, both gates and r1 to r13 passed. `kmctl check` in the worktree: all checks passed.
- **The proxy, attacked offline** with raw sockets, a recording upstream and a fake API that calls every repository public:
  - Refused with nothing sent upstream: `main` sent chunked with a conflicting Content-Length, `Transfer-Encoding: gzip, chunked`, a negative chunk size, Content-Length -1 with a closed sender, `...git` and `..git` as repository, `%2f` in the path, an absolute URL, an extra query, two spaces before the ref, and a NUL in a `shallow` line.
  - Two requests on one connection: the allowed one was forwarded, the `main` one was not.
  - Duplicate Content-Length with `0000` first: only the four probe bytes went upstream.
  - Duplicate Content-Encoding: the push is forwarded, but the header is not, so GitHub would read the same bytes the proxy read.
  - Forwarded, harmless by reading: `refs/heads/hermes/../main` and a newline inside a ref. git takes the whole text as the name and its ref format forbids both. A GET to `info/refs` may carry a body, which that route does not use.
  - Each request opens a new connection to GitHub and only that request carries the login, so leftover bytes could at most be a request without a login.
  - By reading: a redirect from the API is not 200, so a renamed or moved repository is refused. The commands are checked on the same stored bytes that are sent.
- **Eval rows.** I read the test of each row against its `fails_when`; r1 to r13 assert it. In r4 the login is compared after the first push only.
- **r14, by judgment.** I read spike 2, its scripts and its output. Go, Rust, the push to `hermes/sandbox-check` and the refusal of `main` are shown from inside the sandbox. The chat tools are not shown as the row asks (f2).
- **ADR 0080** agrees with the code. `any_ref` in `deployments/infrastructure/variables.tf` supports its "most Vault roles" remark, and this repository's workflows run on GitHub's own runners. I did not check the App's permissions on GitHub, nor the operator's advance approval beyond the brief and the plan.
- **Private data.** A pattern search of the added lines for ticket ids, tokens, keys and email addresses found nothing, and I saw no client name in the diff.

## Findings

- **f1**, medium. `int("-1")` is below `MAX_PUSH_BYTES`, and `self.rfile.read(min(-1, 1 << 20))` reads until the sender stops, all in memory. I sent `Content-Length: -1` to `/someone/else.git/git-receive-pack` and 700 MiB of data: the proxy grew from 22 MB to 740 MB, and nothing stopped it. The body is read before the owner is checked, so any path that matches the route works. The task is `raw_exec`, and I see nothing in the job that would enforce its 64 MB on macOS. A page with hidden instructions could so take down the Mac that runs Hermes. Refuse a Content-Length that is not plain digits, and a negative chunk size too, and add both to the r7 test.
- **f2**, medium. The row fails when the record lacks "one successful use on the live gateway of each of session_search, delegation, todo, vision and tts". The spike says itself that they ran through `hermes chat`, not Telegram. The script passes `-t` with the toolset and sets its own environment, so a mistake in `platform_toolsets.telegram`, or a variable or program missing in the gateway's task, would not show. Use each tool once in a session of the running gateway and record it, or have the operator change the row.
- **f3**, low. `docs/reference/llm-gateway.md` line 180 says "mememory".
- **f4**, low. `Proxy` has no `timeout`, `Threaded` starts a thread per connection without limit, and a chunk is read in one piece. Several connections that each send a 500 MiB chunk have the effect of f1. A socket timeout, chunks copied in 1 MiB parts and a small limit on simultaneous pushes would do.

## Notes

- A malformed length is answered with 502 "GitHub could not be reached: ValueError", which names the wrong cause.
- The command of eleven minutes had no result when the spike was written. No row asks for it, but it is the only live evidence for the 15-minute limit, so add its result to the record.
- Spike 2 records tree `e796e99a2663`, not the stamped `0f2263743fb9`. I did not find out why; run the next live check on the final tree.
