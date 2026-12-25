---
type: eval
title: 'Eval: openobserve-ci-ingest'
description: 'Definition of done for openobserve-ci-ingest: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-13T06:22:31+00:00'
slug: openobserve-ci-ingest
signoff:
  signer: delegated:jasperginn@gmail.com/ci-ingest-driver
  hash: e2bd7e99b2f19ebeac818a7a745f2a954d3ec847a49df0b8223a9bf720b2b782
  at: '2026-12-13T06:22:31+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: each vault_ci_callers entry with bifrost_agent = true gets a jwt-github role whose token_policies add ci-bifrost-<caller>, a policy that grants read on exactly <secret_mount>/data/default/ci/<caller>/bifrost and nothing else; an entry without the flag gets no such policy; localstack-claude is an any_ref, bifrost_agent caller for JasperHG90/localstack's claude-ollama.yaml in Environment lab
  Fails when: a bifrost_agent caller's role lacks its own policy, a policy grants a path other than its caller's own, a caller without the flag carries a bifrost policy, or the localstack-claude entry is missing or differs
- r2: O1: the applications root's ci_bifrost_agents names exactly the infrastructure root's bifrost_agent callers; for each, bifrost_virtual_key.ci_agent is named after the caller and allows only named ollama models (never "*", alphabetical), and vault_kv_secret_v2.ci_bifrost_key writes its value as API_KEY to default/ci/<caller>/bifrost
  Fails when: the two roots name different callers, a key name differs from its caller, a key allows "*" or an unsorted list, or the KV path or field differs
- r3: O2: the bifrost-agent action's step, run against a fake Vault, reads the caller's key with VAULT_TOKEN, masks it, and writes to GITHUB_ENV ANTHROPIC_BASE_URL (Bifrost's /anthropic), ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN, BIFROST_API_KEY, ANTHROPIC_DEFAULT_HAIKU_MODEL and ANTHROPIC_SMALL_FAST_MODEL (its model input), BIFROST_SESSION_ID (default github-<run_id>-<run_attempt>) and ANTHROPIC_CUSTOM_HEADERS with the x-bf-dim-traceloop.association.properties.session_id line, keeping other header lines already set and replacing an older session line
  Fails when: any of those variables is missing or wrong, the key is not masked or appears in stdout, an existing custom header line is lost, two session lines remain, or the step exits 0 without VAULT_TOKEN or when Vault refuses
- r4: O3: .github/workflows/claude-ollama.yaml has no pull_request or pull_request_target trigger, runs its job in Environment lab with id-token: write and a timeout, calls lab-auth with vault-role localstack-claude and then bifrost-agent before anthropics/claude-code-action, passes no anthropic_api_key input, sets classify_inline_comments false and CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC, names its models with the ollama/ prefix (default and --model ollama/deepseek-v4.1-flash), and names no OLLAMA_API_KEY secret or ollama.com base URL
  Fails when: any of those conditions does not hold
- r5: O4: docs/how-to/trace-an-ai-agent-in-a-github-workflow.md follows the how-to skeleton, the docs indexes match their folders, and the knowledge bundle checks clean
  Fails when: the skeleton or docs index tests fail, or kmctl check reports an error
- r6 (judgment): Targeted terraform plans on both roots, read before applying, list only the resources this ticket adds or changes (the localstack-claude jwt-github role and its ci-bifrost policy; the ci_agent virtual key and its KV secret), and apply cleanly
  Fails when: a plan lists a resource outside this ticket, or an apply errors
- r7 (judgment): Live: claude-ollama.yaml, started with workflow_dispatch on the pushed ticket branch (or, only if pushing is refused, a script setting the same env running claude -p), succeeds through Bifrost; OpenObserve then holds chat spans with gen_ai_agent_name localstack-claude and gen_ai_conversation_id equal to github-<run_id>-<run_attempt>, reported as counts only
  Fails when: the run fails, or the count of such spans is 0, or span content is printed
