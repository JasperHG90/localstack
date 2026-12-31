---
type: eval
title: 'Eval: triage-label-through-lab-auth'
description: 'Definition of done for triage-label-through-lab-auth: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:15:45+00:00'
slug: triage-label-through-lab-auth
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 72bde84058469e7051554727124b9cfce124a68769443eb9d82a36702a474a12
  at: '2026-12-31T20:15:45+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The shared workflow starts its job only for the label `Hermes`, added by the owner of the repository.
  Fails when: The new test fails on .github/workflows/hermes-event.yaml: the file is missing; it has a trigger other than `workflow_call`; or the `if` of any job in it, worked out for the four combinations of label `Hermes` or `bug` and an `actor_id` that is or is not `repository_owner_id`, is true for any but `Hermes` with the owner, or is not true for that one.
- r2: One Vault role lets in the shared workflow on main for every repository of the operator, and nothing else.
  Fails when: The new test fails on the role that hermes-event.yaml names as `vault-role`, rendered from deployments/infrastructure/machine_roles.tf: there is no such role on the jwt-github mount; its bound_claims_type is not `string`; its bound_audiences is not [vault.io]; its bound_claims are not exactly repository_owner_id 8079803, actor_id 8079803, environment `lab` and job_workflow_ref `JasperHG90/localstack/.github/workflows/hermes-event.yaml@refs/heads/main`, so also when a claim such as `repository`, `ref` or `workflow_ref` is there; or hermes-event.yaml does not call lab-auth by its full path, JasperHG90/localstack/.github/actions/lab-auth@ and a ref.
- r3: The Vault role of the shared workflow can read the triage secret and nothing else.
  Fails when: The new test fails on that role in machine_roles.tf: its token_policies hold anything but one policy of its own, with or without `default`; that policy does not have exactly one path; the path, with the secret mount filled in, is not <mount>/data/ followed by the `name` of vault_kv_secret_v2.hermes_github_triage in deployments/applications/secrets.tf; or its capabilities are not exactly [read].
- r4: The shared workflow posts GitHub's event unchanged, with a signature that Hermes's triage route accepts.
  Fails when: The new test runs the script from hermes-event.yaml with a made-up Vault, a made-up gateway that answers 202, and an event file that has non-ASCII text, uneven spacing and a newline at the end, and fails: the gateway does not get exactly one POST for https://agentgateway.lab.orangecluster.nl and the triage route's path; its body is not byte for byte the event file; X-Hub-Signature-256 is not `sha256=` and the hex HMAC-SHA256 of that body under the exact secret from Vault, worked out by the test itself; X-GitHub-Event is not `issues`; or the script exits nonzero.
- r5: The workflow's run fails, and says why, when Hermes does not accept the event.
  Fails when: The new test runs the same script, with one case each for a gateway that answers 404 (Hermes's answer to a wrong signature), 503, 200 with {"status": "ignored", "reason": "filter"} (Hermes's answer to an event its filters drop), and one that refuses the connection, and fails: the script exits 0 in any case, or prints no line that starts with `::error::`; or the job or the step in hermes-event.yaml sets `continue-on-error`.
- r6: The triage secret does not leave the script: it is masked, and is in no command line, log line or output.
  Fails when: The new test runs the same script once with a gateway that answers 202 and once with one that answers 404, records the arguments of every program the script starts, and fails: the output has no line `::add-mask::` followed by the secret; the secret is in any other line of stdout or stderr; it is in the recorded arguments of any program, such as `openssl dgst -hmac`; or it is in the files of GITHUB_OUTPUT, GITHUB_ENV or GITHUB_STEP_SUMMARY.
- r7: A repository needs one short workflow that calls the shared one at main: localstack has it, and the how-to shows the same one.
  Fails when: The new test fails: .github/workflows/hermes.yaml has a trigger other than `issues` with the type `labeled`; it does not have exactly one job, which uses JasperHG90/localstack/.github/workflows/hermes-event.yaml@main; that job does not get the permission `id-token: write`; docs/how-to/hand-a-github-issue-to-hermes.md has no yaml block that parses to the same workflow as that file; or the page does not name the path .github/workflows/hermes.yaml, the Environment `lab`, the label `Hermes` and the GitHub App as things the repository needs.
- r8: Nothing in the repository opens a public path to the lab with Tailscale Funnel, and no page tells the reader to.
  Fails when: The new test fails on the git-tracked files of bootstrap/, deployments/ and docs/: the word `funnel`, in any case, is in one of them other than docs/reference/retrieval-quality.md and deployments/applications/openobserve/dashboards/openviking.json, where it is about OpenViking's search; docs/how-to/turn-on-github-triage.md exists, or a file names turn-on-github-triage; or docs/reference/edge-routes.md has port 8443 or the heading `Open to the internet`.
