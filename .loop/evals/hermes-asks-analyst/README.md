---
type: eval
title: 'Eval: hermes-asks-analyst'
description: 'Definition of done for hermes-asks-analyst: 9 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T07:51:22+00:00'
slug: hermes-asks-analyst
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 63f225e5e4cb34042da88121c11c69e41097d64fbcf0505abef0e8be6034ca3a
  at: '2027-01-02T07:51:22+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Hermes's tool ask_analyst sends a question to the analyst through Hermes's own token sidecar and returns the whole answer.
  Fails when: Against a made-up gateway whose completed task has contextId 'c1' and an answer split over two text parts, the registered tool ask_analyst does not make exactly one request, to the path /a2a/cluster-analyst, with A2A-Version 1.0, method SendMessage and the question as the only part; or its JSON result is not exactly the keys state (TASK_STATE_COMPLETED), answer (both parts joined, nothing cut) and context_id ('c1'). The builder writes this test.
- r2: A follow-up question continues the conversation that the earlier answer named.
  Fails when: Called with context_id 'c1', the tool does not send 'c1' as params.message.contextId; or, called without context_id, the message it sends has a contextId key. The builder writes this test.
- r3: The model cannot send the question to another address.
  Fails when: The properties of the tool's schema are not exactly question and context_id, or a call that also gives url and agent arguments reaches any path but /a2a/cluster-analyst on the made-up gateway. The builder writes this test.
- r4: When the analyst gives no answer, the tool tells the model why.
  Fails when: For any of five replies the tool raises or its result lacks the named text: HTTP 503 ('HTTP 503' and 'down'); HTTP 403 ('HTTP 403'); an A2A error with the message 'too long' ('too long'); a task in state TASK_STATE_FAILED whose status message is 'It broke' ('TASK_STATE_FAILED' and 'It broke'); a null result ('no answer'). The builder writes this test, parametrized over the five replies.
- r5: The deployed Hermes loads the ask_analyst plugin and waits for a whole answer.
  Fails when: Any of these is missing: ask_analyst in plugins.enabled of config.yaml; ask_analyst in both the line of hermes.hcl that removes old plugins and the cp -r line that copies them to /opt/data/plugins/; the templates of hermes.hcl that write ${ask_analyst} to local/ask_analyst/__init__.py and ${ask_analyst_yaml} to local/ask_analyst/plugin.yaml; the values ask_analyst and ask_analyst_yaml in services.tf, read from services/hermes/ask_analyst.py and ask_analyst.yaml; or the plugin's SECONDS is not 570, or a tool timeout in config.yaml is not above it. The builder writes this test.
- r6: Only a turn that the operator's own Telegram message started may ask the analyst.
  Fails when: With platform telegram, no scheduled job and a typed message, the guard's hook does not return None for ask_analyst in every form of shapes(). Or the hook raises or does not answer action 'block' for ask_analyst in any one form of shapes(), or for a tool_call list with terminal before ask_analyst, in any of: telegram with each of the five states of AUTOMATIC; platform email, a2a, desktop, api_server, cli, discord or the empty platform with a typed message; a scheduled job (HERMES_CRON_SESSION 1) on platform cron or telegram, also when the running job is BRIEF, which may read the Mac. The builder writes this test.
- r7: The gateway admits exactly Hermes and the operator to the analyst.
  Fails when: The first authorization rule of the route cluster-analyst-a2a is not exactly jwt.gateway_caller in ["hermes","operator"], its other rules or its login differ from those of hermes-a2a, or the caller list of the maintainer's or diagnostician's route changes. The test exists; the builder changes its expected analyst callers from operator alone to hermes and operator.
- r8: The gateway shows the analyst a token for Hermes that differs from the operator's.
  Fails when: The sorted tokens of the three agents' routes are not exactly the six of today plus $CLUSTER_A2A_ANALYST_HERMES, each once, or a token does not end in its caller's name. The test exists; the builder adds the new token to its expected list.
- r9 (judgment): The written knowledge says that the operator can ask the analyst through Hermes, and what risk that accepts.
  Fails when: No draft decision record replaces ADR 0086's requirement that the analyst's route admits only operator; or the record does not name the accepted risk, that Hermes's token can now reach an agent that reads every caller's prompts and that only the guard in Hermes limits this to the operator's own messages; or docs/how-to/ask-the-cluster-maintainer.md does not say how to ask the analyst, and ask a follow-up, through Hermes in Telegram; or docs/reference/llm-gateway.md does not list hermes as a caller of /a2a/cluster-analyst; or a sentence in those two pages or in the description of cluster_maintainer_a2a_callers still says that only the operator's token reaches the analyst.
