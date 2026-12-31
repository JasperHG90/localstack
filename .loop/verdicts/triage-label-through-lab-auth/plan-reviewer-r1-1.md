---
type: verdict
title: 'Verdict: triage-label-through-lab-auth plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of triage-label-through-lab-auth: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T20:15:07+00:00'
slug: triage-label-through-lab-auth
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. The spike shows the way in works from another repository, and the claims the plan names let only the shared workflow on localstack's `main`, started by the operator in one of their own repositories, read the triage secret. The role departs from ADR 0027 and from a test that guards the mount. That is work the builder must do on purpose, described in the notes, and does not make the approach fail.

## Checked

By reading the plan, the spike's folder and the repository. I ran no tests and no gates.

- **R1, spike 1.** The output shows a label starting a called workflow, `lab-auth` joining the tailnet, `job_workflow_ref` naming the called file at `refs/heads/main` while `workflow_ref` names the caller, both ids being the operator's, and Hermes answering through HAProxy and agentgateway. The caller and the shared file were in one repository, so the case across repositories was not run. GitHub documents that `job_workflow_ref` names the called file's own repository, and the plan's live label in a second repository checks it.
- **Who can get the secret.**
  - Another workflow, `claude-ollama.yaml` included, has its own file in `job_workflow_ref`, and so does a changed copy.
  - A branch copy of the shared file has another ref.
  - A fork or a stranger's repository that calls the shared file has another owner id.
  - A label from a collaborator or a bot has another actor id.
  - A caller cannot add steps or environment variables to a called workflow's job, so the job that holds the secret runs only what localstack's `main` says. Dropping `repository`, `ref` and `workflow_ref` therefore does not open the role.
- **A signed event that is not a label.** The caller chooses its trigger, so the shared workflow could sign another event. Hermes's filters on `action`, `label.name`, `sender.login` and `issue.number` still refuse it.
- **The event's shape.** `github_triage.py` and the route read only the issue number, the repository's full name and the filtered fields. The spike's event file has them all.
- **Facts against prose.** One problem, one goal, one behaviour and one support outcome that waits on it. Nothing to split.

## Findings

None.

## Notes

For the implementer. None of these changes the approach or the split.

- **The mount's guard test fails as soon as the role exists.** `test_caller_roles_bind_all_four_claims` in `cli/tests/test_lab_auth_action.py` refuses any `jwt-github` role outside `github_ci`, and requires `repository` and `workflow_ref` on each one inside it. Name this one role as an exception with its exact claims and policy. Do not loosen the check for the others.
- **ADR 0027 is affected too, not only ADR 0085.** It decides one role per allowed workflow and rejects one role for all of the owner's repositories, because every workflow in each would get in. Pinning `job_workflow_ref` answers that reason, but the new record should say so and amend ADR 0027, as ADR 0040 did for its exception. `.okf/components/vault-identity.md` and the comment above the mount in `machine_roles.tf` also describe the old rule.
- **Files that no outcome lists.** `gateway.yaml` and Hermes's `config.yaml` have comments that say the route is open to the internet. `secrets.tf` points at the how-to that goes. `cli/tests/test_hermes_github_triage.py` asserts that Funnel publishes the path. `docs/README.md` links the how-to. O2's test must look for use of Funnel, or the comment in `gateway.yaml` must change with it.
- **Callers must use `@main` for the shared workflow.** `docs/reference/github-actions.md` tells callers of `lab-auth` to pin a commit SHA. A SHA here gives another `job_workflow_ref`, and Vault refuses it.
- **Bind with exact strings, not globs**, and keep both ids as strings.
- A person with write access to a repository can run an old job again. That sends the same event once more, and gives them no secret.
