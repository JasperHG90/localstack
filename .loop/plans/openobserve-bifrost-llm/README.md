---
type: plan
title: 'Plan: openobserve-bifrost-llm'
description: Run OpenObserve Enterprise's o2-ai agent with Bifrost as its LLM gateway and deepseek-v4.1-flash as its model, its secrets rendered from Vault through workload identity.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:30:26+00:00'
slug: openobserve-bifrost-llm
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-bifrost-llm

Relayed from: none

## Intent

OpenObserve Enterprise v1.2.0 (`deployments/applications/services/openobserve.hcl`)
has AI features (the assistant and AutoInvestigate, the "SRE agent"), but they
are off. OpenObserve does not call an LLM itself. The AI runs in a separate,
closed-source agent container, `ghcr.io/openobserve/o2-ai`, which OpenObserve
reaches at `O2_AGENT_URL` once `O2_AI_ENABLED=true`. Without an agent,
OpenObserve reports AI as off. This ticket runs that agent and points it at
Bifrost, the cluster's LLM gateway, with `deepseek-v4.1-flash` as its model.

### Where it runs

The agent is its own Nomad job, `openobserve-agent`, in
`new:deployments/applications/services/openobserve-agent.hcl`, registered as
`nomad_job.openobserve_agent` in `deployments/applications/services.tf` and
held to jetson-orin-nano by a hostname constraint. It cannot sit beside
OpenObserve: orangepi4a has 40 MB of unallocated Nomad memory and the agent
peaks near 900 MiB (spike:openobserve-bifrost-llm/6). Live Prometheus on
2026-12-11 gave firebat 9115 MB of free memory but 0 MHz of unallocated CPU,
so Nomad cannot place even a small CPU reservation there
(spike:openobserve-bifrost-llm/8, spike:openobserve-bifrost-llm/9).
jetson-orin-nano had 1155 MB and 5368 MHz unallocated, then 1027 MB and
5268 MHz once `otel-postgres` (ticket openobserve-databases-metrics) landed
there at 128 MB during this ticket's build (spike /9).
Memory oversubscription is off on this cluster (`.okf/nodes/jetson-orin-nano.md`,
measured with embark), so `memory` is the hard cgroup limit and `memory_max`
grants nothing: the reservation itself has to cover the peak. The task sets
`memory = 990` and `cpu = 1000`, with no `memory_max`. Under a hard 990 MiB
cap with the env below, the agent peaked at 894 MiB anon through startup, one
question and one AutoInvestigate run, with no OOM kill (spike /9); under
1100 MiB it peaked at 920 (spike /8), so its runtime sizes itself to the cap.
990 leaves 37 MB unallocated on the node, enough for the 32 MB
openobserve-watcher batch job that also runs there. The margin under the cap
is thin (96 MiB with a fake gateway), so an OOM kill is the first thing to
check if the agent restarts. The image is 3.1 GiB unpacked; jetson has 272 GB
free on `/`.

A separate job, not a second group in the `openobserve` job, so an agent that
fails to place or start never holds up OpenObserve's own deployment
(`nomad_job.openobserve` waits for health with `detach = false`). It is a
separate job ID, so it gets its own Vault prefix (below).

The agent runs with the Podman driver and `network_mode = "host"`, like every
other job on the node. Inside the image it listens on `O2_AI_PORT` (the image
default is 8000, which embark holds on this node), so the job declares a
static port 8004 and sets `O2_AI_PORT=8004`. Its managed opencode process
listens on `127.0.0.1:4096`, which nothing else on the node uses. A Nomad
service `openobserve-agent` carries an HTTP check on `/health`. Its image is
pinned by digest alone, the v1.2.0 multi-arch index
`sha256:7b88425132b35aaf495550233a13e183c96b5d9fb1d1466ca0fd0c2c77ea04a5`,
whose linux/arm64 entry is `sha256:9e39b642...` (spike /6); it pulls
anonymously.

### What crosses the LAN

OpenObserve, on orangepi4a, sets `O2_AI_ENABLED=true` and
`O2_AGENT_URL=http://192.168.2.46:8004`. The agent sets
`O2_TOOL_API_URL=http://192.168.2.29:5080/api/default/mcp`. Both addresses are
literals in the `templatefile` call, as `openobserve-watcher` already names
`192.168.2.29`. The agent reaches Bifrost at `http://192.168.2.50:8080`, the
`bifrost_host` literal already in `services.tf`.

Firewall, following the `local.firewall_rules` pattern in `services.tf`: a new
`openobserve_agent` entry on `192.168.2.46` admits `192.168.2.29` (OpenObserve)
and `192.168.2.46` (the node's own Consul agent running the health check) to
port 8004, and no one else. The other directions need no new rule: the
`openobserve` entry already admits `192.168.2.46` to 5080, and the `bifrost`
entry admits `192.168.0.0/16` to 8080.

### How the two sides authenticate

Spike /2 inspected agent v0.80.1, which has no `O2_INTERNAL_API_SECRET`. The
pinned v1.2.0 does: the image's src/config/settings.py defines `internal_api_secret`
(alias `O2_INTERNAL_API_SECRET`). When it is set, the background RCA agent
(`sre-rca`, which skips per-user auth), the `/internal/toolset/*/exec`
endpoint and the chat-persistence routes require header `X-O2-Internal-Secret`
to match, and OpenObserve sends that header from `O2_AI_INTERNAL_SECRET`. With
it set, the agent answered 401 to an `sre-rca` call carrying no secret or a
wrong one, and ran the one OpenObserve sent (spike /8). The agent also sets
`O2_REQUIRE_INTERNAL_SECRET=true`, which makes it refuse to start without the
secret, because port 8004 is reachable off the node.

A user's chat turn is authenticated differently: OpenObserve forwards the
user's own `Authorization` header, and the agent checks it against OpenObserve
before running (`O2_VALIDATE_USER_TOKEN`, on by default; left on). The agent
then calls OpenObserve's MCP endpoint with that caller's credential, or for
AutoInvestigate with the "SRE Agent (System)" service account's token, which
OpenObserve hands only to `O2_AGENT_URL`.

### Gateway mode

`O2_AI_GATEWAY_ENABLED=true`, `O2_AI_GATEWAY_URL=http://192.168.2.50:8080`
(the bare base URL; the agent appends `/v1`), `O2_AI_MODEL=ollama/deepseek-v4.1-flash`,
`O2_AI_PROVIDER` unset. In v1.2.0 the agent hands chat to a managed opencode
process with a custom OpenAI-compatible provider (the image's src/opencode/gateway.py).
It POSTs `/v1/chat/completions` with `Authorization: Bearer <O2_AI_API_KEY>`
and body `model` equal to `O2_AI_MODEL` (spike /8, matching spike /2 on
v0.80.1). Bifrost accepts that bearer as a virtual key and routes
`ollama/deepseek-v4.1-flash` (spike /2), and the model makes valid tool calls
and answers from their results through live Bifrost (spikes /1, /3, /4).

### Settings that keep traffic on the gateway

- `O2_TITLE_GENERATION_ENABLED=false`. In v0.80.1, title generation called
  `api.anthropic.com` with the Bifrost key (spike /2). In v1.2.0 the title is
  built from the user's first message without a model call, but turning it off
  costs only the chat title and removes the question.
- `OPENCODE_DISABLE_AUTOCOMPACT=1`. In v0.80.1, history compaction called
  LiteLLM without the gateway (spike /2). v1.2.0 has no such path: opencode
  compacts through its configured provider, and `O2_AI_MAX_CONTEXT_TOKENS` is
  read by no code in v1.2.0, so it is not set. Turning compaction off means a
  very long chat ends at the model's context limit instead of being
  summarised, which the operator accepts for this use.
- `OPENCODE_DISABLE_MODELS_FETCH=1` and `OPENCODE_DISABLE_LSP_DOWNLOAD=1`.
  Without the first, opencode fetched its model catalog from
  `models.opencode.ai` at start (spike /8).
- `O2_DOCS_URL=""`, which turns the `fetch_openobserve_docs` tool off. It
  fetched `openobserve.ai` pages during a question in spike /7.
- `LITELLM_LOCAL_MODEL_COST_MAP=True`, so LiteLLM reads its bundled cost map
  instead of `raw.githubusercontent.com` (spike /7).
- `O2_OPENCODE_BASH_SANDBOX=false`. bash is then denied to the model and the
  opencode-sandbox plugin is a no-op, so the agent needs no bubblewrap and
  runs under the runtime's default seccomp profile. With the sandbox on, it
  needed `seccomp=unconfined` (spike /6). Questions about logs, traces and
  metrics go through OpenObserve's MCP tools, which do not use bash. The job
  sets no `security_opt`.
- `O2_OPENCODE_GUARD_BANNER_TIMEOUT=300`. The agent refuses to start unless
  opencode reports its guard plugins within this time; at the 90 s default one
  start on a fast arm64 host timed out while npm was slow (spike /8), and
  jetson is slower.

### Egress the agent keeps

With those settings, the agent reached Bifrost, OpenObserve, loopback and
`registry.npmjs.org` and nothing else through startup, a question and an
AutoInvestigate run (spike /8). opencode installs the gateway provider's SDK
(`@ai-sdk/openai-compatible`) and its plugins from npm on every start, because
the image does not ship them and the container's disk is fresh each start.
That cannot be turned off by config: with the npm registry pointed at a dead
port the agent started, but every chat turn failed before reaching the gateway
(spike /8). So the plan records it instead of blocking it: each start of the
agent downloads unpinned npm packages and runs them inside the agent, and a
start fails while npm is unreachable. The component page says so.

### Secrets

The secrets follow the pattern Hermes and OpenViking use. Terraform mints a
`bifrost_virtual_key.openobserve` next to the other keys in
`deployments/applications/services.tf`, limited to the ollama provider and
`deepseek-v4.1-flash` (named, not `*`, as `kmctl_ci` does, so a leaked copy
reaches one model), and a `random_password.openobserve_agent_secret` in
`deployments/applications/secrets.tf`. The nomad-workloads policy lets a job
read only `secret/data/default/<job_id>/*`, so `secrets.tf` writes the shared
secret twice, the copy-under-the-consumer shape of `bifrost_hermes_key`:
`default/openobserve/agent` (key `secret`) for OpenObserve, and
`default/openobserve-agent/agent` (keys `API_KEY`, the Bifrost key, and
`INTERNAL_SECRET`) for the agent. Both tasks have `vault {}`, so they log in
with their Nomad workload identity, and render the values with `template`
blocks into env files under `secrets/`, the way OpenObserve's root user is
rendered. No secret appears in the jobspec, a Nomad variable, or Terraform
output. No inline JSON or YAML is added to Terraform (ADR 0042,
`.claude/rules/terraform-file-layout.md`), and no `.tf` file is added.

### The SRE agent account and data leaving the cluster

OpenObserve creates an "SRE Agent (System)" service account in each org
(`o2-sre-agent.org-<id>@openobserve.internal`, role `SreAgent`, custom role
`o2-sre-readonly`). It cannot be deleted. The agent uses its token to call
back into OpenObserve's MCP endpoint to read logs, traces and metrics. The
ticket records this in `.okf/components/openobserve.md`, with the agent's
host, port, firewall rule, memory and settings, and adds the job to
`.okf/nodes/jetson-orin-nano.md`. Bifrost forwards prompts to Ollama Cloud,
where `deepseek-v4.1-flash` runs, so prompt content (log lines the agent read)
leaves the cluster to that provider, as every other Bifrost call does.
OpenObserve's own telemetry to `e1.zinclabs.dev` is out of scope and stays on
(ADR 0045). The operator accepted R3 and R4 to be checked at the live apply:
the apply records whether AI turns on without a license and which hosts the
agent reaches, in the component page.

The outcome that shows it worked: asking the OpenObserve AI assistant about a
log stream returns an answer, and Bifrost logs that call as
`ollama/deepseek-v4.1-flash` on the `openobserve` virtual key.

## Problems

- P1: OpenObserve Enterprise's AI features are off because no o2-ai agent runs and no LLM is configured for one
- P2: Nothing records what the SRE agent service account can read or where the agent sends data, so turning AI on could send cluster data to a vendor without anyone knowing

## Goals

- G1: The operator can use OpenObserve's AI assistant, answered by deepseek-v4.1-flash through Bifrost, with every secret reaching the jobs only from Vault through workload identity
- G2: The operator knows what the SRE agent account can read and where the agent sends data

## Outcomes

### O1: Terraform mints an openobserve Bifrost virtual key for deepseek-v4.1-flash and a shared secret, and writes them to Vault under each job's prefix
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `cli/tests/test_bifrost_virtual_keys.py`, `cli/tests/test_openobserve.py`
- checked by: a test in `cli/tests/test_bifrost_virtual_keys.py` that the key names only ollama and `deepseek-v4.1-flash`; a test in `cli/tests/test_openobserve.py` that the secret is written under `default/openobserve/` and the key and secret under `default/openobserve-agent/`; `terraform plan` for these resources shows only the virtual key, the password and the two KV writes as adds
- seen by: nobody

### O2: An openobserve-agent job on jetson-orin-nano answers OpenObserve's AI assistant through Bifrost with deepseek-v4.1-flash
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:deployments/applications/services/openobserve-agent.hcl`, `deployments/applications/services/openobserve.hcl`, `deployments/applications/services.tf`, `cli/tests/test_openobserve.py`
- checked by: tests in `cli/tests/test_openobserve.py` that the agent image is the index digest alone, the job is held to jetson-orin-nano with `memory = 990`, `cpu = 1000`, no `memory_max` and no `security_opt`, the env holds the gateway and traffic settings above with `O2_AI_PROVIDER` unset, OpenObserve's `O2_AGENT_URL` and the agent's `O2_TOOL_API_URL` name the LAN addresses, the firewall entry admits only `.29` and `.46` to 8004, and the key and secret come only from Vault templates and appear nowhere as literals; a live assistant question that Bifrost logs on the `openobserve` key as `ollama/deepseek-v4.1-flash`
- seen by: operator

### O3: The SRE agent account, the agent's placement and its egress are recorded
- kind: support
- goal: G2
- fixes: P2
- needs: O2
- touches: `.okf/components/openobserve.md`, `.okf/nodes/jetson-orin-nano.md`
- checked by: the component page names the account, its role, what it reads, the agent's host, port and memory, the settings above and every outbound host the agent reached; the hosts come from a capture of the live agent's DNS queries and connections during an assistant question
- seen by: operator

## Could invalidate this plan

- R1: The `ghcr.io/openobserve/o2-ai` image may have no arm64 build, may not pull without credentials, or may need more memory than orangepi4a has left beside OpenObserve's 1536 MB. Any of these moves the agent to another node or ends the plan. Waiting on a spike.
- R2: Gateway mode may not work against Bifrost: the path the agent POSTs, whether Bifrost accepts `O2_AI_API_KEY` as a virtual key, and whether the model it routes comes from the body. Settled: the agent POSTs `{O2_AI_GATEWAY_URL}/v1/chat/completions` with the key as a bearer token and `model` = `O2_AI_MODEL` in the body, and Bifrost 2.7.0 with enforced auth routed it as ollama / deepseek-v4.1-flash on a virtual key limited to that model (spike:openobserve-bifrost-llm/2, v0.80.1). The pinned v1.2.0 sends the same path, bearer and body model `ollama/deepseek-v4.1-flash` (spike:openobserve-bifrost-llm/8).
- R3: OpenObserve v1.2.0 may refuse to turn AI on without a license key, which we run without (ADR 0045), or the current o2-ai image may not speak to v1.2.0. Waiting on a spike.
- R4: The closed-source agent may contact hosts other than Bifrost and OpenObserve (telemetry, a license check, a vendor service), which would break G2. Waiting on a spike.
- R5: `deepseek-v4.1-flash` may not handle the tool calls the agent makes through Bifrost. Settled: through live Bifrost it returned valid OpenAI tool calls on two turns (spike:openobserve-bifrost-llm/1, spike:openobserve-bifrost-llm/3) and, given the current time, finished a tool loop with a text answer built from the tool result (spike:openobserve-bifrost-llm/4). Limits: 2 tools, not the agent's full MCP set.
- R6: The agent may need more memory than jetson-orin-nano has left. Settled for startup, a question and an AutoInvestigate run: peak 894 MiB anon under a hard 990 MiB cap with no OOM kill, and live Prometheus showed 1027 MB unallocated there (spike:openobserve-bifrost-llm/9). Not measured: real model replies, which may raise the peak.
