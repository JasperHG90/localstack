---
type: verdict
title: 'Verdict: nomad-log-job-label plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of nomad-log-job-label: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T09:02:39+00:00'
slug: nomad-log-job-label
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revision resolves p1. The plan now names a `nomad alloc restart` of the one alloc of each of the three oauth2-proxy jobs as the check step, and O3's checked-by says the same. The recorded evidence shows that a Nomad task restart recreates the podman container with the new labels. No open risk could break the plan.

## Checked

- p1: Spike 4's stdout shows the dash `backend` task restarted by its template (`change_mode = restart`, a Nomad task restart, which is the same path `nomad alloc restart` takes). It came back as a new container carrying `com.hashicorp.nomad.job_name=dash`. So the restart step will give the three gates their labels.
- The claims about the three oauth2-proxy jobs hold against `deployments/infrastructure/services/oauth2-proxy*.hcl`. Each is `type = "service"` with no `count`, so it runs one alloc. Each runs on podman with `network_mode = "host"`, and its only template reads static KV (OIDC client and cookie secret). None has a volume. A restart costs only a few seconds of gate downtime.
- `oauth2-proxy-openobserve` runs on orangepi4a, a jammy node. Its restart also exercises the podman 3.4.4 path that R1 leaves for the builder to confirm at rollout.
- The prose now states that the socket proxy runs with `network_mode = "host"`. That closes the gap I noted in round 1, where spike 3 ran in a shared netns.
- R1 to R5: there is no change to the evidence since round 1. Spike 7 re-checks R3 for gradual coverage against the spike 2 and spike 4 runs, and it supports the claim.
- 2.0 facts: O3's checked-by matches the new paragraph. O1 and O2 are support, O3 is the behaviour and needs both, and O4 needs O3. Each `fixes` and `touches` still matches the prose. The restart is a verification step, not a file change, so no touches are missing.

## Findings

- p1: resolved. The plan names the restart, and spike 4 shows that a task restart recreates the container with the labels.

## Notes

As noted in round 1, the socket proxy is a new privileged system job that brokers Docker API access, so it may meet the repo's bar for a decision record. That is a build-time duty, not a plan risk.
