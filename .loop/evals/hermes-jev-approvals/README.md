---
type: eval
title: 'Eval: hermes-jev-approvals'
description: 'Definition of done for hermes-jev-approvals: 23 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:22:21+00:00'
slug: hermes-jev-approvals
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: af5fee07c901a828553aa208d6a129d505051474187babed2886a22f837857eb
  at: '2027-01-01T20:22:21+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The job's setup script replaces plugins/jev-approvals with the folder `plugin` of the downloaded archive.
  Fails when: After the setup.sh of hermes.hcl runs in sh, with /opt/data moved to a temporary folder, a stand-in curl that gives only a small made-up archive of hermes-jev-approvals and fails for every other address, and the script's SHA-256 set to that archive's, plugins/jev-approvals does not hold exactly the files of the archive's folder plugin, with __init__.py and plugin.yaml directly in it. A file that only an earlier copy had, or a file from outside the folder plugin, counts as a failure. The builder writes this test.
- r2: The setup script downloads the decision plugin at the pinned commit and accepts only the pinned archive.
  Fails when: The address the setup script gives the stand-in curl for hermes-jev-approvals is not exactly https://github.com/anpicasso/hermes-jev-approvals/archive/f4e2d75bf14b13b2336464a5baeb3c11e967ad36.tar.gz, or the SHA-256 values in hermes.hcl are not exactly two: 4a59e5e9dc0957df648afeabc14290063463257ffebc842db4de3281271971f8 for hermes-labs-plugins and 319904ce31df1dafa748751bb37b30f8ed4aae8eac7cea235ae52f01eabbc2fd for hermes-jev-approvals. The builder writes this test, and changes test_the_plugins_come_from_the_pinned_commit, which allows one SHA-256.
- r3: The setup script finishes when the decision plugin cannot be downloaded or its archive has changed, so Hermes still starts.
  Fails when: For any of four cases (curl exits 22 for hermes-jev-approvals, or gives an archive of it with another SHA-256, each with and without a copy from an earlier deploy), setup.sh exits nonzero, does not print 'hermes: config sync complete', or prints no line with 'WARN' that names hermes-jev-approvals. The builder writes this test.
- r4: A failed download leaves the decision plugin of the last deploy in place.
  Fails when: After setup.sh runs with a curl that exits 22, a file in the earlier plugins/jev-approvals is missing or has other bytes, or the script never asked curl for the hermes-jev-approvals archive. The builder writes this test.
- r5: A decision plugin archive whose SHA-256 is not the pinned one is never used.
  Fails when: After setup.sh runs with a curl that gives a readable archive of hermes-jev-approvals with another SHA-256, any file of that archive is under plugins/, or a file in the earlier plugins/jev-approvals is missing or has other bytes, or plugins/jev-approvals exists when there was no earlier copy, or the script never asked curl for that archive. The builder writes this test.
- r6: Hermes's main profile lets a model judge marked commands, and the profiles triage and ship do not.
  Fails when: After the config task's script runs, approvals.mode is not the string smart in config.yaml, or is not the string off in profiles/triage/config.yaml or profiles/ship/config.yaml. The builder writes this test, and changes the line of test_hermes_asks_before_it_runs_a_shortcut that expects off.
- r7: No part of the Hermes job switches all approvals off with HERMES_YOLO_MODE.
  Fails when: The rendered hermes job sets HERMES_YOLO_MODE, to any value, in the Env of any task (the gateway and the dashboard among them) or in any template, or the .env that the config task's script writes to the data folder or to a profile has it. Leaving it in only one of the two places that set it today fails this row. The builder writes this test.
- r8: Approvals go to ollama/clef:27b on the lab's own gateway through the decision plugin, with no key in that section.
  Fails when: auxiliary.approval in the config.yaml that the deploy writes is not exactly provider typesafe-jev, model ollama/clef:27b and base_url https://agentgateway.lab.orangecluster.nl/v1/systemone. An extra key there, such as key_env, api_key or fallback_chain, fails, because a key makes Hermes skip the plugin. It also fails when plugins.disabled names jev-approvals. The builder writes this test.
- r9: The decision plugin is told the name of its key in its own settings, and gets no other setting.
  Fails when: plugins.entries.jev-approvals.settings in the config.yaml that the deploy writes does not have key_env as its only key, or key_env is empty or AGENTGATEWAY_API_KEY, which holds a placeholder. The builder writes this test.
- r10: The gateway and the dashboard of Hermes both get the approvals key from Vault under the name that the plugin reads.
  Fails when: In the rendered hermes job, the task hermes or the task dashboard has no template with env = true that sets the variable named by plugins.entries.jev-approvals.settings.key_env from a field of a Vault secret, or services.tf does not give that secret's path from the vault_kv_secret_v2 resource that holds Hermes's copy of the key, or the field read is not one that this resource writes. The builder writes this test.
- r11: The gateway's virtual key hermes-approvals may use one model, the one that Hermes's approvals name.
  Fails when: agentgateway_virtual_keys in deployments/applications/variables.tf, read by Terraform, has no entry hermes-approvals, or its list is not exactly ["ollama/clef:27b"], or that model is not auxiliary.approval.model in Hermes's config.yaml. The builder writes this test.
- r12: Terraform writes a copy of the approvals key where Hermes's job may read it.
  Fails when: deployments/applications/secrets.tf does not have exactly one vault_kv_secret_v2 resource that takes its value from the virtual key ["hermes-approvals"], or that resource's name does not start with default/hermes/. The builder writes this test.
- r13: Every deploy installs the plugin that forbids the fallback, also when every download fails.
  Fails when: After setup.sh runs with a curl that exits 22 for every address, plugins/approval_no_fallback/__init__.py or plugin.yaml is missing, or __init__.py is not the text of deployments/applications/services/hermes/approval_no_fallback.py, or the name in plugin.yaml is not approval_no_fallback, or its kind is set to anything but standalone, or services.tf does not fill the jobspec from approval_no_fallback.py and approval_no_fallback.yaml. The builder writes this test.
- r14: Hermes's config.yaml turns on the plugin that forbids the fallback.
  Fails when: In the config.yaml that the deploy writes, plugins.enabled does not hold approval_no_fallback, or plugins.disabled does. Hermes loads no plugin that the list leaves out, and the chat model then decides in an outage. The builder writes this test, and adds the name to the exact list in test_inbox_and_market_desk_are_on.
- r15: The shipped hook forbids the fallback for every failure of the decision plugin's provider, in an answer that Hermes accepts.
  Fails when: The test runs register of the shipped approval_no_fallback.py with a stand-in Hermes, and it does not register exactly one hook, named transform_api_error_classification. Or that hook, called with provider typesafe-jev and the other ten keyword arguments of Hermes 1.1.2 (model, status_code, error_type, error_code, error_message, error_body, error, approx_tokens, context_length, num_messages), raises or returns anything but a dict whose should_fallback is False and whose reason is a value of Hermes 1.1.2's FailoverReason, for any status_code of None, 200, 400, 401, 402, 403, 404, 429, 500, 502, 503 and 504. The test holds the allowed reasons as a fixed list, such as unknown, billing and timeout. The builder writes this test.
- r16: The shipped hook tells Hermes not to try a failed decision call again, so an outage reaches the operator soon.
  Fails when: The hook of the shipped approval_no_fallback.py, called with provider typesafe-jev as Hermes calls it, returns a dict whose retryable is missing or not False, for any status_code of None, 429 and 503. The builder writes this test.
- r17: The shipped hook leaves the failures of every other provider to Hermes.
  Fails when: The hook of the shipped approval_no_fallback.py returns anything but None, or raises, for provider agentgateway, custom, openrouter or an empty string, with status_code None, 402 or 503. The builder writes this test.
- r18: A scheduled job still runs marked commands without a question.
  Fails when: approvals.cron_mode in the config.yaml that the deploy writes is not the string approve. Without it Hermes uses deny. The builder writes this test.
- r19: A webhook, an API call without a listener and a turn that Hermes starts itself still run marked commands without a question.
  Fails when: approvals.unattended_mode in the config.yaml that the deploy writes is not the string approve. Without it Hermes uses deny. The builder writes this test.
- r20: The gateway's reference page lists the approvals key among its callers.
  Fails when: The table below '## Callers' in docs/reference/llm-gateway.md does not have exactly one row that names `hermes-approvals`, or that row does not say virtual key, or the models in its last column are not exactly `ollama/clef:27b`. The builder writes this test.
- r21 (judgment): The component page of Hermes says which commands are judged, by which model, and which are not.
  Fails when: .okf/components/hermes.md still says that Hermes runs with HERMES_YOLO_MODE=true or with approvals.mode off in its main profile, or does not name ollama/clef:27b as the judge of marked commands in a chat, or does not say that the operator is asked when the model does not approve or cannot be reached, or does not name what is not judged: commands that match no pattern, the github, mac and OpenViking tools, scheduled jobs, webhooks and turns that Hermes starts itself, and the profiles triage and ship.
- r22 (judgment): The component page of Hermes names the way round the check.
  Fails when: .okf/components/hermes.md does not say that a model that was refused can start a background command or make a scheduled job, and that the refused command then runs unchecked in the turn that follows.
- r23 (judgment): A new decision record says why a decision model judges Hermes's risky commands.
  Fails when: The change adds no new record in .okf/decisions/ on this choice (0092, or the next free number), or the record does not name the model and the rejected local/d1-2B-MLX-4bit, or does not say that an outage asks the operator instead of the chat model, or does not say that turns without a person run marked commands by the operator's choice, or does not say that the sandbox stays the barrier (ADR 0066), or the change rewrites the accepted text of ADR 0066.
