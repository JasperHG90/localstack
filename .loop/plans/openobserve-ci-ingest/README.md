---
type: plan
title: 'Plan: openobserve-ci-ingest'
description: AI agents in GitHub Actions call models through Bifrost with a per-workflow virtual key read from Vault, so their calls show in OpenObserve's LLM and Sessions views under their own agent, one session per run.
slug: openobserve-ci-ingest
depends_on: [mlflow-to-openobserve]
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:49:04+00:00'
---

# openobserve-ci-ingest

Relayed from: none

## Intent

The operator wants AI agents that run in GitHub Actions, such as Claude Code
or kmctl, traced in OpenObserve next to the lab's own agents, and a how-to
that turns it on for a workflow (2026-12-13).

The stub planned an HAProxy route that checks a Vault identity token and adds
OpenObserve's Basic ingest header, because the open-source build took only
one static login. OpenObserve now runs Enterprise v1.2.0
(`deployments/applications/services/openobserve.hcl`), but that is not what
changes the plan. What changes it is how the lab's agents already reach the
LLM views: none of them sends OTLP of its own. Bifrost writes one `chat
<model>` span per call, OpenObserve's agent mapping reads the agent from
`bifrost.virtual_key.name` (`llm-traces-sessions-agents`), and the session
from the `x-bf-dim-traceloop.association.properties.session_id` header that
Bifrost copies onto that span (`llm-spans-identity`). The laptop's Claude
Code shows as agent `jasper-laptop-cc` exactly this way: its own virtual key,
and `scripts/claude_bifrost_session.sh` adding the header through
`ANTHROPIC_CUSTOM_HEADERS`. Tool-call spans are derived from those chat spans
(ADR 0061). So a CI agent that calls its models through Bifrost with its own
key and that header is traced with no ingest path at all: CI never talks to
Alloy or OpenObserve, and no ingest credential exists to broker.

Rejected, in the decision record this ticket writes:

- OTLP from CI to Alloy over the tailnet. Alloy's OTLP receiver has no auth,
  so any `tag:ci` node could write any span, and an agent's own telemetry
  (Claude Code's metrics and events) does not carry the GenAI span shape the
  LLM views read.
- OTLP to OpenObserve with a credential brokered by Vault, the stub's HAProxy
  route. It adds a verifying proxy for spans Bifrost already writes.

The one credential is the Bifrost virtual key. The repo's rule is no
long-lived secret in GitHub. Bifrost cannot mint short-lived keys, so the key
stays in Vault and the job reads it at run time with lab-auth's five-minute
Vault token, the way `ov_sync` callers get their access. kmctl's `kmctl-ci`
key stays in its GitHub secret under ADR 0035 until kmctl's own repository
moves; this ticket changes nothing there.

The change:

1. Infrastructure root: `vault_ci_callers` in
   `deployments/infrastructure/variables.tf` gains `bifrost_agent` (bool,
   default false). For each such caller, `machine_roles.tf` adds a policy
   that reads only `secret/data/default/ci/<caller>/bifrost`, attached to
   that caller's `jwt-github` role. A new entry `localstack-claude` covers
   this repository's `claude-ollama.yaml` with `any_ref = true`, because it
   runs `pull_request_review_comment` events on pull request refs, and a
   dispatch from a branch is how the live check runs before merge. Issue
   events run on the default branch. As with kmctl's caller (ADR 0040),
   anyone who can push a branch to this repository can read the key; it
   reaches one model. The record says so. The keys live under
   `default/ci/`, which the `nomad-workloads` policy would also open to a
   Nomad job named `ci`; none exists, and the record names that too.
2. Applications root: a variable `ci_bifrost_agents` in
   `deployments/applications/variables.tf`, keyed by the same caller name,
   holding the models each may call. `services.tf` gets one
   `bifrost_virtual_key.ci_agent` per entry, named after the caller so the
   agent in OpenObserve is the caller's name, with named Ollama models and
   never `"*"`. `localstack-claude` gets `glm-5.1`, the workflow's default
   model, which the workflow names ollama/glm-5.1 because Bifrost picks the
   provider from that prefix; it which is in Bifrost's catalog and answers text
   (`.okf/practices/openviking-vision-models.md`, and the comment on
   `bifrost_virtual_key.openviking`); Bifrost refuses a model its catalog
   lacks whatever a key allows. `secrets.tf` writes its value to
   `default/ci/<caller>/bifrost` as `API_KEY`. A test asserts the two roots
   name the same callers.
3. A composite action, `new:.github/actions/bifrost-agent/action.yml`, run
   after lab-auth. It reads the key with `VAULT_TOKEN`, masks it, and exports
   `ANTHROPIC_BASE_URL` (Bifrost's `/anthropic`), `ANTHROPIC_API_KEY` and
   `ANTHROPIC_AUTH_TOKEN` (claude-code-action refuses to start without the
   first; Bifrost takes the key as a bearer token or `x-api-key`),
   `ANTHROPIC_DEFAULT_HAIKU_MODEL` and `ANTHROPIC_SMALL_FAST_MODEL` set to
   its `model` input, `BIFROST_API_KEY`, `BIFROST_SESSION_ID` (default
   `github-<run_id>-<run_attempt>`) and `ANTHROPIC_CUSTOM_HEADERS` carrying
   the session header, keeping any headers already set. An OpenAI-compatible
   client sends `BIFROST_SESSION_ID` in the same header itself.
4. `.github/workflows/claude-ollama.yaml` moves from Ollama Cloud with the
   `OLLAMA_API_KEY` secret to Bifrost through lab-auth and the new action, in
   the `lab` Environment (no branch policy, checked 2026-12-13). It passes
   no `anthropic_api_key` input and sets `classify_inline_comments: false`,
   because the action sends that input's key to api.anthropic.com to
   classify comments. Its `model` input default becomes ollama/glm-5.1 and
   its description names only the models the key allows, so a dispatch
   cannot pick an Ollama Cloud tag the key refuses. A workflow
   that uses lab-auth may not have a `pull_request` trigger (ADR 0027,
   enforced by `cli/tests/test_lab_auth_action.py`), so the workflow drops
   `pull_request: opened`. A pull request still gets a review from an
   `@claude` comment, which runs on `issue_comment` from the default branch.
   The operator loses the automatic review on open; the report says so.
5. Docs: `new:docs/how-to/trace-an-ai-agent-in-a-github-workflow.md`, the
   action in `docs/reference/github-actions.md`, a draft ADR through kmctl's
   `new` tool, and the Bifrost and OpenObserve component pages.

How anyone can tell it worked: targeted plans add only the new role policy,
key and KV secret. After apply, a real run of the workflow: the ticket's
branch is pushed and `claude-ollama.yaml` is started on it with
`workflow_dispatch` (its file is already on the default branch, and the
`any_ref` role accepts the branch). It runs the action's pinned Claude Code
with the job env merged as GitHub merges it, so model name, CLI version and
env passing are all measured. OpenObserve then shows its chat spans under
agent `localstack-claude` with `gen_ai_conversation_id` equal to
`github-<run_id>-<run_attempt>`, counted, never printed. If pushing a branch
is refused, a script that sets the same env runs `claude -p` once instead,
and the report says the workflow itself was not run.

## Problems

- P1: AI agents in GitHub workflows call models outside Bifrost, so their calls never reach OpenObserve's LLM and Sessions views
- P2: a workflow can get a Bifrost key only from a long-lived GitHub secret
- P3: no guide tells a repository owner how to trace an agent in a workflow

## Goals

- G1: an AI agent in a GitHub workflow shows in OpenObserve under its own agent name, one session per run, with no long-lived secret in GitHub
- G2: a repository owner can turn this on for a workflow by following one how-to

## Outcomes

### O1: a bifrost_agent caller's Vault role reads its own Bifrost virtual key, which the applications root creates and stores in Vault
- kind: support
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/variables.tf`, `deployments/infrastructure/machine_roles.tf`, `deployments/applications/variables.tf`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `cli/tests/test_lab_auth_action.py`, `new:cli/tests/test_ci_bifrost_agents.py`
- checked by: a test that both roots name the same bifrost_agent callers, that each policy reads only its own path and each key names its models; targeted plans that add only these resources
- seen by: calling code

### O2: the bifrost-agent action exports the key and the per-run session header for Claude Code and other clients
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `new:.github/actions/bifrost-agent/action.yml`, `new:.github/actions/bifrost-agent/README.md`, `new:cli/tests/test_bifrost_agent_action.py`, `docs/reference/github-actions.md`
- checked by: a test running the action's script against a fake Vault, asserting the exported variables, the masked key and that existing custom headers are kept
- seen by: calling code

### O3: this repository's Claude Code workflow calls Bifrost and shows in OpenObserve as agent localstack-claude, one session per run
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1, O2
- touches: `.github/workflows/claude-ollama.yaml`, `cli/tests/test_ci_workflow.py`
- checked by: a test on the workflow's lab-auth and bifrost-agent steps and its ollama/ model names; a workflow_dispatch run of the branch whose chat spans count above zero under agent localstack-claude and the run's session id
- seen by: operator

### O4: a how-to and a decision record explain how to trace an agent in a workflow and why it goes through Bifrost
- kind: support
- goal: G2
- fixes: P3
- needs: O2
- touches: `new:docs/how-to/trace-an-ai-agent-in-a-github-workflow.md`, `docs/how-to/README.md`, `.okf/components/bifrost.md`, `.okf/components/openobserve.md`, `.okf/decisions/index.md`, `.okf/summary.md`
- checked by: `cli/tests/test_how_to_skeleton.py`, `kmctl check` and `just pre_commit`
- seen by: operator

## Could invalidate this plan

- R1: Claude Code may make calls the virtual key refuses or that miss the session header: background calls under a Claude model name (a haiku-class model for titles and summaries) that no env var pins to an allowed Ollama model, or `ANTHROPIC_CUSTOM_HEADERS` not sent on every request. Then a run either fails or splits into several sessions. Settled by
  spike:openobserve-ci-ingest/1: Claude Code 2.1.346 in `-p` mode, with and
  without the haiku, sonnet and opus pins, sent every call under
  ollama/glm-5.1 with `Authorization: Bearer` and the session header, and
  made no background call. The action still pins
  `ANTHROPIC_DEFAULT_HAIKU_MODEL` and `ANTHROPIC_SMALL_FAST_MODEL` to the
  workflow's model, and the workflow sets
  `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`, since the CLI also tried to
  reach api.anthropic.com.
- R2: `anthropics/claude-code-action@v1` may not pass `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN` and `ANTHROPIC_CUSTOM_HEADERS` from the job's env to Claude Code, or Bifrost 2.7.0 may not take a virtual key as a bearer token on `/anthropic/v1/messages`. Then the workflow cannot use the key the action exports. Settled by
  spike:openobserve-ci-ingest/2 (source of action `v1` at `bbf0250c` and
  Bifrost tag transports-v2.7.0): Claude Code inherits the job env, nothing
  overrides the three variables, and Bifrost reads an `sk-bf-` key from
  `Authorization: Bearer` or `x-api-key` on `/anthropic/v1/messages`. The
  action also requires `ANTHROPIC_API_KEY`, which the plan now exports.
