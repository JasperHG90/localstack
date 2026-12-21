---
type: component
title: oMLX, the local LLM server
description: "How the lab's local model runs: Qwen4-35B-A3B (4-bit) on oMLX 0.8.6rc1 on an Apple M5 Mac, why each setting was chosen, benchmarks, how to start it at login, the API key and firewall that let only the LLM gateway reach it, and the Prometheus exporter OpenObserve scrapes."
tags: [omlx, llm, local-model, qwen4, agentgateway, mac, prometheus]
status: stable
stale_after: 2027-03-13
generated:
  by: claude-opus/5.5
  at: 2026-12-13
sources:
  - id: agentgateway-providers
    resource: deployments/applications/services/agentgateway/providers.yaml
  - id: prometheus-config
    resource: deployments/infrastructure/services/prometheus/prometheus.yml
  - id: omlx-dashboard
    resource: deployments/applications/openobserve/dashboards/omlx.json
  - id: cluster-health-alerts
    resource: deployments/applications/openobserve/alerts/cluster-health.json
---

# Local Qwen4 35B-A3B server (Apple M5, 32 GB)

Qwen4-35B-A3B (4-bit) served with **oMLX 0.8.6rc1** on `http://192.168.2.14:8080/v1`, used by
Claude Code via agentgateway. Model name: `mlx-community/Qwen4-35B-A3B-4bit`.

- Start by hand: `~/omlx/start-qwen4-server.sh` (Ctrl-C stops it)
- Start at login: `~/omlx/install-autostart.sh` (see the end of this file)
- Settings: `~/.omlx/settings.json` (server) and `~/.omlx/model_settings.json` (model)

## Setup and why

| Choice | Why |
|---|---|
| **Qwen4-35B-A3B, 4-bit, full build with image input** | Best quality of the models tried that still runs fast: a mixture-of-experts model with ~3B active parameters, so generation speed is set by those, not by its 35B total. The full build (not `-4bit-text`) includes the image encoder: +0.9 GB, same text speed. |
| **oMLX instead of mlx_lm.server / mlx-vlm** | One package that does everything needed: the `/v1/responses` API the gateway uses (plus `/v1/messages` and `/v1/chat/completions`), an 8-bit KV cache that keeps Qwen4's sparse attention, a prompt cache that survives Claude Code's mixed traffic, and 2.4x faster prompt processing. The mlx_lm route needed several home-made patches and still lost the cache between turns. |
| **N-gram lookup tables on SSD** (`qwen4_ple_ssd_offload`) | Qwen4 carries ~11 GB of lookup tables, of which each token reads only a few rows. Keeping them on SSD brings the model from 30.6 GB (does not fit) to 18.7 GB, at a cost of a few percent in generation speed. |
| **8-bit KV cache** (`affine8`) | Halves the memory of long conversations. oMLX's kernels keep sparse attention on with it. |
| **Prompt cache in memory + SSD** (`~/.omlx/cache`) | Claude Code resends a ~25-30k-token prompt every turn and interleaves its own background prompts; with the cache only the new part is processed. Also survives restarts. |
| **DFlash speculative decoding** (drafter `RadixArk/Qwen4-35B-A3B-Dflash2`, 0.8 GB) | A small draft model guesses a few tokens ahead and Qwen4 checks them in one pass. Same output, +23-43% speed on code; small loss on prose. Claude Code output is mostly code and tool calls. Needs 0.8.6rc1 (0.8.5 ignores it). |
| **Release candidate 0.8.6rc1** (in `~/omlx-rc`) | Only version with DFlash for Qwen4; also ~10% faster without it. Stable 0.8.5 stays installed in `~/omlx` as a fallback. |
| **Thinking off by default** | Faster replies; a request turns it on with `"reasoning": {"effort": "low" \| "medium" \| "high"}`. |
| **At most 2 parallel requests, chunked prefill** | Two large prompts at once can exceed memory; this keeps them from being aborted. |
| **Memory guard `aggressive`** | oMLX keeps 1.5-4 GB for macOS instead of 3-8 GB. With the default, long new prompts on the full build were processed in small pieces (40k tokens: 99 s instead of 32 s). Fine on a Mac dedicated to the LLM. |
| **Only Qwen4 is served** | `~/.omlx/models` holds just a link to it and the Hugging Face cache scan is off, so clients can't trigger loading other models. |
| **API key, reachable only by the gateway** | See the end of this file. |

### Tried and dropped
- **mlx_lm.server + own patches** (disk lookup tables, Responses API translation): worked at
  41.8 tok/s, but prompt processing was slow (~500 tok/s) and the prompt cache missed often.
  Its `--kv-bits` turned out to do nothing for Qwen4 and broke prompt caching.
- **mlx-vlm with the oQ4e build**: ~31 tok/s, too slow.
- **LiteLLM as an API translator**: too heavy and slow.

## Benchmarks (M5, 10-core GPU, 32 GB)

**Old setup vs oMLX** (Claude Code-like session: ~29k-token conversation, a different 37k-token
prompt interleaved between turns):

| | mlx_lm + patches | oMLX |
|---|---|---|
| First ~29k-token prompt | ~50 s | **24 s** (~1,200 tok/s) |
| Follow-up turn | often fully reprocessed (60-85 s) | **0.5-1 s**, always cached |
| Generation, short prompt | 41.8 tok/s | 54.5 tok/s (0.8.6rc1) |
| Generation at ~30k context | 33-39 tok/s | 43 tok/s (0.8.6rc1) |
| Memory | ~21 GB + cache | 18.7 GB (19.5 GB with drafter) |

**DFlash on vs off** (oMLX 0.8.6rc1, 512 output tokens, mean of 2 runs, tok/s):

| Output | Prompt | Off | On | Change |
|---|---|---|---|---|
| Code | short | 54.3-54.6 | 70.6-77.5 | **+29 to +43%** |
| Code | ~30k | 43.0-43.2 | 53.2-55.9 | **+23 to +30%** |
| Prose | short | 54.6-55.0 | 48.7-51.6 | -6 to -11% |
| Prose | ~30k | 43.1-43.3 | 40.2-40.8 | -6 to -7% |
| Agent-style text | short | 53.4-54.6 | 51.6-54.4 | 0 to -3% |
| Agent-style text | ~30k | 43.0-43.3 | 41.8 | -3 to -4% |

Ranges cover greedy and agent sampling (temperature 1.0, top_p 0.95, top_k 20). Mean draft
acceptance: 65%. Tool calls specifically were not benchmarked.

## Start at login, reachable only by the gateway

The script and the key file were written for Bifrost and keep its name. The
gateway is now agentgateway on the same node, radxa, so the rule still fits.

`~/omlx/install-autostart.sh` (asks for sudo once) sets up:

1. **API key**: an inference-only oMLX sub key named `bifrost`, saved in `~/omlx/bifrost-api-key`
   (readable only by you). Keyless inference is turned off; the gateway sends
   `Authorization: Bearer <key>`. The admin key (`auth.api_key` in `~/.omlx/settings.json`) is separate.
2. **Login item** `local.omlx.qwen4`: starts the server at login, restarts it if it crashes.
   Log: `~/.omlx/logs/autostart.log`.
3. **Boot-time system job** `local.omlx.system` (root): sets the GPU memory limit to 28 GB and loads
   a firewall rule (pf anchor `com.apple/250.omlx`, rules in `/etc/pf.anchors/local.omlx`) so that
   port 8080 only accepts connections from this Mac and the address given to `--bifrost`.
   Both have reserved IP addresses.

```
~/omlx/install-autostart.sh                   # install and start (gateway at 192.168.2.50)
~/omlx/install-autostart.sh --bifrost <ip>    # gateway elsewhere
~/omlx/install-autostart.sh --uninstall       # remove all of the above (keeps the API key)
launchctl kickstart -k gui/$(id -u)/local.omlx.qwen4   # restart the server
sudo pfctl -a com.apple/250.omlx -sr                   # show the firewall rule
```

4. **Prometheus exporter** `local.omlx.exporter` (`~/omlx/omlx_exporter.py`, own `metrics` sub key in
   `~/omlx/exporter-api-key`): `http://192.168.2.14:9101/metrics`, reachable from the LAN
   (`--metrics-from <cidr>` to narrow it). oMLX has no Prometheus endpoint of its own; the exporter reads
   `/health`, `/api/status` and `~/.omlx/usage.sqlite3`. Main metrics: `omlx_up`, `omlx_ready`,
   `omlx_active_requests`, `omlx_waiting_requests`, `omlx_requests_total`, `omlx_*_tokens_total`,
   `omlx_cache_efficiency`, `omlx_avg_generation_tokens_per_second`, `omlx_model_memory_used_bytes`,
   per-model all-time `omlx_usage_*_total{model=...}`, `macos_swap_used_bytes`.

Gemma, Nemotron and this server all use port 8080: with autostart on, `--uninstall` first
before running one of the others. SSH (key only, LAN only) is configured separately in
`/etc/ssh/sshd_config.d/200-lan-only.conf`.

## Image input (full build)

Switched from `mlx-community/Qwen4-35B-A3B-4bit-text` to the full `mlx-community/Qwen4-35B-A3B-4bit`
(11 Dec 2026). Images go in as `input_image` (base64 data URL or URL) on `/v1/responses`, or the
equivalent on the other endpoints.

| | Text-only build | Full build |
|---|---|---|
| Memory (model + drafter) | 19.5 GB | 20.4 GB |
| Decode, code / prose / agent (short prompt) | 77.5 / 51.6 / 54.4 tok/s | 77.6 / 50.4 / 54.6 tok/s |
| Decode at 30k context | 41-56 tok/s | 40-57 tok/s |
| 40k-token new prompt, default guard | 37 s | 99 s |
| 40k-token new prompt, `aggressive` guard | - | 32 s |
| 640x400 image / 1600x1000 screenshot | - | ~280 / ~1,600 tokens, 4-9 s; 1 s when cached |

Image test: shapes, colours and code text read correctly (one O read as 0); questions about a code
screenshot all answered correctly.

## oMLX Qwen4 server: how to run it

Qwen4-35B-A3B (4-bit, with image input) on oMLX 0.8.6rc1 with DFlash, on this Mac.

- API: `http://192.168.2.14:8080/v1` (`/v1/responses`, `/v1/chat/completions`, `/v1/messages`, and
  `/v1/systemone` and `/v1/decisions` for decision models such as `d1-2B-MLX-4bit`, seen on 0.8.7)
- Model name: `mlx-community/Qwen4-35B-A3B-4bit`
- Reachable only from this Mac and the LLM gateway (192.168.2.50); needs an API key
- Metrics: `http://192.168.2.14:9101/metrics` (Prometheus, from the LAN)

### Starting

Nothing to do: the server and the metrics exporter start automatically at login and restart
themselves if they crash. The model loads on the first request (about 10 seconds).

### Stop, start, restart

| What | Command |
|---|---|
| Restart server | `launchctl kickstart -k gui/$(id -u)/local.omlx.qwen4` |
| Stop server (starts again at next login) | `launchctl bootout gui/$(id -u)/local.omlx.qwen4` |
| Start server after stopping | `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.omlx.qwen4.plist` |
| Is it running? | `launchctl print gui/$(id -u)/local.omlx.qwen4 \| grep state` |

For the metrics exporter, use the same commands with `local.omlx.exporter` instead of
`local.omlx.qwen4`.

After `bootout`, wait a few seconds before `bootstrap`: the server takes a moment to shut down,
and starting it too early fails with "Bootstrap failed: 5".

### Logs

- Server: `tail -f ~/.omlx/logs/autostart.log`
- Exporter: `~/.omlx/logs/exporter.log`
- Boot job (GPU limit, firewall): `/var/log/local.omlx.log`

### Quick checks

```
curl -s http://127.0.0.1:8080/health                                   # 200 = ready
curl -s http://127.0.0.1:9101/metrics | grep -E "^omlx_(up|ready) "    # both 1.0
```

Test a request with the gateway's key:

```
curl -s http://127.0.0.1:8080/v1/responses \
  -H "Authorization: Bearer $(cat ~/omlx/bifrost-api-key)" -H "Content-Type: application/json" \
  -d '{"model":"mlx-community/Qwen4-35B-A3B-4bit","input":"Say hi.","max_output_tokens":10}'
```

From radxa, where the gateway runs: `curl -m 5 -s -o /dev/null -w "%{http_code}\n" http://192.168.2.14:8080/health`
should print `200`. A timeout means the firewall is blocking it.

### Keys

- LLM gateway: `cat ~/omlx/bifrost-api-key` (in Vault at `default/agentgateway/providers/local`)
- Metrics exporter: `~/omlx/exporter-api-key` (used automatically)
- Admin key: `auth.api_key` in `~/.omlx/settings.json`

### Install, change, remove

```
~/omlx/install-autostart.sh                        # (re)install everything and start (asks for sudo)
~/omlx/install-autostart.sh --bifrost <ip>         # the gateway moved to another address
~/omlx/install-autostart.sh --metrics-from <ip>    # only this machine may scrape metrics
~/omlx/install-autostart.sh --uninstall            # remove autostart, firewall rule, boot job
sudo pfctl -a com.apple/250.omlx -sr               # show the firewall rules
```

After `--uninstall` the GPU memory limit stays raised until the next reboot; reset it now with
`sudo sysctl iogpu.wired_limit_mb=0`.

### Running Gemma or Nemotron instead

They use the same port 8080. Stop Qwen4 first (`launchctl bootout ...`, see above), then run
`~/mlx-vlm/start-gemma-server.sh` or `~/mlx-vlm/start-nemotron-server.sh`. Note that the firewall
rule also applies to them (only the gateway and this Mac), and they have no API key.
