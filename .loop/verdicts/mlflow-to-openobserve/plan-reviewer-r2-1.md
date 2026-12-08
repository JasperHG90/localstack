---
type: verdict
title: 'Verdict: mlflow-to-openobserve plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of mlflow-to-openobserve: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-08T15:06:46+00:00'
slug: mlflow-to-openobserve
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The p1 fix holds. O1 now carries the C4 page, the observability and edge diagrams with their PNGs, test_cluster_c4.py and test_seaweedfs_iam_config.py, so it can ship alone with the CLI gate green. O2 is now only okf pages and the how-to, which is a fair support outcome that needs O1. No new risk could break the plan.

## Checked

- test_every_nomad_job_has_containers reads vertex ids from the edge, data, ai and observability PNGs. The oauth2-proxy jobs are drawn in edge.drawio, so the new proxy box belongs there and OpenObserve's goes in observability. Both files are in O1's touches.
- test_seaweedfs_iam_config.py hard-codes KEYLESS_JOBS, and it is now in O1's touches.
- The intent now says the proxy reaches OpenObserve at its LAN address (or runs on orangepi4a) and sets OAUTH2_PROXY_PASS_BASIC_AUTH=false. scripts/check_oauth2_proxy_guard.py checks only for skip-auth keys, so a LAN upstream does not trip it. The script's JOBSPECS tuple has to gain the new file, and the script is in touches.
- The facts.json outcomes, touches and needs match the prose.
- mlflow-removal: its outcomes also touch shared files (services.tf, secrets.tf, haproxy.hcl, backup-s3.hcl, tiles.json, cluster-c4.md, placement.md). This ticket depends on it and builds on top of it, so the overlap is ordering, not a conflict. mlflow-removal edits ai.drawio, and this plan edits observability.drawio and edge.drawio.
- The three listed risks keep their round 1 spike evidence. Nothing in the revision touches them.

## Findings

- p1: resolved. O1's touches now hold the C4 diagram files, cluster-c4.md, test_cluster_c4.py and test_seaweedfs_iam_config.py.

## Notes

OpenObserve serves its UI and OTLP ingest on the same port. The LAN port that ingest needs therefore also exposes the UI behind OpenObserve's own login, the same way registry-ui works. Round 1 judged that this meets ADR 0009, and I am not raising it again.
