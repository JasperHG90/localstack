---
description: "Install the Claude Code wrapper so each launch shows as one session, with its tokens, under its agent in OpenObserve."
stale_after: 2027-03-10
sources:
  - resource: scripts/claude_bifrost_session.sh
---

# How to group Claude Code sessions in OpenObserve

## Introduction

Install `scripts/claude_bifrost_session.sh` on your machine so each Claude
Code launch that goes through Bifrost shows in OpenObserve's Sessions view
as one session, with its tokens, under your Bifrost agent. Without it the
session still shows, but with 0 tokens. Do this once per machine.

## Prerequisites

- Claude Code sending its calls through Bifrost with your own virtual key.
  Step 1 of
  [How to call Bifrost from a GitHub workflow](call-bifrost-from-a-github-workflow.md#step-1-add-a-virtual-key)
  shows how to add a key.
- A clone of this repository on the machine, as in
  [How to install the localstack CLI](install-the-localstack-cli.md).
- A directory on your `PATH` that holds no `claude` and comes ahead of the
  one that does, such as `~/bin` ahead of `~/.local/bin`, where Claude
  Code's installer puts `claude`. `command -v claude` shows where yours is.

## Directions

### Step 1: Link the wrapper as `claude`

```
ln -s "$PWD/scripts/claude_bifrost_session.sh" ~/bin/claude
```

Run it from the repository root. Do not link it in the directory that holds
the real `claude`, such as `~/.local/bin` after Claude Code's installer ran:
`ln -s` stops with "File exists", and `ln -sf` deletes the real launcher, so
the wrapper then finds no `claude` to run.

### Step 2: Check which `claude` runs

```
command -v claude
```

You should see the full path of `~/bin/claude`. If you see the real
`claude` instead, move `~/bin` earlier in `PATH` and open a new shell.

### Step 3: Launch Claude Code and find the session

Start `claude`, send one prompt, and wait a minute. In OpenObserve, open the
LLM section's Sessions view and filter by your agent. The launch shows as one
session with non-zero tokens. Each launch gets a new session id, so a resumed
session shows as a new one.

## Additional resources

- [Monitoring stack: LLM agents and sessions](../reference/monitoring.md#llm-agents-and-sessions)
