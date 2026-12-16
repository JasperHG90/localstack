---
type: prototype
title: "Bifrost's setup on agentgateway"
description: "A local rebuild, run 2026-12-16, of the lab's Bifrost 2.7.0 setup on agentgateway v1.8.1 with fake model providers, plus its traces in OpenObserve and its logins through a Vault OIDC provider."
tags: [prototype, llm, gateway, agentgateway, bifrost, vault, oidc, openobserve]
generated:
  by: claude-opus/5.5
  at: 2026-12-16T10:16:00Z
stale_after: 2027-06-16T10:16:00Z
sources:
  - resource: "deployments/applications/services/bifrost/config.json"
  - resource: "deployments/applications/services.tf"
  - resource: "deployments/infrastructure/services/alloy.hcl"
  - resource: "deployments/applications/openobserve/gen_ai/tool_calls.sql"
---

# Bifrost's setup on agentgateway

The free build of agentgateway v1.8.1 can do every job the lab gives Bifrost
2.7.0 in this rebuild, with gaps that need work or a habit change. It also
does two things Bifrost keeps for paying customers: people sign in to its UI
through a Vault OIDC provider, and it has guardrails. No real model provider and no lab service took
part, so the rebuild proves the configuration and not the live path.

## Question

Bifrost sells single sign-on and guardrails only in its Enterprise build.
agentgateway ships both in the open-source build. Which parts of the lab's
Bifrost setup would be lost in a move? The proposal this feeds is
[Replace Bifrost with agentgateway](/proposals/replace-bifrost-with-agentgateway.md).

## Method

`./run.sh` starts both gateways on one Docker network, runs every check, writes
`results.txt` and removes the containers. `KEEP=1 ./run.sh` leaves them up. It
needs Docker and Python 3, takes about ten minutes and uses made-up keys.

| File | What it is |
|---|---|
| `config/bifrost.json` | the lab's `config.json` with the provider addresses changed to the fake one |
| `config/agentgateway.yaml` | the same setup for agentgateway, and the start of a real config |
| `config/agentgateway-oidc.yaml` | a smaller config for the Vault sign-in checks |
| `config/alloy.alloy` | the lab's Alloy span rules in front of a local OpenObserve |
| `upstream.py` | the fake providers: it records each call and can fail or stall on request |
| `seed_bifrost.py` | makes the six Terraform virtual keys and four stand-in alias rules |
| `suite.py`, `lib.py` | one call per thing Bifrost does today, sent to both |
| `extras.py`, `recovery.py` | budgets, config reload, the admin port, key failover |
| `guards.py` | built-in guards, and what the metrics say about a dead provider key |
| `openobserve.py` | reads the traces back with the lab's agent mapping and `tool_calls.sql` |
| `oidc_setup.py`, `oidc_flow.py` | a dev Vault 2.0.3 with two people, and their sign-ins |

A 0.6B Qwen model answers under each Ollama model's name. Gemini, Jev, clef
and embark replies are canned. The four Claude alias rules are guesses, because
the real ones were made by hand in Bifrost's UI.

## Results

### What works the same

Both gateways gave the same outcome for: the four key headers, the model
allowlists (refusals tried on two of the six Terraform keys), chat and
streaming, the Responses API, Claude's `/anthropic` path, embeddings, rerank
with strings and with objects, decisions on clef and Jev, and two retries on a
503. The Complexity Router picked the same model for each tier, only for the
`router` key, and kept the requested model when the classifier took longer than
3 s.

agentgateway did two things Bifrost does not: it passed `input_type` on to
embark, and it answered Claude's `count_tokens` for an Ollama model.

### What differs

- **Two keys for one provider.** agentgateway needs both Ollama keys as
  separate models behind one failover name. When one key returned 429 or 401,
  every call still got a 200. The failed key got calls again about 30 s later.
  The split follows measured speed, not weights: in five bursts of
  40 calls the second key got between 9 and 22.
- **No model discovery.** Each Ollama model is listed by hand. Bifrost reads
  the list from the provider.
- **One timeout for all models**, where Bifrost has 60 s for embark and
  `local` and 120 s for Ollama. It counts per attempt: a 2 s limit with two
  retries took 7 s.
- **No metric for a dead key.** With one Ollama key failing, no series named
  either key's entry. Retries and final status codes are counted per model.
- **Unknown models** get a 404 instead of a 403.
- **`/v1/models` lists more than works.** For `gemini/*` it shows a built-in
  list, so Hermes's key saw 57 models where Bifrost showed 9.
- **Stored responses** (`GET` and `DELETE` on `/v1/responses/{id}`) get a 400.
  Bifrost's `GET` failed here too, so the setup may be at fault.
- **No `extra_fields` in replies**, which `scripts/bifrost_smoke.py` reads.

### What agentgateway adds

- **Budgets per key**: a 60-token budget blocked with a 429 once spent. A key
  can be stored as a SHA-256 hash.
- **Reload without restart**: replacing the file added a key, and removing it
  revoked the key. A broken file left the old config serving.
- **Sign-in through Vault**: alice, in `operators`, reached the UI by the code
  flow with PKCE. Bob, who is not, got a 403. Both could call models with their
  Vault ID token. A forged token got a 401. The gateway refused
  to start until `OIDC_COOKIE_SECRET` was set, which `run.sh` now does.
- **Guards**: the built-in card-number rule refused a prompt, or masked the
  number before the provider saw it, streamed or not.

### Traces

Spans went through Alloy into OpenObserve. The lab's agent mapping named the
agents, sessions grouped by the same two headers, and `tool_calls.sql`, run by
hand, returned one correct row per tool call. That takes about ten lines of
expression in the config to reshape messages. OpenObserve had no price for
`gpt-oss:120b` or `embedding`.

### Four security traps

- **An overlapping wildcard skips a model's rule.** Bob was refused
  `ollama/big` only because the `ollama/*` entry excludes that name. On
  `trap/big`, where the wildcard does not, the same rule let him in.
- **Guards skip streamed replies by default.** A reply that `reject` blocked
  went through untouched when streamed. `streaming: Enabled` fixed that for
  `reject`. `mask` left a streamed reply unmasked even then.
- **A refused reply looks like a failed key.** A guard answers 403 by default,
  which this config also treats as a provider error. One refused reply made
  three provider calls, and took its key out of use: 30 calls sent one to that
  key and 30 to the other. With the guard's status set to 400, neither
  happened.
- **The admin port has no login.** Anything that shares the gateway's network
  can read its config on `127.0.0.1:15000`, virtual key names included. Provider
  keys that came from environment variables did not show. With
  `storage.mode: readOnly` a write got a 403. `adminAddr: "off"`
  closed the port, and the Vault sign-in still worked.

### Memory

| | After start | After the suite |
|---|---|---|
| Bifrost | 337 MiB | 255 MiB |
| agentgateway | 14 MiB | 48 MiB |

### What this does not show

- Real providers, TLS, HAProxy or the lab's own Vault.
- Claude Code signing in with a Vault token, or a real Claude Code session.
- How the real clef grades the classifier prompt, which was written here.
- The two agentgateway configs as one: sign-in ran without a database, and the
  full model list ran with one and without sign-in.
- A webhook guard, MCP and A2A.
- Tool use side by side: the tiny model calls a tool only some of the time, on
  either gateway.
- The tool-call query running as OpenObserve's pipeline, or long histories.

## Conclusion

Nothing found here blocks a move. Three things need building: a hand-kept
model list, a probe for a dead provider key, and new dashboard queries. The
four traps need settings and a test before the gateway goes live.
