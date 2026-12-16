---
type: proposal
title: "Replace Bifrost with agentgateway"
description: "Plan to swap the LLM gateway from Bifrost to agentgateway. The switch, with Bifrost's removal in the same change, is built in both Terraform roots and not applied."
tags: [proposal, llm, gateway, bifrost, agentgateway, vault, oidc]
generated:
  by: claude-opus/5.5
  at: 2026-12-16T10:16:00Z
stale_after: 2027-06-16T10:16:00Z
sources:
  - resource: "deployments/applications/services.tf"
  - resource: "deployments/applications/database.tf"
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "deployments/infrastructure/machine_roles.tf"
  - resource: "deployments/applications/services/agentgateway"
  - resource: "deployments/applications/openobserve"
---

# Replace Bifrost with agentgateway

Move the cluster's LLM gateway from Bifrost to agentgateway, for sign-in
through Vault and for features Bifrost sells only in its Enterprise build. The
switch and Bifrost's removal are one change, written and checked locally.
Nothing has been applied to the cluster.

## Problem

Bifrost's admin UI has one shared login, seeded by hand. Single sign-on, roles,
guardrails and audit logs are on
[Bifrost's Enterprise list](https://docs.getbifrost.ai/enterprise/overview.md),
so the open-source build the lab runs will not close that gap. Its callers hold
keys that never expire. Two of them, and four routing rules for Claude's model
names, exist only in its database. The reasons and the rejected options are in
[ADR 0065](/decisions/0065-model-calls-go-through-agentgateway-and-callers-sign-in-with-vault-tokens.md).

## What is built

[agentgateway](/components/agentgateway.md) describes it. Five things differ
from the first version of this plan:

- **driftwatch leaves in the same change**, to be reworked. radxa has room for
  both gateways only without it.
- **Callers use Vault tokens from the start**, where the plan kept keys for all.
- **The Complexity Router is not rebuilt.** No caller used it.
- **Every caller uses one name**, `agentgateway.lab.orangecluster.nl`, the jobs on
  the nodes included.
- **Bifrost goes in the same change.** The operator chose to switch at once over
  running both for a week.

## Rolling it out

Read steps 1 to 6 before starting, and do them in one sitting. Each apply is a
saved plan, as the
[applications README](../../deployments/applications/README.md#deploy-a-change)
describes. Before step 3, open Bifrost's UI and write down what its hand-made
keys and four routing rules allow: step 6 deletes them.

1. **Copy the provider keys** to the gateway's own Vault prefix. Nothing prints a
   value:

   ```sh
   eval "$(localstack env)"
   for old in $(vault kv list -mount=secret -format=json default/bifrost | jq -r '.[]'); do
     case $old in
       gemini | typesafe | ollama-personal) new=$old ;;
       ollama-*) new=ollama-second ;;
       olmx-local) new=local ;;
       *) continue ;;
     esac
     vault kv get -mount=secret -format=json "default/bifrost/$old" | jq .data.data \
       | vault kv put -mount=secret "default/agentgateway/providers/$new" -
   done
   ```

   It writes five secrets. Terraform writes the sixth, embark's.
2. **Forget Bifrost's keys in the state**, from `deployments/applications`:

   ```sh
   terraform state list | grep '^bifrost_' | xargs -d '\n' terraform state rm
   terraform state list | grep '^bifrost_'
   ```

   Go on only when the second line prints nothing. The provider is gone from the
   code, so a full plan fails while the state still holds a key. The targeted
   apply in step 4 does not notice, and step 6 would fail with Bifrost stopped.
3. **Apply the infrastructure root.** It adds the token roles, the UI's client
   and the HAProxy route, and drops Bifrost's route, scrape and policies. From
   here `bifrost.lab.orangecluster.nl` is gone, so kmctl's CI, laptops and this
   repository's Claude workflow fail until steps 7 and 8. `ScrapeJobMissing` may
   fire until step 6. Start step 4 at once: Bifrost renews its Vault login about
   every half hour and its role is now gone, so Nomad may stop it.
4. **Stop driftwatch and apply the gateway alone**, from
   `deployments/applications`:

   ```sh
   nomad job stop driftwatch
   terraform plan -var-file=./vars/prod.tfvars -target=nomad_job.agentgateway \
     -out /tmp/agw.tfplan
   terraform apply /tmp/agw.tfplan
   ```

   driftwatch's memory should be enough to run the gateway beside Bifrost for
   now. If the gateway stays pending, run `nomad job stop bifrost` first and
   expect no model calls until step 6 ends. Sign in to the UI and make one
   embeddings and one rerank call as `operator`. embark was out of reach from
   the local tests, so this is its first real test, and the last point where no
   job has moved.
5. **Back up Postgres, then stop Bifrost**:
   `nomad job periodic force backup-postgres`, and once the dump is in the bucket,
   `nomad job stop bifrost`. Model calls fail from here until step 6 ends. Wait
   until Bifrost's last Postgres login is gone, at most about half an hour:

   ```sh
   vault list sys/leases/lookup/postgres/creds/bifrost
   ```

   Go on when it says `No value found`. While that login exists, Postgres should
   refuse to take the `bifrost` role from Vault's admin, and step 6 would stop
   before it reaches the gateway and its callers.
6. **Apply the whole applications root.** Infrastructure must have made the
   Vault role `postgres-agentgateway` first, so apply that root again if step 3
   ran before the role was added. The gateway does not start without it, or
   while Postgres is down. Hermes, OpenViking and OpenObserve
   restart on the new gateway, and Bifrost's job and database are destroyed.
   Then run steps 6 and 7 of
   [How to verify an OpenViking deployment](../../docs/how-to/verify-an-openviking-deployment.md),
   and test one LLM judge in OpenObserve.
7. **Merge**, so this repository's Claude workflow gets its new token.
8. **Move the callers outside this repository** to
   `https://agentgateway.lab.orangecluster.nl`:
   - kmctl's `knowledge-audit.yml` and `release.yml`, which mint a token as
     `kmctl-knowledge-audit` and `kmctl-release`.
   - Leo, with the key at `default/agentgateway/keys/leo`.
   - the operator's laptop:
     [How to connect Claude Code to agentgateway](../../docs/how-to/connect-claude-code-to-agentgateway.md).
9. **Clean up by hand** what Terraform does not:
   - on radxa, the ufw rules for 8080 (Bifrost) and 8010 (driftwatch).
   - in OpenObserve, nothing: on 2026-12-16 the 12 old alerts and two old
     dashboards were deleted, and the two `Bifrost` model providers renamed in
     place. Deleting them would have broken nine scorers that are not in git and
     name their provider by id.
   - in Vault, everything left under `default/bifrost`, once the gateway has
     answered on every provider.

**Going back** before step 6: check out the old commit, apply the infrastructure
root, run `nomad job stop agentgateway` if step 4 ran, then
`nomad job start bifrost` and `nomad job start driftwatch`. Terraform does not
start a job that was stopped by hand. The state no longer holds Bifrost's virtual keys, so do not apply the old
applications root without importing them. After step 6, Bifrost's database is
gone: its hand-made keys and four routing rules are only in the nightly Postgres
backup.

## Later, and not needed for the move

- **Guardrails.** The pattern guard worked in
  [the prototype](/prototypes/bifrost-setup-on-agentgateway/README.md). Guards
  need `streaming: Enabled`, `reject`, and status 400, because the gateway
  retries a 403 and drops the key that returned it. No model may match both a
  guarded entry and an open wildcard.
- **Other agents calling Hermes over A2A.** The stub ticket
  `hermes-a2a-bifrost` plans this through Bifrost. Hermes v0.23.4 has an A2A
  server on port 9900, off by default, and agentgateway has an `a2a` route
  policy that rewrites the agent card's address. The gateway would check the
  caller's Vault token. Hermes takes only its own static bearer tokens, so the
  gateway would hold one for it. With one token Hermes sees all callers as one
  peer, who share tasks and conversations. With one per caller it keeps them
  apart. A task runs in a live Hermes session with its memory and tools, so the
  list of callers has to be short. None of this has been run.

## Open questions

- Which Ollama models do the four Claude names in Bifrost's database point at?
  The laptop's settings name models in full, so nothing needs them unless
  another client does.
- The stubs `bifrost-guard-plugin` and `bifrost-traces-only` lose their reason.
  Should they be dropped?
