---
type: eval
title: 'Eval: hermes-heartbeat-trial'
description: 'Definition of done for hermes-heartbeat-trial: 14 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T08:05:26+00:00'
slug: hermes-heartbeat-trial
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 1b66f995078765789bb2e9f000bc74cb650a6b7a6916bfbd8d637d2104fa2b0f
  at: '2027-01-02T08:05:26+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The job's setup script replaces plugins/heartbeat2 with the content of the downloaded archive.
  Fails when: After the setup.sh of hermes.hcl runs in sh, with /opt/data moved to a temporary folder, a stand-in curl that gives only a small made-up archive of heartbeat2 and fails for every other address, and the script's SHA-256 set to that archive's, plugins/heartbeat2 does not hold exactly the files of the archive, with __init__.py, plugin.yaml and the package folder heartbeat2 directly in it. A file that only an earlier copy had counts as a failure. The builder writes this test.
- r2: The setup script downloads heartbeat2 at the pinned commit and names the pinned archive's SHA-256.
  Fails when: The one address with heartbeat2 that the setup script gives the stand-in curl is not exactly https://github.com/electricsheephq/heartbeat2/archive/2caa79e6e8e94736808183356e04c2b188f82a64.tar.gz, or hermes.hcl does not hold the SHA-256 80a3f050d7b88132d23122f4323735a5d189bfe828afe377929d7c37dd1fdc86. The builder writes this test.
- r3: The setup script warns and finishes when heartbeat2 cannot be downloaded or its archive has changed, so Hermes still starts.
  Fails when: For any of four cases (curl exits 22 for heartbeat2, or gives an archive of it with another SHA-256, each with and without a copy from an earlier deploy), setup.sh exits nonzero, does not print 'hermes: config sync complete', or prints no line with 'WARN' that names heartbeat2. The builder writes this test.
- r4: A failed download leaves the heartbeat2 of the last deploy in place.
  Fails when: After setup.sh runs with a curl that exits 22, a file in the earlier plugins/heartbeat2 is missing or has other bytes, or the script never asked curl for the pinned heartbeat2 archive. The builder writes this test.
- r5: A heartbeat2 archive whose SHA-256 is not the pinned one is never used.
  Fails when: After setup.sh runs with a curl that gives a readable archive of heartbeat2 with another SHA-256, any file of that archive is under plugins/, or a file in the earlier plugins/heartbeat2 is missing or has other bytes, or plugins/heartbeat2 exists when there was no earlier copy, or the script never asked curl for the pinned archive. The builder writes this test.
- r6: Hermes's main config.yaml turns heartbeat2 on.
  Fails when: In the config.yaml that the deploy writes, plugins.enabled does not hold heartbeat2, or plugins.disabled does. Hermes loads no plugin that the list leaves out, and says nothing about it. The builder writes this test, and adds the name to the exact list in test_inbox_and_market_desk_are_on.
- r7: heartbeat2 may start a turn in a chat.
  Fails when: plugins.entries.heartbeat2.allow_gateway_injection in the config.yaml that the deploy writes is not the boolean true, or it is under settings, where Hermes does not read it. The builder writes this test.
- r8: A wake that Hermes proposes waits for the operator.
  Fails when: plugins.entries.heartbeat2.settings.agent_can_create in the config.yaml that the deploy writes is not the string ask_first. The plugin's default is yes. The builder writes this test.
- r9: heartbeat2 has the trial's daily limits, and no turns of its own time.
  Fails when: In plugins.entries.heartbeat2.settings of the config.yaml that the deploy writes, any of these is missing or is not this integer: max_model_wakes_per_day 4, max_messages_per_day 3, role_turns_per_day_max 1, own_time_hours 0. The builder writes this test.
- r10: heartbeat2 keeps its quiet hours from 22:00 to 08:00, in Dutch time.
  Fails when: In plugins.entries.heartbeat2.settings of the config.yaml that the deploy writes, timezone is not the string Europe/Amsterdam (Hermes's own timezone is UTC), or quiet_hours is there with any value but 22:00-08:00, or quiet_hours_urgent is there and not false. The builder writes this test.
- r11: heartbeat2 runs no watcher on the Mac.
  Fails when: In plugins.entries.heartbeat2.settings of the config.yaml that the deploy writes, any of the plugin's six source settings (source_command, source_file, source_process, source_url, source_events, source_silence) is missing or is not the boolean false, or probe_commands is missing or is not the empty string. Each one is on by default. The builder writes this test.
- r12: A turn that a mail starts does not get heartbeat2's tool, and a Telegram turn does.
  Fails when: In the config.yaml that the deploy writes, known_plugin_toolsets.email does not hold heartbeat2, or platform_toolsets.email does, or known_plugin_toolsets.telegram holds heartbeat2 while platform_toolsets.telegram does not, or agent.disabled_toolsets holds heartbeat2. Hermes turns a plugin's toolset on for each platform unless it is known there and not listed. The builder writes this test.
- r13: Only Hermes's main profile gets heartbeat2, not the profiles triage and ship.
  Fails when: After setup.sh runs with a curl that gives the made-up heartbeat2 archive, plugins/heartbeat2 is missing from the main data folder, or is in profiles/triage/plugins or profiles/ship/plugins, or the config.yaml of triage or ship names heartbeat2. The builder writes this test.
- r14 (judgment): The component page of Hermes says what heartbeat2 may do, what it cannot prevent and how to remove it.
  Fails when: .okf/components/hermes.md leaves out any of these, or says something else than hermes.hcl and config.yaml do. What it may do: start a turn in a chat at a set time, only for what the operator made or confirmed with /pulse ok, with at most four turns and three messages a day for Hermes's own wakes, and no watchers. What it cannot prevent: a wake has the tools of its chat and can read what is in that chat, mail text included; the limits do not stop the operator's own reminders, nor a confirmed wake that Hermes marked as asked for; Hermes can reword the operator's reminder without asking; the turn after a background command runs risky commands unchecked; the plugin's cap in dollars does nothing. How to remove it: a revert and a deploy, with its data left in /opt/data/plugin-data/heartbeat2.
