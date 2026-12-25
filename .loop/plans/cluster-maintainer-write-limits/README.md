---
type: plan
title: 'Plan: cluster-maintainer-write-limits'
description: Restrict what the repository maintainer may edit, and fix its retry and merged pull request handling.
slug: cluster-maintainer-write-limits
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-split
status: draft
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:04:39+00:00'
---

# cluster-maintainer-write-limits

## Intent

Before the maintainer gets a GitHub token, close three gaps found in the
review of pull request 23 on 2026-12-25:

- Its blocklist lets it edit database roles, storage IAM policies, the
  gateway's authorization rules and decision records. Use a short allowlist.
- When creating a pull request fails after the branch exists, every retry is
  refused as already proposed. Clean up the branch or detect the missing pull
  request.
- A merged pull request shows as closed, and the prompt says closed means
  turned down. Report merged as merged. The duplicate check also reads only
  the newest 100 items.

It works when a test covers each case.
