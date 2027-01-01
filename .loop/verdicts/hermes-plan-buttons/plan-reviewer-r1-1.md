---
type: verdict
title: 'Verdict: hermes-plan-buttons plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-plan-buttons: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T14:03:49+00:00'
slug: hermes-plan-buttons
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. The spike answers the listed risk, and the risks I looked for beyond it do not hold against Hermes 1.1.2's source and this repository.

## Checked

I read code and the spike's record, and queried GitHub. I ran neither the spike nor any gate.

- **Listed risk, delivery.** `buttonspike.py` uses Hermes's real plugin loader and Telegram adapter, and its output shows the tap delivered and a stranger refused. `TelegramButtons` matches on the button data's prefix alone, so who sent the message does not matter.
- **Listed risk, store.** `execute` in `github_triage.py` opens the database under `os.environ["HERMES_HOME"]`, the main profile's folder, in every profile. The draft is a row there, so a button outlives a restart.
- **Blocking the gateway.** `ship.build` posts to the gateway's own webhook. `register_sdk_button` runs the callback with `asyncio.to_thread`, so this does not deadlock.
- **Slow or long answers.** Hermes answers the tap only after the callback returns, and GitHub calls can be slow. The plan sends the result as a message as well, so a lost answer does not hide it.
- **Two taps.** `post`, `drop` and `build` check the draft's state under the `deciding` lock.
- **The App's identity.** GitHub has the account `localstack-hermes[bot]`, id 369121694. Hermes's recent comments on issue 230 and pull request 237 are already the App's, so the commits' author is the part left to fix.
- **O2's place.** `start.sh` sets the git author, and both image versions in `services.tf` are 0.1.4. `test_hermes_runtime.py` pins that version and is in `touches`.
- **Facts against prose.** Problems, goals and outcomes match the intent, and the two outcomes can ship separately.

## Findings

None.

## Notes

- The Mac mail card is live but not on main. Applying the Hermes job from a branch without it would remove it from the cluster. Merge `hermes-sends-mail` first, or deploy from a tree that has both.
- Telegram limits a tap's answer to 200 characters, and some texts from `build` and `post` are longer. Keep the answer short, as the plan says, and put the full text in the message.
- The noreply address needs the bot account's id: `369121694+localstack-hermes[bot]@users.noreply.github.com`.
