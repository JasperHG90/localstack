---
type: plan
title: 'Plan: shortcuts-take-text'
description: "A shortcut that Hermes starts with text runs, instead of crashing Apple's shortcuts program."
slug: shortcuts-take-text
schema_version: '2.0'
epic: hermes-macbook
depends_on: [mac-tools-window]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:30:13+00:00'
---

# shortcuts-take-text

Relayed from: none

## Intent

On 2026-12-31 Hermes ran a shortcut with text and got an empty error, twice. The same shortcut ran without text.
`shortcuts_run` asks Apple's `shortcuts` program for its output as `public.utf8-plain-text`. On macOS 26.7.5
the program then crashes with a bus error when the shortcut gives back the text it got. With
`public.plain-text` it does not crash, and the output is the same UTF-8 text.

The error was empty because the tool passes on only what the program printed, and a crashed program prints
nothing. Hermes then told the operator to change the shortcut. The tool will say how the program ended.

## Problems

- P1: `shortcuts_run` fails for a shortcut that gets text and gives it back.
- P2: When Apple's program crashes, Hermes gets an error without a reason.

## Goals

- G1: Hermes can run the operator's shortcuts with text, and can tell a crash from a fault in the shortcut.

## Outcomes

### O1: A shortcut that gets text runs and gives back its output
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/mac-tools/server.py`
- checked by: a test of the asked output type, and a live run on the Mac
- seen by: operator

### O2: The error says how the program ended when it printed nothing
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `applications/mac-tools/server.py`
- checked by: a test with a program that dies without a word
- seen by: calling code

## Could invalidate this plan

- R1: `public.plain-text` could crash too, or give another encoding. It does neither: spike:shortcuts-take-text/1.
