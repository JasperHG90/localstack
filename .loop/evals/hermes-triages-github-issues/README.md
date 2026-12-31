---
type: eval
title: 'Eval: hermes-triages-github-issues'
description: 'Definition of done for hermes-triages-github-issues: 20 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:53:29+00:00'
slug: hermes-triages-github-issues
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 206bb4477425f2b68eba53884f4369e9bdeae9e0f92b27af1f4c8070bc462959
  at: '2026-12-31T09:53:29+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Hermes's triage route takes only GitHub-signed `issues` events in which the operator adds the label `Hermes` to an issue.
  Fails when: The new test fails on config.yaml: beside today's two webhook routes, which stay as they are, there is not exactly one new route; its `signature` is not `github`; its `events` is not [issues]; its `filters` are not exactly these four: `action` equals `labeled`, `label.name` equals `Hermes`, `sender.login` equals `JasperHG90`, and `issue.number` exists; or the webhook platform's `rate_limit` is missing or not above 30.
- r2: The triage route has a secret of its own.
  Fails when: The new test fails: the route's `secret` in config.yaml is not written as $$${env:NAME}, with a NAME that no other route uses; its value in Vault does not come from a random resource of at least 32 bytes in secrets.tf that neither report secret uses; or hermes.hcl does not set NAME from that Vault path.
- r3: Hermes does not start without a real value for the triage route's secret.
  Fails when: The new test fails: the start script from hermes.hcl, run with a stand-in for hermes and a real value for the diagnosis secret, reaches `gateway run` while the triage secret's variable is unset, empty or the literal text ${env:NAME}; the refusal does not name the variable on stderr; or the script does not reach `gateway run` when both secrets have a real value.
- r4: A triage run starts without any text a stranger wrote, and with toolsets that the route names.
  Fails when: The new test fails on the triage route in config.yaml: its `prompt` has a placeholder other than {repository.full_name} and {issue.number}; it has no non-empty list `toolsets`; that list names terminal, file, web, memory, cronjob, delegation, code_execution or mac; or the route sets `deliver_only` or `mirror_to_session` to true.
- r5: agentgateway passes the triage webhook on at one exact path, for POST only.
  Fails when: The new test fails on the rendered gateway.yaml: the matches of the routes to Hermes's webhook port are not exactly the two report paths of today and /webhooks/ followed by the triage route's name in config.yaml, each as an `exact` path; or the triage path's only policy is not the authorization rule request.method == "POST".
- r6: The tailscale role publishes only the triage path to the internet.
  Fails when: The new test fails on the tasks of the tailscale role and configure_tailscale.yml, with their variables filled in: there is not exactly one command that turns on Funnel, or any that turns on `tailscale serve`; that command does not have --bg, --https=8443 and --set-path with the triage route's path; its backend is not http://192.168.2.50:8090 followed by that same path; or it can run in a play for hosts other than `manager`.
- r7: The tailscale role does not turn on Funnel with a tailscale version that one request can hang.
  Fails when: The new test fails, or skips, when it evaluates the role's own version check for the version installed at the moment Funnel would go on: 1.94.2, 1.98.8, 1.100.0, 1.100.1 or an empty version gets through to the Funnel command; 1.98.9, 1.98.10, 1.102.0, 1.106.6 or 1.110.0 does not; or the version is read before a task that can upgrade tailscale and not again after it.
- r8: The job installs the triage plugin, and Hermes loads it.
  Fails when: The new test fails: after the job's config step ran in a folder made for the test, plugins/github_triage has no __init__.py with the text of hermes/github_triage.py, or no plugin.yaml that names github_triage; or the config.yaml it wrote does not list github_triage in plugins.enabled, or lists it in plugins.disabled.
- r9: A triage run can use only the few tools the plugin names, which read GitHub or hand in the draft.
  Fails when: The new test fails on the plugin's pre_tool_call hook. In a webhook session it does not block one of: terminal, execute_code, write_file, cronjob_manage, delegate_task, send_message, ask_diagnostician, mcp__mac__mail_search, mcp__github__add_issue_comment, mcp__github__update_issue, mcp__github__create_issue, mcp__github__push_files, an invented tool name, or tool_call around any of these. Or it blocks mcp__github__get_issue for the event's own issue, or the tool that hands in the draft. Or it blocks terminal in a Telegram chat.
- r10: A triage run cannot read another repository than the one in the signed event.
  Fails when: The new test fails: after an event for one invented repository, the pre_tool_call hook lets an allowed GitHub tool through with another `owner`, with another `repo`, or without one of them; lets through a search tool whose query names another repository or none; or lets any GitHub tool through in a webhook session for which the plugin saw no event.
- r11: The repository and the issue number of a draft come from the signed event, never from the model.
  Fails when: The new test fails: with two triage runs open at once for two issues in two repositories, a draft that is handed in and approved is posted to another issue than its own run's event named; or arguments that name another repository or issue number, added to the call that hands in the draft, change where it is posted.
- r12: The operator gets the whole draft on Telegram as plain text, outside the chat's history.
  Fails when: The new test fails with a made-up Telegram and a comment of the maximum length that holds Markdown, a link and an emoji: the messages, put together, lack a character of the comment, a label, the repository, the issue number or the draft's id; a message goes to another chat than the operator's, has a parse_mode, or is over 4,096 UTF-16 units; or the plugin calls Hermes's send_message_tool or ctx.post_message.
- r13: A draft that the operator could not read in full is refused.
  Fails when: The new test, with one case each for a comment one character over the maximum length, an empty comment and a comment with the invisible character U+202E, fails: the tool does not answer the model with an error that says what is wrong, a message goes to the made-up Telegram, or a draft is kept that the command can approve.
- r14: Nothing is posted to GitHub before the operator approves.
  Fails when: The new test fails: after an event, a handed-in draft, the end of the run and a second load of the plugin on the same data folder, the made-up GitHub got any request other than GET, or the draft was not shown on the made-up Telegram.
- r15: An approval posts exactly the kept comment and labels, once.
  Fails when: The new test fails: after the plugin was loaded again between draft and approval, the operator's approval of the id does not give exactly one comment on the made-up GitHub, equal to the draft's comment to the character, and exactly the draft's labels added to the issue; a label that was already on the issue is removed; or a second approval of the same id, afterwards or at the same moment, posts anything.
- r16: When GitHub refuses part of an approved draft, the operator hears it and the comment is not posted twice.
  Fails when: The new test fails: with a made-up GitHub that accepts one of comment and labels and answers the other with 500, tried both ways round, the command's reply does not say which of the two was not posted; or, after another approval of the same id, the issue has more than one comment.
- r17: A dropped draft is never posted.
  Fails when: The new test fails: after the operator drops the id, or approves it after the drop, the made-up GitHub got any request other than GET, or the reply to that approval does not say that there is no such draft.
- r18: Only the operator, on Telegram, can approve or drop a draft.
  Fails when: The new test fails: the command with a valid id from another Telegram user, from a sender without an id, or with the operator's id on the platform email, a2a or webhook posts to the made-up GitHub, shows text of the draft, or uses the draft up, so that the operator's own approval afterwards does not post it.
- r19: A triage run that ends without a draft tells the operator so.
  Fails when: The new test fails: when Hermes reports the end of a triage run in which no draft was handed in, once completed and once failed, the made-up Telegram does not get exactly one message with the repository and the issue number; that message holds text from the issue or from the model; or such a message is also sent after a run that handed in a draft, or at the end of a Telegram chat turn.
- r20: The pages tell the operator how to decide on a draft and what is now public.
  Fails when: The new test fails: docs/how-to/hand-a-github-issue-to-hermes.md does not give the approve and drop commands as the plugin registers them, does not say to use the command and not a Telegram reply, or does not say to remove the label and add it again when no draft comes; docs/reference/edge-routes.md does not name port 8443 and the triage path as public; or the new decision record on the public path does not say that firebat's tailnet name is in public certificate logs.
