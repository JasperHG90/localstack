---
type: plan
title: 'Plan: cluster-maintainer-deploy'
description: Run the cluster maintainer on a node, with one user, one sandbox and one outbound allowlist per program.
slug: cluster-maintainer-deploy
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-hermes-answer
- cluster-maintainer-orchestrator
- cluster-maintainer-write-limits
- cluster-maintainer-local-run
status: draft
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:05:03+00:00'
---

# cluster-maintainer-deploy

## Intent

Run the three programs, the diagnostician first because it only reads. Each
gets its own user, credentials and gateway login. Outbound traffic is an
allowlist: OpenObserve and agentgateway for the diagnostician, GitHub and
agentgateway for the maintainer, only the other two programs and agentgateway
for the orchestrator. The maintainer starts with DRY_RUN set.

Still to decide: wait for the RISC-V board of
`.okf/proposals/riscv-worker-node.md`, or start on an existing node. The
sandbox comes with the images of `cluster-maintainer-sandbox` and needs
Landlock ABI 4, which is Linux 6.7, and seccomp. No node's kernel has been
measured, so check each candidate first. The riscv64 image cannot run on the
operator's machine, so its first run is on the board, before anything there
gets a credential.

The sandbox does not limit Unix sockets. Check whether Nomad puts its Task API
socket in a folder the programs can reach, and keep it out if so. Turning off
multipath TCP on the listener is untested, so check it on a node that has it.

The maintainer's log holds its model's words, which a release note can steer. If
that log goes to OpenObserve, the diagnostician reads it. Decide whether it is
collected, or whether the diagnostician leaves that job out.

It works when a real model answers a real question about the cluster from the
deployed diagnostician.
