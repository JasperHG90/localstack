---
type: eval
title: 'Eval: lab-agents-apm-bundle'
description: 'Definition of done for lab-agents-apm-bundle: 13 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:52:41+00:00'
slug: lab-agents-apm-bundle
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 0ff18b0083c24ebb73c56d13733e59dea58002570112af1544c65d064617d1da
  at: '2026-12-31T09:52:41+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: One project-scope `apm install` of packages/lab-agents puts the ask-agent skill, script included, where Claude Code and where opencode read skills.
  Fails when: after an install from the local path into a git repository under tmp_path, with justfile's pinned apm-cli and CLAUDE_CONFIG_DIR set under tmp_path, SKILL.md or ask_agent.py is missing from .claude/skills/ask-agent/ for target claude or from .agents/skills/ask-agent/ for target opencode, or differs from the package's copy. The builder writes this test, parametrized over the two targets.
- r2: A message to hermes, cluster-maintainer or cluster-diagnostician reaches that agent word for word, and its reply is printed.
  Fails when: for any of the three names, the fake gateway does not get exactly one SendMessage on the path /a2a/<name> with `Authorization: Bearer gateway-token` and `A2A-Version: 1.0`, the text part differs from standard input (quotes, backticks, $HOME and a newline included), or stdout is not JSON holding the contextId, state and reply the gateway returned. The builder writes this test, parametrized over the three names.
- r3: `--context` continues a conversation.
  Fails when: two calls with `--context ctx-1` do not both send contextId ctx-1, or they send the same messageId. The builder carries this test over from test_ask_hermes_skill.py.
- r4: A completed task with no reply is an error that names the agent asked.
  Fails when: the gateway answers TASK_STATE_COMPLETED with no artifact and the script exits 0, or stderr lacks `returned no reply`, or stderr names Hermes when cluster-maintainer was asked. The builder writes this test.
- r5: A task the agent gave up on is an error, and its text is still shown.
  Fails when: the gateway answers HTTP 200 with TASK_STATE_FAILED and the status message `[agent did not reply in time]`, and the script exits 0 or that text is not the `reply` on stdout. The builder carries this test over.
- r6: When the reply is lost, the error names the conversation, so the agent can ask later instead of sending the message again.
  Fails when: the gateway drops the connection after reading the message and the script exits 0, prints a Traceback, or leaves the contextId it sent out of stderr. The builder carries this test over.
- r7: A refused call shows its HTTP status and never the token.
  Fails when: the gateway answers 403 and the script exits 0, stderr lacks `HTTP 403`, or `gateway-token` appears in stdout or stderr. The builder carries this test over.
- r8: Without a login, nothing is sent.
  Fails when: `localstack token vault` exits 1 with `permission denied` and the script exits 0, hides that text, or the gateway gets a call. The builder carries this test over.
- r9: This repository installs the package from its local path, at the content it holds now.
  Fails when: apm.yml does not list ./packages/lab-agents under dependencies.apm, or apm.lock.yaml has no entry with that local_path, or the lock's deployed_file_hashes for .claude/skills/ask-agent/SKILL.md or ask_agent.py differ from the sha256 of the package's file. The builder writes this test.
- r10: The ask-hermes skill is gone, and nothing still points to it.
  Fails when: .claude/skills/ask-hermes/SKILL.md or ask_hermes.py exists, or a tracked file outside .loop/, other than the test itself, contains `ask-hermes` or `ask_hermes`. The builder writes this test.
- r11: The how-to shows how to install the package from GitHub for each harness.
  Fails when: docs/how-to/ask-the-lab-agents-from-a-coding-agent.md is missing, or its fenced `apm install` commands that name JasperHG90/localstack/packages/lab-agents do not cover both the target claude and the target opencode. The builder writes this test.
- r12 (judgment): SKILL.md tells the agent to ask the operator before it starts a check or an update, or makes Hermes send, post, delete or schedule something.
  Fails when: SKILL.md leaves out any of those six actions, or words the rule so that the agent may act first and tell the operator later.
- r13 (judgment): SKILL.md says that `check` and `update` answer `Started.` at once and that the report comes later on Telegram.
  Fails when: SKILL.md does not say so, or tells the agent to wait or poll for the report in the A2A reply.
