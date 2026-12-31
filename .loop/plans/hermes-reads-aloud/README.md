---
type: plan
title: 'Plan: hermes-reads-aloud'
description: "Hermes reads a long text aloud on the Mac in one go, after one question."
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T12:42:14+00:00'
slug: hermes-reads-aloud
epic: hermes-macbook
depends_on: [shortcuts-take-text]
priority: null
schema_version: '2.0'
---

# hermes-reads-aloud

Relayed from: none

## Intent

Hermes reads a text aloud with the shortcut `Say on the Mac`. A shortcut's input has to fit in the question to the
operator, so it stays under 500 characters. Hermes cuts a long text into parts, and the operator approves every part.
On 2026-12-31 the operator asked for one approval for the whole text.

MacTools gets a tool `read_aloud`. It takes the whole text, asks once, and speaks it in one go, so there are no gaps
between parts either. It answers as soon as the voice starts, because a long text takes longer than Hermes waits for a tool. A
second tool, `stop_reading`, ends it without a question.

Hermes's question shows only the start of a long text. That is enough here, because `read_aloud` runs one fixed shortcut,
which speaks its input and hands nothing back. Every other shortcut keeps its own question with the whole input. ADR 0082
says that the question shows the whole input, so it gets a dated correction with this exception. A text may have at most
10000 characters, about ten minutes of speech.

## Problems

- P1: The operator has to approve every part of a long text that Hermes reads aloud.

## Goals

- G1: One question per text, however long it is.

## Outcomes

### O1: Hermes reads a long text aloud after one question, and can stop
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/mac-tools/server.py`, `cli/tests/test_mac_tools.py`, `cli/tests/test_hermes_on_macbook.py`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/SOUL.md`
- checked by: tests with a stand-in for the shortcuts program, and one long text on the Mac
- seen by: operator

### O2: The user page and the decision record say how reading aloud asks
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/how-to/let-hermes-use-your-mac-apps.md`, `.okf/decisions/0082-hermes-may-run-the-operator-s-shortcuts-after-it-asks.md`
- checked by: review
- seen by: operator

## Could invalidate this plan

- R1: The shortcut could stop early on a long text, or keep speaking after the program that runs it is told to stop. It
  speaks 6000 characters to the end in one run, without a gap: spike:hermes-reads-aloud/2, with the voice's pace in
  spike:hermes-reads-aloud/3. It is silent within about two seconds after an interrupt: spike:hermes-reads-aloud/1.
