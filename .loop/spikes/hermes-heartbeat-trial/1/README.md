---
type: spike
title: Spike hermes-heartbeat-trial/1
description: With the trial's settings, do heartbeat2's wakes wait for the operator's confirmation and stop at four turns and three messages a day?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T08:02:13+00:00'
slug: hermes-heartbeat-trial
n: 1
outcome_written: true
---

# Spike hermes-heartbeat-trial/1

With the trial's settings, do heartbeat2's wakes wait for the operator's confirmation and stop at four turns and three messages a day?

The command exited 0:

```
P=/var/tmp/hb-venv/venv/bin/python; D=/tmp/claude-1000/s/423458436875/scratchpad/heartbeat-check; $P $D/hb.py trial > /var/tmp/hb-venv/trial.out 2>&1 & P=/var/tmp/hb-venv/venv/bin/python; D=/tmp/claude-1000/s/423458436875/scratchpad/heartbeat-check; $P $D/hb.py caps; wait; echo "=== trial"; cat /var/tmp/hb-venv/trial.out
```

## Outcome

Ran the real gateway of Hermes 1.1.2 with heartbeat2 0.8.1, against a stand-in model and a stand-in Telegram. `caps` and `trial` have the trial's settings; `caps` also turns off quiet hours and the ten minutes between wakes, to fit more wakes in the run.

- **Nothing runs unconfirmed.** All four wakes that the model made were `proposed`, and none ran in 20 s, also the one it marked `owner_asked`. After `/pulse ok` they were active.
- **The caps hold for wakes of Hermes.** Of one role run twice and six recurring wakes, four took a turn. The others were skipped with `role_budget` or `daily_model_cap`, and the fourth message was held. A wake made inside a wake was `proposed` too.
- **All watchers were refused** with `source_disabled`: file, command, address, process, event and silence.
- **Not capped:** three reminders that the operator made with `/pulse add` ran after both caps were full. A wake that the model marked `owner_asked` counts as the operator's own once confirmed, by the plugin's own answer.
- **Not prevented:** the model changed the text of the operator's reminder without a confirmation. It could not change or resume a recurring wake.
- **The cap in dollars does nothing:** 9 calls counted as unpriced, cost 0.

This settles the risk for Hermes's own wakes. Not tested: several days, and a real model.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/hb.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/heartbeat-check/hb.py`, which the command used
- `files/trial.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/heartbeat-check/trial.py`, which the command used
- `files/caps.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/heartbeat-check/caps.py`, which the command used
