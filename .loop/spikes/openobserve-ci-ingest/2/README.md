---
type: spike
title: Spike openobserve-ci-ingest/2
description: does anthropics/claude-code-action@v1 pass ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN and ANTHROPIC_CUSTOM_HEADERS from job env to Claude Code, and does Bifrost 2.7.0 take a virtual key as a bearer token on /anthropic/v1/messages? (source read)
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-13T05:56:11+00:00'
slug: openobserve-ci-ingest
n: 2
outcome_written: true
---

# Spike openobserve-ci-ingest/2

does anthropics/claude-code-action@v1 pass ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN and ANTHROPIC_CUSTOM_HEADERS from job env to Claude Code, and does Bifrost 2.7.0 take a virtual key as a bearer token on /anthropic/v1/messages? (source read)

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r2/r2_source_check.py
```

## Outcome

Both halves hold, from source (claude-code-action `v1` = `bbf0250c`, Bifrost `transports/v2.7.0` = `d979e72f`). All checks passed.
- Action: Claude Code's env is `{ ...process.env }` (`base-action/src/parse-sdk-options.ts:298`), minus only the OIDC request vars and `ALL_INPUTS`. The run step re-reads `ANTHROPIC_BASE_URL` and `ANTHROPIC_CUSTOM_HEADERS` from `env` (`action.yml:359-360`), and no code sets or deletes either one or `ANTHROPIC_AUTH_TOKEN`. `ANTHROPIC_AUTH_TOKEN` is never named, so it reaches the CLI only by inheriting the runner env. A `$GITHUB_ENV` export does that.
- Catch 1: `validate-env.ts:31` refuses to run unless `ANTHROPIC_API_KEY`, `CLAUDE_CODE_OAUTH_TOKEN` or federation is set, and `ANTHROPIC_AUTH_TOKEN` does not count. `anthropic_api_key` is optional, but the step falls back to `env.ANTHROPIC_API_KEY` (`action.yml:352`). So the bifrost-agent action must also export `ANTHROPIC_API_KEY` = the virtual key, or the workflow must pass it as the input.
- Catch 2: the inline-comment classifier (`classify_inline_comments`, default true) sends the `anthropic_api_key` *input* to `https://api.anthropic.com/v1/messages` (`post-buffered-inline-comments.ts:50,63`). It reads only inputs (`ALL_INPUTS`), not env. So pass the key through env and leave the input empty, or set `classify_inline_comments: false`. A custom base URL also turns off the default auto permission mode (`permission-mode.ts:27`).
- Bifrost: `Authorization: Bearer sk-bf-…` is a virtual key in both the inference auth middleware (`middlewares.go:1735`, which applies to every inference URL) and `ConvertToBifrostContext` (`ctx.go:538-544`). `/anthropic/v1/messages` goes through `ConvertToBifrostContext` (`router.go:777`). The precedence is `x-bf-vk`, then Bearer, then `x-api-key`, the last two only with the `sk-bf-` prefix, and the first match wins. So a key sent as both Bearer and `x-api-key` authenticates. The lab has `enforce_auth_on_inference: true` and `auth_config.is_enabled: true`. Its keys come from Terraform, not `config.json`, which holds 0.
Settles R2, with the catch-1 change to the plan. Limits: this reads the source and runs nothing live. It assumes GitHub merges a composite step's `env:` over the inherited runner env, despite the comment at `action.yml:393` that says the step env "shadows" it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_source_check.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r2/r2_source_check.py`, which the command used
