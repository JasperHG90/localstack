---
name: run-the-loop
description: Works on code in a git repository under the operator's loop harness (loopctl). Use before the first commit in any repository that has a .loop/ folder or a loop-state branch, when loopctl refuses a command, and when the operator asks for a ticket, a plan, a gate, or to set the loop up.
version: 1.0.0
metadata:
  hermes:
    tags: [devops, git, loopctl, loop-harness, tickets]
    category: devops
---

## When to Use

Before you change code in a repository on GitHub. This skill decides whether the loop applies and gets its
state. The skills named `loop-harness:...` then do the work.

The repository and `loopctl` are in the sandbox. The `loopctl` tools work in the repository your terminal is
in, or in the one you give as `repository`.

## Rules

- Never set the loop up, start an empty state or replace a clone's state without the operator's yes in this
  chat. No answer is a no. In a scheduled job nobody can answer, so there it is always a no.
- Never get round a gate: no `--no-verify`, no edit of files in `.loop/` by hand, no other clone to commit from.
- Some steps are the operator's. The tool then asks them in the chat. Do not ask for the same step yourself.

## Procedure

### Step 1: Get the repository

Clone it below `/opt/data`, or run `git fetch` in the clone that is there, and go into it. Only public
repositories can be cloned.

### Step 2: See whether it has the loop

```
git ls-remote --heads origin loop-state
ls .loop/config.toml
```

| Branch `loop-state` | `.loop/config.toml` | Do |
|---|---|---|
| yes | yes or no | Step 3 |
| no | no | Step 4 |
| no | yes | Step 5 |

### Step 3: Take the state

Run `loopctl state pull`. It can take a minute.

Then look at `land` in `.loop/config.toml`. When it is not `"pr"`, ask the operator before you build anything.
loopctl then merges into `main` in this clone, and the sandbox cannot push `main`, so the work would be stuck.
Only the operator changes that setting.

Then work with `loop-harness:loop-status` to see where things
stand, `loop-harness:route-ask` for a new request and `loop-harness:implement-ticket` for a ready ticket.

When it refuses because the two sides diverged, go to "When two clones diverged".

### Step 4: No loop yet

Ask the operator whether to set the loop up in this repository.

- **Yes:** follow `loop-harness:init-loop`, with `land = "pr"` in the config, so finished work arrives as a
  pull request. Then run `loopctl state push`, so the next chat finds the state.
- **No, or no answer:** work without the loop. Commit on a branch that starts with `hermes/` and push that.

### Step 5: A config, and no state

Ask the operator whether to start with an empty state here. Say that the real state may be on their machine, and
that `loopctl state push` there would bring it.

- **Yes:** run `loopctl state pull --none`, then `loopctl state push`. Go on with Step 3 from `land`.
- **No, or no answer:** change nothing in the clone, and tell the operator why: loopctl refuses every commit
  in a repository with `.loop/` and no green stamp.

### Step 6: After a ticket landed

`ticket_land` pushes `hermes/land/TICKET`. It then warns that `gh` is missing. Expect that, and do not install
`gh`: open the pull request from that branch with the `github` tools. Then run `loopctl state push`, so the operator's machine can pull the
state. Send the operator the link. They merge it.

## When a gate cannot run

The sandbox lacks some tools, such as Terraform, Nomad and Docker. When a gate fails because a command is not
found, stop. Tell the operator which gate it was and which tool is missing. Your commit stays refused, and that
is right.

## When two clones diverged

`loopctl state push` or `loopctl state pull` refuses when this clone and the remote both have state the other
lacks. Nothing is lost at that point. Stop, show the operator the message, and ask which side to keep. Its fix,
`loopctl state pull --replace`, drops this clone's side and prints the backup ref it keeps. Run it only after
their yes, and send them that ref.

## When every command is refused

A message that starts with `[loop]` and says that the sandbox gave no answer means that the gates cannot run at
all. Try once more. Then tell the operator what it says.
