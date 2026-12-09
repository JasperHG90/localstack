---
type: verdict
title: 'Verdict: mlflow-removal reviewer round 1'
description: 'reviewer verdict for round 1 of mlflow-removal: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-08T15:36:03+00:00'
slug: mlflow-removal
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The removal is clean and complete in both Terraform roots. Every MLflow block is gone, nothing outside MLflow changed, `terraform_data.mlflow_gateway_endpoint` is deleted outright, and the kmctl caller stays without `mlflow_user` behind an accurate comment. The gates are green. Two non-blocking gaps are left. The apply leaves a ufw rule on orangepi4a, and Terraform only soft-deletes the five KV paths, so r5 needs two manual steps that the docs do not record. The docs claim the opposite for both. Each fix is a documented manual step and a corrected sentence. Neither changes code, so neither needs a second look. The verdict is fix.

## Checked

- gate_stamp mlflow-removal (my run): green, fingerprint 3db52b1b…, with pre_commit, cli_tests and eval rows r1, r6, r2 (29 tests), r3 (4 tests plus kmctl check) and r4 all passing, none cached.
- Diffed against the merge base 380ed27d. Main has moved only under `.loop/` since then, so there is no drift on the code paths.
- Ran `scripts/tf_block_diff.py` on main versus the worktree for both roots. The REMOVED blocks are exactly the MLflow resources: the OIDC client and its allowed_client_id, ci_mlflow and mlflow_terraform roles, policies and group, the mlflow_oidc_client KV, the job, terraform_data, the Bifrost key, three random_passwords and three KVs. The CHANGED blocks are only the list edits that removal needs: locals, identity_tokens allowed_client_ids, github_ci token_policies, vault_ci_callers, and the seaweedfs_credentials for_each. Grepping for vault_identity_issuer, mlflow_audience, ci_mlflow and mlflow_terraform finds no orphan references.
- Jobspec and heredoc text: only haproxy.hcl (ACL, use_backend, backend), backup-s3.hcl (one rclone line) and restore-s3.hcl (the case list) changed. The two oauth2-proxy jobspecs are untouched. No heredoc in a .tf file changed apart from the removed policies.
- terraform_data.mlflow_gateway_endpoint is deleted outright, with no count = 0 and no removed block. Terraform then skips its destroy provisioner, which is correct because the script and the mlflow-terraform role are both gone.
- kmctl caller: I read `.github/actions/lab-auth/action.yml`. Tailscale always joins. The login step runs only `if: inputs.vault-role != ''` and exits 1 when Vault refuses the role. So the comment in variables.tf, the line in docs/reference/github-actions.md and ADR 0043's MUST are accurate, and token_policies collapses to ["default"].
- r5 by judgment: the infra-then-applications order works. Infra drops the route and roles first. Nothing in the applications root reads the infra MLflow objects through a data source (mlflow_oidc_client was a string path). nomad_job.mlflow depends_on the databases and bucket, so the job is destroyed before them. The bucket has no force_destroy. ADR 0043 already records that risk and its recovery under "Risks we accept", so it needs no finding. Two gaps remain, see f1 and f2.
- ADR 0043: draft status, written by kmctl new. 0037, 0038 and 0040 went to deprecated with a dated Corrections line, and the log.md entries are in kmctl's format. Its facts match the code: five KV paths, two databases, 1536 MB and 1000 MHz.
- Tests: the removed tests covered only MLflow. Counts dropped by one job and one check across the capture-based tests and the regenerated snapshots. test_lab_auth_action still checks token_policies as ["default", *ov_sync] and the kmctl caller entry.
- Diagrams: the drawio XML parses with no dangling source, target or parent. stack.excalidraw has no dangling bindings and no mlflow text. test_cluster_c4 passes.
- Docs and okf: no links remain to the deleted how-tos, applications/mlflow or the gateway script. The indexes are regenerated, and manifesto I11 lists five buckets.
- Client data: added lines hold no ticket-id patterns and no client or customer names.

## Findings

- f1 (missing, non-blocking): null_resource.firewall has no destroy provisioner, so the 5050 ufw rule outlives the job on orangepi4a. mlflow.md's "Nothing on the cluster once both roots are applied" is false. Add the `sudo ufw delete allow from 192.168.2.30 to any port 5050 proto tcp` step to mlflow.md and ADR 0043, in the same shape as the hermes comment.
- f2 (missing, non-blocking): a KV v2 destroy only soft-deletes, so the five default/mlflow/ paths stay listed and r5 would fail. ADR 0036 recorded the same step for memex. State `vault kv metadata delete` for db, config, bifrost, seaweedfs and oidc as the last apply step, and correct the wording in ADR 0043 and mlflow.md.
- f3 (nit): wrap the long line in mlflow.md.

## Notes

For the r5 apply, the operator must do two things beyond the two applies. Run `vault kv metadata delete` on the five default/mlflow/ paths (f2), and delete the ufw rule on orangepi4a (f1). ADR 0043 already covers the bucket risk and how to recover from it. The kmctl audit's "Get an MLflow token" step will then fail on permission denied, which its continue-on-error absorbs. That claim comes from the plan and was not checked against the kmctl repository.
