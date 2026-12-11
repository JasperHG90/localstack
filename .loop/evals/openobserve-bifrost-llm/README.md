---
type: eval
title: 'Eval: openobserve-bifrost-llm'
description: 'Definition of done for openobserve-bifrost-llm: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:29:42+00:00'
slug: openobserve-bifrost-llm
signoff:
  signer: delegated:jasperginn@gmail.com/bifrost-llm-driver
  hash: 9931b2d2fb6ba2ab97d240737f6e8ef286c5848574e290a045250ce599391f3c
  at: '2026-12-11T09:29:42+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: services.tf has bifrost_virtual_key "openobserve" named "openobserve" with exactly one provider config, ollama, allowing only deepseek-v4.1-flash, key_ids ["*"], depending on null_resource.bifrost_ready
  Fails when: the key is missing, has another name, a second provider, a wildcard or any other model, or lacks the depends_on
- r2: O1: secrets.tf mints random_password.openobserve_agent_secret and writes it to Vault KV at default/openobserve/agent (key secret) and, with bifrost_virtual_key.openobserve.value as API_KEY, at default/openobserve-agent/agent (key INTERNAL_SECRET); neither value appears in any output
  Fails when: the password or either KV write is missing, a KV write uses another path or key, the agent KV lacks the Bifrost key, or an output exposes either value
- r3: O2: deployments/applications/services/openobserve-agent.hcl is job openobserve-agent held to jetson-orin-nano, podman with host networking, image ghcr.io/openobserve/o2-ai pinned by the v1.2.0 index digest alone, static port 8004 with O2_AI_PORT 8004, an HTTP /health check, an update block whose healthy_deadline is at least 10m, resources cpu 1000 and memory 1100 with no memory_max and no security_opt; its env sets the gateway (enabled, http://192.168.2.50:8080, model ollama/deepseek-v4.1-flash), O2_TOOL_API_URL http://192.168.2.29:5080/api/default/mcp, O2_REQUIRE_INTERNAL_SECRET true, title generation off, bash sandbox off, guard timeout 300, O2_DOCS_URL empty, LITELLM_LOCAL_MODEL_COST_MAP, OPENCODE_DISABLE_AUTOCOMPACT, OPENCODE_DISABLE_MODELS_FETCH and OPENCODE_DISABLE_LSP_DOWNLOAD, and no O2_AI_PROVIDER; services.tf registers it as nomad_job.openobserve_agent
  Fails when: any of those facts differs, O2_AI_PROVIDER is set anywhere in the job, or the job is not registered from that file
- r4: O2: the agent's O2_AI_API_KEY and O2_INTERNAL_API_SECRET and OpenObserve's O2_AI_INTERNAL_SECRET come only from Vault template blocks (env = true, under secrets/) in tasks with vault {}, and appear nowhere in deployments/ as literals or env-block values; OpenObserve's env sets O2_AI_ENABLED true and O2_AGENT_URL http://192.168.2.46:8004
  Fails when: a secret is set in an env block or as a literal, a template lacks env = true or writes outside secrets/, a task lacks vault {}, or OpenObserve's AI env differs
- r5: O2: local.firewall_rules has an openobserve_agent entry on 192.168.2.46 (ssh user localstack) admitting exactly 192.168.2.29 and 192.168.2.46 to tcp port 8004
  Fails when: the entry is missing, on another host, or admits any other source or port
- r6: O2: the observability C4 diagram draws the openobserve_agent job, so every deployed Nomad job still has a box
  Fails when: cli/tests/test_cluster_c4.py fails
- r7 (judgment): O3: .okf/components/openobserve.md names the SRE Agent (System) account, its role and what it reads, the agent job's node, port, memory and settings, how OpenObserve and the agent authenticate, the seccomp choice, and every outbound host the agent reached in spike 8 (Bifrost, OpenObserve, registry.npmjs.org) with Ollama Cloud behind Bifrost; .okf/nodes/jetson-orin-nano.md lists the job and its firewall rule; kmctl check passes
  Fails when: any of those facts is missing or contradicts the jobspec, or kmctl check fails
