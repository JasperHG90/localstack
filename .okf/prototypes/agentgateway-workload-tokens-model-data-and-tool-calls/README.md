---
type: prototype
title: "Agentgateway workload tokens, model data and tool calls"
description: "Local test of three things the Bifrost migration needs: Vault identity tokens beside virtual keys, model data from a file, and tool calls read by OpenObserve's own pipeline."
tags: [prototype]
generated:
  by: claude-opus/5.5
  at: 2026-12-16T12:43:46Z
sources:
  - resource: "deployments/applications/openobserve/gen_ai/tool_calls.sql"
  - resource: "deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json"
  - resource: "deployments/infrastructure/oidc.tf"
---

# Agentgateway workload tokens, model data and tool calls

## Question

The plan to
[replace Bifrost with agentgateway](/proposals/replace-bifrost-with-agentgateway.md)
moves callers from keys to Vault tokens. Can the gateway take both, can it be
told about models, and does the lab's tool-call pipeline read its traces?

Yes to all three, on a laptop with made-up callers and a canned model
provider. A second, live check then passed against Ollama Cloud and Gemini.

## Method

`./run.sh` starts agentgateway 1.8.1, Vault 2.0.3 and the OpenObserve image
the lab pins, runs each check, writes `results.txt` and removes it all.

| File | What it checks |
|---|---|
| `models.py` | what `/v1/models` says, from `config/models.json` |
| `tools.py` | 13 tool-call histories, read back by the lab's own pipeline files |
| `claude_code.py` | the real Claude Code, signed in with a Vault token |
| `deadkey.py` | whether a metric shows which of two provider keys fails |
| `tokens.py` | tokens, keys, refusals, the sidecar, key rotation, Vault away |
| `config/gateway.yaml`, `config/sidecar.yaml` | the two agentgateway configs |
| `run_fetch.sh`, `fetch_models.py` | model data fetched from Ollama Cloud, results in `results-fetch.txt` |
| `live/run.sh`, `live/check.py` | small real calls, results in `live/results.txt` |
| `vault_setup.py`, `upstream.py`, `lib.py` | Vault roles, the canned provider, helpers |

The pipeline ran with one change: a delay of 1 minute where the lab has 10.

## Results

### Model data

`config.modelCatalog` takes a JSON file of limits, modalities, abilities and
prices per model. `/v1/models` returned them, and an edit showed within 2 s
with no restart. A broken file left the last good one in use.

A model served by two keys shows its data only when each key's entry sets
`params.model`. With the name set by a `transformation`, it showed none (seen
while building). The list shows every model to every token caller, including
those the caller may not use.

A small service can write that file. Ollama Cloud gives each model's context
size and abilities without a key, and agentgateway ships Gemini's data. The
gateway served both. embark and the local models need a few lines by hand.

### Tool calls

Eleven of the 13 histories gave the expected rows, with the right arguments,
results, agent and parent span. They include parallel calls, streams and a
3 MB history, which needs `maxBufferSize` raised. Claude Code's silent and
loud commands both came through under its own session id. Two did not:

- **The Responses API** gives no row, because the trace expression reads
  `messages` and that API sends `input`.
- **A Claude tool result with no `content`** gets a 400 when the gateway
  translates it to the OpenAI format. It passes when the model's entry lists
  the `messages` format. Claude Code always sent some content here.

### Tokens beside keys

- Both work on the same header, with both checks on `permissive` and a rule
  that refuses a call neither accepted. Made-up keys, edited tokens, another
  audience and unlisted callers all got 403.
- The model list per caller is a rule in the gateway's config.
- An expired token worked 10 s past its 5 s life and not a minute later.
- **A sidecar** covers callers that can only hold a fixed key. It is a second
  agentgateway of 13 to 16 MiB that reads the token from a file on each
  change, drops the caller's own credential and passes streams through.
- After one Vault key rotation, new tokens worked at once. After two within
  seconds they got 403, because the gateway keeps Vault's public keys for 15
  minutes. The lab rotates weekly.
- **A gateway that starts while Vault is away answers nobody**, keys included,
  until Vault is back. One already running carried on.

### A dead provider key

Each key's entry can stamp a response header, and a metric label can read it.
Both keys showed while healthy. With one failing, only the other's count rose.
The failed calls are not counted, so an alert has to compare the two.

### Real providers

`live/run.sh` pipes two keys from Vault into an in-memory volume the gateway
mounts. Through it, Ollama Cloud and Gemini answered chat, tool calls with
their results, and an image. Ollama also answered streams, the Responses API,
Claude's format, and `clef:27b` on both decision routes. Claude Code ran a
command and reported its output. embark was not tried, because its firewall
admits cluster nodes only.

## Conclusion

Build with tokens for every caller and keys as the second way in. Give each
model entry `params.model`, the `messages` format and a key label. embark's
embeddings and rerank still need a check from radxa before OpenViking moves.
