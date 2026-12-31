---
type: plan
title: 'Plan: lab-agents-apm-bundle'
description: An APM package with one skill lets Claude Code and opencode ask Hermes, the cluster maintainer and the diagnostician over A2A.
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:46:25+00:00'
slug: lab-agents-apm-bundle
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# lab-agents-apm-bundle

Relayed from: none

## Intent

An APM package in this repository, `new:packages/lab-agents/apm.yml`, holds one
skill, `ask-agent`, and its script. `apm install` puts it in Claude Code or
opencode, in any repository. The agent names Hermes, the cluster maintainer or
the cluster diagnostician, sends a message over A2A through agentgateway, and
reads the reply. It works when both harnesses get the same skill from one
install command and a message to each of the three agents returns a reply.

The package replaces the `ask-hermes` skill. This repository installs it from
its local path, as `apm.yml` installs its other skills.

The operator chose, on 2026-12-31:

- An APM bundle, not an MCP server or a plugin per harness.
- The operator's own token, as `ask-hermes` uses today. The skill tells the
  agent to ask the operator before it starts a check or an update, or makes
  Hermes send, post, delete or schedule something. This is an instruction to the
  model and nothing enforces it. ADR 0076 lets the operator's messages reach
  the orchestrator's model, so these agents speak as the operator.

Not in this ticket: a caller name for coding agents, any change to Terraform or
the gateway, streaming, and installing opencode for work on this repository
(`cli/tests/test_agent_tooling.py` keeps it out).

## Problems

- P1: Claude Code and opencode have no installable way to ask the lab's agents: `ask-hermes` exists only inside this repository, and reaches Hermes only.

## Goals

- G1: A coding agent in any repository can ask any of the lab's three A2A agents.

## Outcomes

### O1: One APM package gives Claude Code and opencode a skill that asks Hermes, the maintainer or the diagnostician
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:packages/lab-agents/apm.yml`, `new:packages/lab-agents/.apm/skills/ask-agent/SKILL.md`, `new:packages/lab-agents/.apm/skills/ask-agent/ask_agent.py`, `.claude/skills/ask-hermes/SKILL.md`, `.claude/skills/ask-hermes/ask_hermes.py`, `cli/tests/test_ask_hermes_skill.py`, `apm.yml`, `apm.lock.yaml`, `.gitignore`, `cli/tests/test_agent_tooling.py`
- checked by: tests that run the script against a fake gateway for each agent, and a test that installs the package for both harnesses
- seen by: operator

### O2: A how-to shows the install command for each harness
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:docs/how-to/ask-the-lab-agents-from-a-coding-agent.md`, `docs/how-to/send-hermes-a-task-from-another-agent.md`, `docs/how-to/README.md`
- checked by: `cli/tests/test_how_to_skeleton.py` and `kmctl check`
- seen by: operator

## Could invalidate this plan

- APM may not install one skill folder, script included, where both Claude Code and opencode read it. It does: spike:lab-agents-apm-bundle/1.
- The three agents may not all accept one request shape with the header `A2A-Version: 1.0`, which `ask-hermes` does not send today. They do: spike:lab-agents-apm-bundle/2.
