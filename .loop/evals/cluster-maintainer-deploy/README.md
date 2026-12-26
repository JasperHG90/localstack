---
type: eval
title: 'Eval: cluster-maintainer-deploy'
description: 'Definition of done for cluster-maintainer-deploy: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-26T21:46:27+00:00'
slug: cluster-maintainer-deploy
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 0a86206790a13d1fd707ac1152bfa29eab92576bb567dea45a41168da3a7d02d
  at: '2026-12-26T21:46:27+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the board's compose file, merged with the laptop's, runs the three programs and one proxy each with the same limits, restarts them after a reboot, names ollama/deepseek-v4.1-flash:1214, keeps DRY_RUN, publishes no port, gives each proxy only its own hosts, and starts the orchestrator without the maintainer when there is no GitHub token
  Fails when: a program loses a limit, a container on the agents' network can reach outside, a port is published, DRY_RUN is missing, the model differs, a proxy lists a host its program does not need, or the maintainer starts without its profile
- r2: agentgateway has a route to the orchestrator for operator only and one to the diagnostician for operator and hermes only, each with a strict Vault token check, Hermes's list of allowed methods, and a token of its own per caller and agent
  Fails when: another caller, a virtual key, ListTasks or a missing token gets through a rule, hermes may reach the orchestrator, or two routes share a token
- r3: each program gets only its own credentials: a virtual key limited to its models, the OpenObserve login limited to metrics and the nomad and journal log streams, and a Nomad token that only reads
  Fails when: a key allows a model its program does not use, the login may read traces or another log stream or may not read metrics, the Nomad token is of type management or holds another policy than dash-read, or a program's folder on the board gets another program's file
- r4: the board is in no inventory that the cluster's playbooks use, and its own playbook installs no Nomad, Vault or Consul
  Fails when: cluster.ini names the board, or its playbook installs a HashiCorp package
- r5 (judgment): the attacks pass on the board with the images that are deployed, before any credential is copied there
  Fails when: a run of test-sandbox-on fails, or a credential was on the board before it passed; the board is not reachable from every machine, so a reviewer checks the run's output
- r6 (judgment): after a restart of the board, a question about the real cluster asked through agentgateway as operator gets an answer from the deployed diagnostician with the real model, using logs, metrics and Nomad, and a caller off the list is refused
  Fails when: no real answer comes back, it comes from the fake model, one of the three sources refuses the diagnostician, or an unlisted caller gets through; checked by hand on the live system
- r7 (judgment): docs/ says how to ask the maintainer and how to deploy it, .okf/ describes the board and why it is outside Nomad, and no page still calls the deployment open
  Fails when: a page is missing, or one states as fact something the change made false
- r8: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
