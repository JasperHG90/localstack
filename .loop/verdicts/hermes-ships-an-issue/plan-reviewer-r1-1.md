---
type: verdict
title: 'Verdict: hermes-ships-an-issue plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-ships-an-issue: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T21:12:40+00:00'
slug: hermes-ships-an-issue
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: the spikes settle R1 and R2, and the code of Hermes 1.1.2 supports starting and following runs from a plugin. The plan fails on one unlisted risk. It relies on strangers' text never reaching the shell run, which cannot be enforced, and it does not say what a steered run could reach. It also departs from ADR 0085 silently, and O1's touches miss two Terraform files. All three can be fixed by revising the plan.

## Checked

- **R1, spike 1.** The output answers the risk. With its own `terminal:` section the shell, file tools, `execute_code`, a subagent and a cron job ran over ssh, and wrong settings failed closed. It used an ssh stand-in on Linux, which the spike says. Tools that ignore the terminal settings are not covered, so the guard has to be a list of allowed tools, as in the triage.
- **R2, spike 2.** The live Hermes finished one small change from a written task, in the main profile over A2A. That supports the plan's claim for small changes and no more.
- **The loopback route.** The sandbox's firewall (`sandbox.yaml.j2`) opens only ports 1934 and 1936 on the Mac, so the sandbox cannot reach 8644. The tunnel does bring 8644 to radxa's loopback, but agentgateway matches exact paths and a caller still needs the key. The key is in Hermes's environment, not in the sandbox. This holds.
- **Starting and following runs.** Read in the Hermes source that spike 1 used. A webhook run is admitted to a durable store before it starts, and the adapter resumes interrupted work after a restart. A plugin can see which process it is in (`process_role`). I did not run a restart.
- **The App's permissions** (`machine_roles.tf`). `contents`, `pull_requests`, `issues` and `actions` are write. There is no `checks` permission. `actions` covers workflow runs, jobs and logs, so failed GitHub Actions checks can be followed. I did not call GitHub to test it.
- **CI logs and files.** A fork cannot push to a `hermes/` branch, and files on `main` were merged by the operator. The logs still hold output of third-party packages, which is a smaller case of p1.
- **Facts against prose.** Kinds, needs, fixes and the split are right. The touches are not (p3).

## Findings

- **p1.** The plan does not hand the issue's text to the run, but a shell with internet can read the public issue, and the approved draft can name it. The approved draft is itself a model's text made from a stranger's issue. So the real protection is the operator's reading plus what the sandbox can reach. Two things there matter. `start.sh` relays 127.0.0.1:1934 to a proxy that adds Hermes's OpenViking token. `/opt/data` is one volume and one user for all profiles, and `.okf/components/hermes.md` says it holds `newspaper` and `state` of the main Hermes. The push proxy sends any `hermes/` branch to a public repository. ADR 0066 and 0080 accepted these for the operator's own chats, not for a run whose task began with a stranger. Either give the ship runs a sandbox without OpenViking and without the shared files, or list this as a risk and get the operator's acceptance. Correct the two "never" sentences in both cases.
- **p2.** The operator asked for this behaviour, so the direction is fine. The rule in ADR 0085 is still accepted, and a reviewer of the code would have to refuse the change against it. The plan should name the new record, say which rule it replaces and what the operator now approves, and list it in the touches.
- **p3.** The triage's key and files show the path: `secrets.tf` holds `random_id.github_triage` and its Vault entry, and `services.tf` passes the secret's path, the plugin and the profile to the job. Add both files to O1.

## Notes

For the builder. None of these changes the approach.

- `in_triage_profile()` is true for every profile that is not the main one, so the triage guard would block the ship run if its plugin loads there.
- With `signature: "github"` the delivery's identity is the body. A second run with the same body counts as a duplicate, so each body needs an id of its own. If the body holds only an id from the store, the key can start approved work only.
- The dashboard task loads the same plugins in a second process. Only the gateway may poll, and a claim in the store should stop two runs for one comment.
- `register_idle_task` waits for an idle host, so check that it fits before using it to follow pull requests.
- GitHub answers a request for a job's log with a redirect, and `NoRedirect` in `github_triage.py` refuses those. The token must not follow the redirect.
- The triage prompt asks for a short comment. Step 2 needs it to ask for a plan.
- Compare the operator's comments by numeric account id, as ADR 0087 does.
