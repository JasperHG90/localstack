---
type: verdict
title: 'Verdict: hermes-hands-code-to-ship reviewer round 3'
description: 'reviewer verdict for round 3 of hermes-hands-code-to-ship: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T20:29:04+00:00'
slug: hermes-hands-code-to-ship
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

f2 is fixed, and the tests now assert what f1 listed. Since round 2 only the diagram, its PNG, one paragraph of ADR 0096 and two test files changed. Nothing new is wrong.

## Checked

- I read the diff between the round 2 tree and this one, and looked at the exported PNG.
- I ran the tests for the hand-over in test_hermes_github_ship.py and test_mac_tools.py: 56 passed. I did not stamp the gates again or repeat the mutations.

## Findings

- **f2**, resolved: `ai.drawio:28` says `Builds approved plans and tasks from a chat, away from the operator's files`, and the PNG shows the same text inside its box.
- **f1**, resolved: r3 checks the link and the cause, for each of the three cases. r4 checks each reason, U+E0141, and that a badly formed call asks GitHub nothing. r5 covers the label and the chat as the first way in, in all three states. r6 covers the states of a desktop turn, the sources cron and api_server, a list with terminal first, and `calls` beside `name`. r8 checks the repository and `#7`.

## Notes

- The arrow to the ship runtime still says `Builds issues in`. A task without an issue goes there too, so `Builds code in` would fit better at the next edit of the diagram.
- Correction to round 2: f1 said seven of ten mutations survived. It was seven of nine, because the tenth did not finish.
