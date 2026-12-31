---
type: plan
title: 'Plan: hermes-shortcuts-memos-maps'
description: "Hermes runs chosen Apple Shortcuts, reads Voice Memos and gets travel times from Apple Maps."
slug: hermes-shortcuts-memos-maps
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-apple-tools, hermes-update-1-1]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T22:12:17+00:00'
---

# hermes-shortcuts-memos-maps

Relayed from: none

## Intent

The operator picked three more tools for Hermes on the MacBook, on 2026-12-30: Shortcuts, Voice Memos and
Maps. They join the `mac` server of MacTools, which holds the macOS permissions (ADR 0081).

- **Shortcuts.** Hermes lists and runs the shortcuts in one folder, `Hermes`, that the operator fills. The
  server looks up the folder at each call, and refuses all else. Hermes gives the name, so that the question to
  the operator shows it. The server runs the shortcut by its identifier, and refuses a name that is in the
  folder twice. After two minutes without an answer the tool stops waiting, and says that the
  shortcut may still finish.
  A shortcut can send or delete, which ADR 0081 forbids its tools. So `approvals.tools` asks the operator in
  Telegram before each run, and a new decision record allows this one exception, with the operator's
  approval in advance of further records (2026-12-30). The question also offers Session and Always. Those are
  the operator's own choice to skip it for that name and input, also after they edit the shortcut. The record
  and the user page say so. Where nobody can answer, such as in a cron job, the run is blocked.
- **Voice Memos.** Hermes finds recordings by title and date and gets their text. Speech to text runs on the
  Mac with the whisper.cpp that Hermes has already. Nothing is changed or deleted. One call gives
  15 minutes of a recording and names the next part, because Hermes waits 300 seconds for a tool and the server
  cuts long text (spike:hermes-shortcuts-memos-maps/3). A recording that is only in
  iCloud is named as not downloaded.
- **Maps.** Hermes looks up a place, and gets time and distance between two places by car, on foot, by
  bicycle or by public transport. It takes addresses, not the Mac's location. For public transport Apple gives
  the time only, no lines or stops, and the tool says so. Apple finds a place for a made-up address too, so
  each answer names the two places it used (spike:hermes-shortcuts-memos-maps/1).

It works when each tool answers on the Mac, or names the step the operator still has to take.

## Problems

- P1: Hermes cannot start the operator's own automations, such as lights or a Focus.
- P2: Hermes cannot use what the operator recorded in Voice Memos.
- P3: Hermes cannot tell how long a trip takes.

## Goals

- G1: Hermes can use Shortcuts, Voice Memos and Maps within the limits of ADR 0081.

## Outcomes

### O1: Hermes runs a shortcut from the folder Hermes and refuses every other
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/mac-tools/server.py`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/SOUL.md`, `new:.okf/decisions/0082-hermes-may-run-the-operator-s-shortcuts-after-it-asks.md`, `.okf/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md`, `docs/how-to/let-hermes-use-your-mac-apps.md`
- checked by: tests with a stand-in for the shortcuts command
- seen by: operator

### O2: Hermes finds a voice memo and gives its text
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `applications/mac-tools/server.py`
- checked by: tests with an invented recordings database and a stand-in for whisper
- seen by: operator

### O3: Hermes gives time and distance between two places
- kind: behaviour
- goal: G1
- fixes: P3
- needs: none
- touches: `applications/mac-tools/main.swift`, `applications/mac-tools/server.py`
- checked by: a live call on the Mac for each way to travel
- seen by: operator

## Could invalidate this plan

- R1: MapKit may refuse a program without a window, or give no public transport times. Settled, it answers:
  spike:hermes-shortcuts-memos-maps/1.
- R2: The `shortcuts` command may not work from the server MacTools starts in the background. It works from
  Hermes's session, spike:hermes-shortcuts-memos-maps/2. Running a real one waits for the operator to add it.
- R3: Voice Memos may keep its list in a form that Full Disk Access does not open. The folder is closed without
  that access, spike:hermes-shortcuts-memos-maps/2, and it is not granted yet. Published scripts read title,
  date, length and file from `CloudRecordings.db`. The tool checks for those columns and says when they are
  missing, so another form costs O2 only, and O2 is proven on invented data until the operator gives access.
