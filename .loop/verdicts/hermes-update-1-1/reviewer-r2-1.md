---
type: verdict
title: 'Verdict: hermes-update-1-1 reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-update-1-1: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T00:23:34+00:00'
slug: hermes-update-1-1
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three findings are fixed, and the fixes broke nothing they touched.

## Checked

I read the changed section and line in `.okf/components/hermes.md`, the hook in `.pre-commit-config.yaml` and the test of the way back. I did not stamp again: the coordinator says the stamp of this tree is green. The trial of the copy commands is the builder's, and I did not repeat it. I saw that the throwaway folder is gone from `/opt` on the Mac and that `/opt/data` still belongs to `localstack`.

## Findings

- **f1**: resolved. Step 2 now uses `sudo mv` and `sudo cp -Rcp`, and says why. The builder reports that a nested folder in a trial copy kept its owner and that the Mac's user could write in it. The test looks for the new command.
- **f2**: resolved. The page says 18.1.1.
- **f3**: resolved. The pattern names `bootstrap/roles/macos_hermes/defaults/main.yml` and no longer the Dockerfile, which holds no pin.
