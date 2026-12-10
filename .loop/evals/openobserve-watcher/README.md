---
type: eval
title: 'Eval: openobserve-watcher'
description: 'Definition of done for openobserve-watcher: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T05:42:41+00:00'
slug: openobserve-watcher
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 511db3c6ff0e7c7b5632f65b9d5cbff3bf409365e5c166720ebe8ba6b06fd4b8
  at: '2026-12-10T05:42:41+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: the openobserve-watcher job is a periodic batch job every five minutes with prohibit_overlap, constrained to jetson-orin-nano, its task runs as user root with network_mode host and an image pinned by digest
  Fails when: the period, prohibit_overlap, node constraint, user, network mode or digest pin differs or is missing
- r2: O1: the job mounts the openobserve_watcher_state volume, which deployments/infrastructure/services.tf declares as a mkdir nomad_dynamic_host_volume on jetson-orin-nano, and the applications root declares no host volume
  Fails when: the volume is missing from the infrastructure root, sits in the applications root, uses another plugin or node, or the job does not mount it
- r3: O1: the job reads the bot token from default/openobserve-watcher/telegram through a Nomad template into secrets/ and passes it to curl only through a config file (-K), never on a command line; Terraform writes that path with data_json_wo from an ephemeral read of default/grafana/telegram, and the chat id comes from var.telegram_alert_chat_id
  Fails when: the token appears in any args or command, the template reads another path, the KV write stores the token in state, or the chat id is hard-coded
- r4: O1: the check script sends one message when OpenObserve /healthz fails after its retries while the stored state is up, one when it passes while the state is down, none otherwise, and writes the new state only after Telegram accepts the message; a missing state file counts as up
  Fails when: the script sends on a run with no state change, skips a change, writes state before a successful send, or treats a missing file as down
- r5: O2: gates pass; .okf/components/openobserve.md says what watches OpenObserve, and deployment-layers.md and host-volumes.md list openobserve_watcher_state
  Fails when: just pre_commit, the cli tests or kmctl check fails, or either page omits the volume
- r6 (judgment): after the applies, with OpenObserve stopped long enough for one failed run, the Telegram chat gets one down message, the next run is quiet, and starting OpenObserve again gets one back message
  Fails when: no down message, a second down message on the next run, or no back message
