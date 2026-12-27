---
type: eval
title: 'Eval: redis-logins-survive-restart'
description: 'Definition of done for redis-logins-survive-restart: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T03:57:20+00:00'
slug: redis-logins-survive-restart
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 3c0314518684a7ed1d6f46425d38da8a51ed826b18f602c4475968b17a2b5b03
  at: '2026-12-27T03:57:20+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: a login made while Redis runs, with the script and settings from the jobspec, still works with the same limits after Redis is killed and starts again, and a deleted login stays gone
  Fails when: the login is refused after the kill, may touch another prefix, or a deleted login works again
- r2: the admin password comes from Vault at every start, and no password is in the saved file in plain text
  Fails when: after a changed password the old one works or the new one does not, or the file holds a password
- r3 (judgment): on the live cluster embark uses its cache again, and still does after Redis is killed and restarted without a restart of embark
  Fails when: embark logs a refused login after the kill; checked by hand on the live system after the merge
- r4 (judgment): no comment or page still says that a restart of Redis deletes the logins or that embark needs a restart by hand after one
  Fails when: redis.hcl, database.tf, embark.hcl or a page under .okf/ or docs/ says so
- r5: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
