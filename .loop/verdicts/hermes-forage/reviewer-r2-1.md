---
type: verdict
title: 'Verdict: hermes-forage reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-forage: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T02:25:56+00:00'
slug: hermes-forage
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1, f2 and f3 are fixed. f4 is fixed except for one clause, which repeats a mistake of mine from round 1. Removing that clause is enough, and I do not need to see it again.

## Checked

- I read the changed passages of the node page, the component page, ADR 0088 and the jobspec, and the code of Hermes 1.1.2 and forage behind f4.
- `test_hermes_forage.py`: 35 passed. I did not run the full gates again or check the stamp, which the dispatcher reports as green.

## Findings

- **f1**: resolved. Both steps have the full path. The new check prints the lines with `forage`, and tells the reader to stop when there are none. The pull names the same digest as the job.
- **f2**: resolved. Upstream's compose file does put the request log on a tmpfs, as the comment says.
- **f3**: resolved.
- **f4**: open, for the words "or a page that itself answers with an HTTP error". In round 1 I took this from the docstring of `_fetch_with_rescue` and did not check what forage returns. `is_origin_http_error` in Hermes's `plugins/web/_common.py` matches only `HTTP NNN from origin`. Forage has no such text: for a 401 it returns `HTTP 401: authentication required` (`app/extract.py`). I ran the pattern on that text and it does not match. So when every page of a request fails, Hermes passes the addresses on, a 401 among them. The page now promises the opposite, and that matters to a reader who wants to know which addresses leave the lab. The rest of the bullet is right: "One failed page among others stays an error."

## Notes

None.
