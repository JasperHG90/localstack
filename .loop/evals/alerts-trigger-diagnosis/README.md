---
type: eval
title: 'Eval: alerts-trigger-diagnosis'
description: 'Definition of done for alerts-trigger-diagnosis: 30 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T10:43:15+00:00'
slug: alerts-trigger-diagnosis
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: c9f1ebc389995ff8842e678b0e82fdda639b4bafe249203c20927ccf72d18af4
  at: '2026-12-30T10:43:15+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: every alert whose description starts with [critical] goes to telegram first and to the diagnostician second, and no other alert goes to the diagnostician
  Fails when: over all alert files, a [critical] alert's destinations are not exactly telegram and then the diagnostician's destination, any other alert names the diagnostician's destination, or the test finds fewer than 18 [critical] alerts or none in one of cluster-health.json, backups.json and retrieval-quality.json; the builder writes this test
- r2: the diagnostician's destination posts a valid A2A SendMessage request for each critical alert to OpenObserve's own gateway proxy
  Fails when: the destination's URL is not http://127.0.0.1:18080/a2a/cluster-diagnostician, its method is not post, it lacks the header A2A-Version: 1.0 or names another template than its own, or the template filled in for any [critical] alert is not JSON with method SendMessage and a user message whose text holds the alert's status, name and description; the builder writes this test
- r3: the push script creates the diagnostician's template and destination next to Telegram's, before the alerts that name them, and leaves them alone when nothing changed
  Fails when: against the fake OpenObserve, a first push does not POST both templates and both destinations once, posts a destination before its template or an alert before its destinations, or a second push writes a template or destination again; the builder writes this test
- r4: the diagnostician answers OpenObserve at once, before the diagnosis
  Fails when: with a model that has not answered yet, the SendMessage request of a firing alert gets no successful answer, or the model is called before that answer is given; the builder writes this test in alerts_test.go
- r5: only an alert with the status firing starts a diagnosis
  Fails when: a message with the status resolved, or with any status but firing, leads to a model call or a report, or a firing alert whose description holds the word resolved leads to none; the builder writes this test
- r6: alerts that arrive within the two-minute window become one question and one report
  Fails when: ten different firing alerts within one minute give more or fewer than one diagnosis and one report, the question lacks the name or description of one of the ten, or the diagnosis starts less than two minutes after the first alert; the builder writes this test on a fake clock
- r7: one alert diagnosis runs at a time, and alerts that arrive meanwhile form the next question
  Fails when: a second alert diagnosis starts while the first still runs, or two new alerts that arrive during the first are lost or give more than one further question; the builder writes this test
- r8: the same alert starts at most one diagnosis in four hours
  Fails when: an alert with the same name and filled-in description, repeated every 30 minutes, starts a second diagnosis within three hours of the first, or starts none when it fires again five hours after the first; the builder writes this test on a fake clock
- r9: an alert with the same name but another filled-in description counts as another alert
  Fails when: NodeDown for a second node one hour after NodeDown for the first starts no diagnosis, or two NodeDown messages for two nodes with the same alert time are not both in the one question; the builder writes this test
- r10: agentgateway lets openobserve through to the diagnostician with a token of its own, which the board accepts for the caller openobserve
  Fails when: the diagnostician's callers in agentgateway are not exactly hermes, openobserve and operator, openobserve is shown another caller's token, or the token on the gateway's side differs from the one in the diagnostician's callers file; the builder writes the first test and extends the other two, which exist
- r11: the caller openobserve can only hand in alerts, and no other caller can
  Fails when: a message from openobserve that is not an alert reaches the model or gives a report, or the text of a firing alert sent by hermes or operator starts alert work instead of being answered as a question; the builder writes this test
- r12: the caller openobserve never gets a diagnosis back
  Fails when: the answer to openobserve's SendMessage, or to its GetTask for that task after the diagnosis has ended, holds any text of the model's answer; the builder writes this test
- r13: the diagnostician's code posts one signed report with the cause and the next step to Hermes
  Fails when: after one diagnosis the made-up webhook got no report or more than one, its signature does not verify with the diagnostician's own report secret, or its text lacks the model's cause or next step; the builder writes this test
- r14: the model gets no tool to send the report or to reach the maintainer
  Fails when: the tools offered to the model during an alert diagnosis differ from those offered for a question, or one of them can post to Hermes or call the maintainer or the orchestrator; the builder writes this test
- r15: the report passes the filter for Hermes
  Fails when: the posted text holds a log line that the model copied into its cause or next step, a secret, or any text under Evidence, or an answer without the three headings is posted as the model wrote it; the builder writes this test
- r16: the report holds no link that the model wrote
  Fails when: after a cause and a next step with a bare http and https URL, a URL in angle brackets, a Markdown link and a Markdown link nested in another, the posted text still holds http://, https:// or ](, or loses the plain words around the links; the builder writes this test
- r17: a diagnosis that fails is reported in fixed words
  Fails when: after the model returns an error with a marker text, no report is posted, the report holds the marker or other text of the error, or two failures with different errors for the same alert give different words; the builder writes this test
- r18: a diagnosis report that Hermes refuses is sent again
  Fails when: after the webhook answers one 503 and then accepts, the report is lost, reuses the refused webhook-id, or is delivered more than once; the builder writes this test on a fake clock
- r19: the maintainer's reports and metrics stay as they are after the sender moves to a shared package
  Fails when: a diagnosis report counts in cluster_maintainer_work_total or cluster_maintainer_reports_total, or one of the maintainer's own report tests, which exist, fails; the builder writes the first test
- r20: Hermes delivers the diagnosis to Telegram without a model and without its chat history
  Fails when: Hermes's config has no second webhook route with signature generic, prompt {text}, deliver telegram and deliver_only true, that route sets mirror_to_session to true, or the cluster-maintainer route differs from today's; the builder writes this test
- r21: the diagnosis route has a secret of its own, which only Hermes and the diagnostician get
  Fails when: the route has no secret of its own written as $$${env:NAME} in config.yaml, its value comes from the same Terraform resource as the maintainer's report secret, the orchestrator or the maintainer gets it, the diagnostician gets the maintainer's, or the board's playbook does not copy it to the diagnostician; the builder writes this test
- r22: Hermes does not start without a real value for the diagnosis route's secret
  Fails when: the start script from hermes.hcl, run with a stand-in for hermes, reaches `hermes gateway run` while the secret's variable is unset, empty or the literal text ${env:NAME}, or does not reach it with a real value; the builder writes this test
- r23: agentgateway passes the diagnosis report on at one exact path for POST only, and the diagnostician sends it there
  Fails when: the webhook paths that reach Hermes's webhook port are not exactly /webhooks/cluster-maintainer and the diagnosis route's path, one of them is a prefix match or lacks the rule request.method == "POST", or the diagnostician's live report URL is not https://agentgateway.lab.orangecluster.nl with the diagnosis route's path; the builder writes this test
- r24: a report ends with a suggested update only for a component that the maintainer watches
  Fails when: when the model names a component from components.yaml, the report does not end with one line from code that suggests updating it, or when it names an unknown one or none, the report has such a line; the builder writes this test
- r25: a suggested update starts nothing, and the diagnostician holds no way to the maintainer
  Fails when: a diagnosis with a suggested update sends any request but those to the model, OpenObserve, Nomad and the diagnosis webhook, or the diagnostician starts with MAINTAINER_TOKEN_FILE set; the builder writes the first test, the second exists
- r26: in the local run of the built images, one alert gives one diagnosis at the made-up Hermes, and the diagnostician's secret does not open the maintainer's route
  Fails when: after one alert as the caller openobserve, the made-up Hermes does not log exactly one diagnosis on the new path, or it accepts a report signed with the diagnostician's secret on /webhooks/cluster-maintainer; the builder writes the class TestLocalAlertGivesOneDiagnosis in local_test.py
- r27: the built images still hold their limits and the rest of the local run still works
  Fails when: a test in images_test.py or local_test.py fails
- r28: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check at the pinned release fails
- r29 (judgment): on the live system a critical test alert gives one alert and, some minutes later, one diagnosis on Telegram, which Hermes's chat history does not hold
  Fails when: the alert or the diagnosis does not arrive or arrives twice, or the diagnosis is in Hermes's history; checked after the deploy, which is not part of this ticket and needs the operator's go-ahead
- r30: every report, of a finished and of a failed diagnosis, names each alert it covers by its name and its filled-in label, in text that code writes from the alerts it received
  Fails when: for one diagnosis of NodeDown for two nodes and a third alert without a label, once finished and once failed, the report lacks an alert's name or does not tell the two nodes apart, the names change or go missing when the model's answer names other alerts or none, or a link or a secret in an alert's text reaches the report; the builder writes this test
