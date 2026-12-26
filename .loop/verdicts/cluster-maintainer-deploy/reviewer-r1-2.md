---
type: verdict
title: 'Verdict: cluster-maintainer-deploy reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-deploy: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-26T23:18:35+00:00'
slug: cluster-maintainer-deploy
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks, and the board runs exactly this tree. Three findings, none blocking: two cases where a later playbook run leaves old state on the board, and one test that is weaker than its row. None affects the deployment as it stands now.

## Checked

**Gates.** `gate_stamp` is green on 4c55906e: pre_commit, cli_tests, r1 to r4 and r8. I ran the three gateway and board test files myself (73 passed, none skipped) and the Go tests in the pinned container (all ok, including the new agent test).

**Live system, read only.**
- The three compose files on the board have the same checksums as this tree. Rebuilding the diagnostician, orchestrator and proxy images from this tree gives the same image ids as the running containers.
- The containers are read-only, drop all capabilities, have a 512 MB limit, restart unless stopped, and publish no port. The agents' network is internal. Their environment has the right model and hosts.
- The board has no nomad, vault or consul binary. Each program's folder holds only its own files, mode 0640, and the maintainer's folder is empty.
- Ports 8080 and 8081 do not answer this machine. Both gateway routes answer 401 without a token.

**Rows.**
- r1: the tests read the merged compose file and check each limit, network, host list, model, DRY_RUN and profile.
- r2: the rules are compared with Hermes's on the rendered gateway file. The token part is weak, see f3. In the Terraform code each caller and agent pair does get its own random_id.
- r3: models, grants, the Nomad token's type and policy, and the files per program are checked. dash-read holds only read-job, list-jobs and node read.
- r4: the inventory and the installed packages are checked.
- r5, judged: holds, partly on the implementer's word. The attack task comes before the Vault read, a failed attack stops the play, and the attacked image ids are the deployed ones. I did not see the output of the first run and did not repeat it, since that would change the board.
- r6, judged: holds, on the implementer's saved output, which I read but did not repeat because a question writes to the diagnostician's memory. The answers date from after the board's boot at 22:53 UTC. The orchestrator's names log lines, metrics and Nomad state, and took 76 s. The diagnostician's answer to hermes has only Cause and Next step. The three unlisted calls gave 403.
- r7, judged: both how-to pages, the reference, the node page and ADR 0072 agree with the code, and I found no page that still calls the deployment open.

**The change outside the plan.** lastTurn counts assistant messages since the last user message, so earlier turns of a conversation do not count. The test covers that, and its fake model asks for a tool whenever it is offered one, so it needs the change to pass. I read this rather than proving it with a mutation: a hook refused that command during the review freeze.

**Private data.** No ticket ids, tokens or keys in the added lines, and I saw no client names.

## Findings

- **f1**: `docker compose up` without the profile leaves a running maintainer alone, and nothing removes its token file. In that case the playbook's message and the node page ("off while Vault holds no such token") would be wrong. Why it can wait for a second look: Vault has never held a GitHub token, so the maintainer has never run on the board, its folder is empty, and both texts are true today. Reaching the case takes storing a token, deploying, and then deleting the token. DRY_RUN stays set and the token is meant to be read-only, so the maintainer files nothing even then, and revoking the token at GitHub ends its use. The fix is plain: when the token is missing, remove the two containers and the maintainer's files.
- **f2**: `--force-recreate` depends on `copied is changed` in the same run, and the callers file is read once at start. A run that breaks between the two leaves the programs on old callers, which shows as 401 for new tokens. It fails closed and restarting the containers cures it. Recreating every time fixes it.
- **f3**: check that `agentgateway_cluster_maintainer_a2a` and the callers files use `random_id.cluster_maintainer_a2a` with the caller and agent as key, for example by rendering those expressions with made-up ids. The code is right today, so only the test needs work.

## Notes

The live credential calls (200s and 403s per stream) and the empty `terraform plan` are the implementer's report. I did not repeat them, because they need secrets from Vault.
