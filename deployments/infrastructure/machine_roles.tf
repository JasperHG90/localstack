### Credentials Vault brokers to machines: to workloads through the shared
### `jwt-nomad` mount, and to the Terraform deployer through the Nomad and
### Consul secrets engines.
###
### Every workload role here has the same shape — a `vault_policy` naming one
### path, and a `vault_jwt_auth_backend_role` that attaches it alongside
### `nomad-workloads`. Read one and you have read them all; the comments say
### only what differs. Human identity is in identity.tf.

### --- the Nomad management credential --------------------------------------

### A second Nomad role, distinct from `deploy`, minting a MANAGEMENT token.
###
### `global = true` governs whether the brokered OPERATOR token replicates
### across regions. It is unrelated to the auth method's `token_locality`,
### which governs tokens issued to USERS. One region here, so it is moot; it is
### set so a second region would not silently break this root.
resource "vault_nomad_secret_role" "manage" {
  backend = "nomad"
  role    = "manage"
  type    = "management"
  global  = true
}

### NO depends_on HERE, DELIBERATELY. An earlier revision ordered this read
### after vault_policy.developer, to guarantee the `nomad/creds/manage` grant
### landed first. Measurement killed that idea twice over.
###
### It caused a 403 on the NEXT apply after any edit to the policy. The
### depends_on defers this read to apply time, but Terraform refreshes the
### existing nomad_acl_auth_method BEFORE that, configuring the aliased provider
### from state -- which holds the previous run's token, dead at the 30m lease.
### The trigger is any edit to the policy TEXT: the body is a heredoc, so its
### `#` comments are part of the document Vault stores, and a typo fix arms it.
### Worse, it only fires when more than 30m has passed since the last run, so it
### reads as intermittent.
###
### And the protection was illusory anyway. Measured: with depends_on moved onto
### the role instead, this data source reads at PLAN time -- before the policy
### write happens at apply time. Any arrangement that lets the read happen early
### enough to avoid breaking refresh is also too early to be ordered after a
### policy write. The two are the same mechanism.
###
### So the grant must PRE-EXIST rather than be ordered. Today that is free: this
### root runs as root. Post-F8, if the runner's own token lacks
### `nomad/creds/manage`, this read 403s once; apply the grant first, then
### re-run. One-time, not every policy edit.
###
### THE INVARIANT: a provider fed by a short-TTL brokered credential must
### re-read that credential every run. Anything that defers the read breaks
### refresh.
###
### Two consequences of reading every run, both benign but surprising:
### each plan and apply mints a fresh global management token (`vault read
### nomad/config/lease` reports ttl 30m, max_ttl 1h), and Terraform never
### revokes a data-source lease, so `vault-manage-*` tokens accumulate live
### until they age out within the hour.
data "vault_nomad_access_token" "manage" {
  backend = vault_nomad_secret_role.manage.backend
  role    = vault_nomad_secret_role.manage.role
}

provider "nomad" {
  alias     = "manage"
  secret_id = data.vault_nomad_access_token.manage.secret_id
}

### --- the deployer: Nomad --------------------------------------------------

### Nomad ACL policy for the Terraform deployer.
### Scoped to exactly what deploying this repo's nomad_job and
### nomad_dynamic_host_volume resources needs, and no more: no alloc-exec,
### no alloc-node-exec, no list-jobs / read-fs, and no node / agent /
### operator access.
###
### `localstack env` and the `nomad` shim hand this same token to the
### operator, so it also carries read-logs for `nomad alloc logs`. That adds
### no real reach: submit-job already lets it run a job that prints anything.
###
### The host-volume-* capabilities are NAMESPACE capabilities that govern
### managing dynamic host volumes (create/read/delete the volume resource),
### which is what this root's nomad_dynamic_host_volume resources need. They
### are distinct from the `host_volume` mount policy (mount-readonly /
### mount-readwrite), which governs a job mounting a volume — the deployer
### creates volumes but does not mount them, so no mount policy is granted.
###
### `provider = nomad.manage`, not the default provider. Nomad requires a
### `management`-type token to write an ACL Policy at all — no capability
### inside a policy can grant that, so the operator's own session token
### (which `localstack env` deliberately demotes off root/management, per
### its own docstring) 403s here. `nomad.manage` (above) is a
### Vault-brokered, freshly-minted Nomad management token; every other
### ACL-management resource in this root already uses it.
resource "nomad_acl_policy" "deploy" {
  provider    = nomad.manage
  name        = "deploy"
  description = "Least-privilege policy for the Terraform deployer"

  rules_hcl = <<-EOT
    namespace "default" {
      capabilities = [
        "submit-job",
        "read-job",
        # restore-s3 is a parameterized job, run per bucket with
        # `nomad job dispatch`.
        "dispatch-job",
        "read-logs",
        "host-volume-create",
        "host-volume-register",
        "host-volume-read",
        "host-volume-write",
        "host-volume-delete",
      ]
    }

    # Mounting a volume in a job is a separate grant from managing the volume
    # resource above. Every job this deployer submits that mounts a host
    # volume (hermes, loki, prometheus, seaweedfs, grafana, nats, acme,
    # postgres) needs this, and the paired host-volume-* capabilities above
    # are already unscoped across the whole default namespace, so scoping
    # this one by name would only buy a false sense of isolation while
    # guaranteeing the next new or renamed volume 403s here again.
    host_volume "*" {
      capabilities = ["mount-readwrite"]
    }
  EOT
}

### Vault brokers the deployer's Nomad token: `vault read nomad/creds/deploy`
### mints a short-lived client token carrying only the `deploy` policy.
### The mount and its lease TTL are configured in Ansible bootstrap, which
### holds the Nomad management token this engine needs.
resource "vault_nomad_secret_role" "deploy" {
  backend  = "nomad"
  role     = "deploy"
  type     = "client"
  policies = [nomad_acl_policy.deploy.name]
}

### --- the deployer: Consul -------------------------------------------------

### Vault brokers the deployer's Consul token: `vault read consul/creds/deploy`
### mints a short-lived Consul ACL token carrying only the `deploy` policy,
### replacing the static god-mode Consul bootstrap token the deployer uses
### today. Consuming this brokered token in the provider is F8; F6 only stands
### up and proves the brokering path.
###
### The `consul` secrets engine mount, its `config/access` (which holds the
### Consul management token), AND the scoped `deploy` Consul ACL policy are all
### owned by Ansible bootstrap (bootstrap/playbooks/enable_consul_secrets.yml).
### Each requires the Consul management token, which the config-split invariant
### keeps out of Terraform. The pinned vault provider (~>5.3.0) attaches a
### Consul policy to a role only BY NAME via consul_policies; it cannot author
### the policy's rules through Vault. So the policy is created Consul-side in
### Ansible and referenced here by name, and Terraform authenticates to Vault
### only.
###
### ttl/max_ttl (30m/60m, in seconds) bound each minted token's lease; the
### deployer renews within a long run once F8 wires it up.
resource "vault_consul_secret_backend_role" "deploy" {
  backend         = "consul"
  name            = "deploy"
  consul_policies = ["deploy"]
  ttl             = 1800
  max_ttl         = 3600
}

### --- acme -----------------------------------------------------------------

### The write grant.
###
### The shared `nomad-workloads` policy grants a workload only READ on
### secret/data/<ns>/<job_id>/*, so the `acme` job can read its own TransIP
### credential with no help but cannot write the cert to haproxy's prefix.
### This policy adds exactly that one write. A KV2 data write needs no
### secret/metadata/* capability.
resource "vault_policy" "acme_tls_write" {
  name = "acme-tls-write"

  policy = <<-EOT
    path "${var.secret_mount}/data/default/haproxy/tls" {
      capabilities = ["create", "update"]
    }
  EOT
}

### The `jwt-nomad` auth mount, its config, and the default `nomad-workloads`
### role are Ansible-owned (bootstrap/roles/nomad_server/tasks/main.yml). This
### is a SECOND role on that mount, selected per-job via `vault { role }`,
### leaving every other workload on the default role untouched.
###
### token_policies carries BOTH policies deliberately. A Nomad task performs a
### single JWT login and holds a single token, so naming a dedicated role
### REPLACES nomad-workloads rather than adding to it. With only
### acme-tls-write attached, the job could write the cert but could not read
### the TransIP credential it needs to obtain one, and its template would
### block forever.
###
### claim_mappings must mirror the shared role: the nomad-workloads policy is
### templated on identity.entity.aliases.<accessor>.metadata.*, so without
### these mappings its paths resolve to nothing even when attached.
resource "vault_jwt_auth_backend_role" "acme" {
  backend   = "jwt-nomad"
  role_name = "acme"
  role_type = "jwt"

  bound_audiences = ["vault.io"]
  bound_claims = {
    nomad_namespace = "default"
    nomad_job_id    = "acme"
  }

  user_claim              = "/nomad_job_id"
  user_claim_json_pointer = true

  claim_mappings = {
    nomad_namespace = "nomad_namespace"
    nomad_job_id    = "nomad_job_id"
    nomad_task      = "nomad_task"
  }

  token_type             = "service"
  token_policies         = ["nomad-workloads", vault_policy.acme_tls_write.name]
  token_period           = 1800
  token_explicit_max_ttl = 0
}

### --- dash -----------------------------------------------------------------

### Minimal read-only Nomad ACL policy for the dash status backend.
###
### No existing role fits: `nomad-workloads` (every job's default grant) is
### KV-only and carries no Nomad API capability at all
### (bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2).
### `nomad/creds/deploy` grants submit-job and host-volume-* -- write
### capability this read-only status endpoint must never hold.
### `nomad/creds/manage` is a full management token, brokered only through
### an interactive human Vault login (cli/src/localstack_cli/auth/broker.py),
### never usable by a Nomad job's own Workload Identity.
###
### `read-job` and `list-jobs` are exactly what `judge_all()`/`join()`
### need: `job_statuses()` calls `list-jobs`, `job_service_names()` calls
### `read-job` (cli/src/localstack_cli/api/nomad.py). `node { policy =
### "read" }` is `list_nodes()`'s own grant. Nothing else is granted: no
### submit-job, no host-volume-*, no alloc-exec.
resource "nomad_acl_policy" "dash_read" {
  provider    = nomad.manage
  name        = "dash-read"
  description = "Read-only Nomad access for the dash status backend"

  rules_hcl = <<-EOT
    namespace "default" {
      capabilities = [
        "read-job",
        "list-jobs",
      ]
    }

    node {
      policy = "read"
    }
  EOT
}

### The cluster maintainer's diagnostician runs on a board without Vault, where
### nothing could renew a brokered token, so this one does not expire. It reads what
### dash reads. It is copied from Vault (secrets.tf) by
### bootstrap/playbooks/configure_cluster_maintainer.yml.
resource "nomad_acl_token" "cluster_diagnostician" {
  provider = nomad.manage
  name     = "cluster-diagnostician"
  type     = "client"
  policies = [nomad_acl_policy.dash_read.name]
}

### Vault brokers the dash backend's Nomad token: `vault read
### nomad/creds/dash_read` mints a short-lived client token carrying only
### the `dash-read` policy.
resource "vault_nomad_secret_role" "dash_read" {
  backend  = "nomad"
  role     = "dash_read"
  type     = "client"
  policies = [nomad_acl_policy.dash_read.name]
}

### The read grant on that Nomad secrets-engine role. A dynamic Nomad
### credential is read through the same generic `{{ with secret "<path>" }}`
### template syntax as any other Vault secrets engine (see redis.hcl's own
### `{{ with secret "${redis_admin_secret}" }}`), so the dash job's own
### `vault {}` block reads this path directly -- no KV2 copy needed, since
### nothing here is a KV2 value.
resource "vault_policy" "dash_nomad_creds_read" {
  name = "dash-nomad-creds-read"

  policy = <<-EOT
    path "nomad/creds/dash_read" {
      capabilities = ["read"]
    }
  EOT
}

### A dedicated role on the shared `jwt-nomad` mount, selected via
### `vault { role = "dash" }` on the dash job. Same shape as
### `vault_jwt_auth_backend_role.acme` and `.redis_cache`, both in this
### file. token_policies carries BOTH policies
### deliberately: naming a dedicated role REPLACES `nomad-workloads`
### rather than adding to it, and the dash job needs both its own KV
### prefix (none today, but the default grant costs nothing to keep) and
### this new Nomad-credential read.
resource "vault_jwt_auth_backend_role" "dash" {
  backend   = "jwt-nomad"
  role_name = "dash"
  role_type = "jwt"

  bound_audiences = ["vault.io"]
  bound_claims = {
    nomad_namespace = "default"
    nomad_job_id    = "dash"
  }

  user_claim              = "/nomad_job_id"
  user_claim_json_pointer = true

  claim_mappings = {
    nomad_namespace = "nomad_namespace"
    nomad_job_id    = "nomad_job_id"
    nomad_task      = "nomad_task"
  }

  token_type             = "service"
  token_policies         = ["nomad-workloads", vault_policy.dash_nomad_creds_read.name]
  token_period           = 1800
  token_explicit_max_ttl = 0
}

### --- alloy: the node's allocations ----------------------------------------

### The nomad-allocs task in the alloy job lists its node's allocations, so
### Alloy can label each log line with its Nomad job. It asks the Task API
### socket with its own workload identity, so nothing is brokered: Nomad
### attaches this policy to that one task's identity. GET /v1/allocations needs
### read-job. The request's filter narrows it to the node, not the grant.
resource "nomad_acl_policy" "alloy_nomad_allocs" {
  provider    = nomad.manage
  name        = "alloy-nomad-allocs"
  description = "Lets the alloy job's nomad-allocs task list allocations"

  job_acl {
    namespace = "default"
    job_id    = "alloy"
    group     = "alloy"
    task      = "nomad-allocs"
  }

  rules_hcl = <<-EOT
    namespace "default" {
      capabilities = ["read-job"]
    }
  EOT
}

resource "nomad_acl_policy" "macbook_nomad_allocs" {
  provider    = nomad.manage
  name        = "macbook-nomad-allocs"
  description = "Lets the macbook-observability job's nomad-allocs task list allocations"

  job_acl {
    namespace = "default"
    job_id    = "macbook-observability"
    group     = "observability"
    task      = "nomad-allocs"
  }

  rules_hcl = <<-EOT
    namespace "default" {
      capabilities = ["read-job"]
    }
  EOT
}

### --- redis cache consumers ------------------------------------------------

### One `vault_policy` and one `jwt_auth_backend_role` per consumer, keyed off
### `local.redis_cache_consumers` in database.tf, where the engine and the
### matching `database_secret_backend_role` live.
resource "vault_policy" "redis_cache_read" {
  for_each = local.redis_cache_consumers
  name     = "redis-cache-read-${each.key}"

  policy = <<-EOT
    path "redis/creds/cache-${each.key}" {
      capabilities = ["read"]
    }
  EOT
}

### The `jwt-nomad` auth mount, its config, and the default `nomad-workloads`
### role are Ansible-owned (bootstrap/roles/nomad_server/tasks/main.yml).
### This is a per-consumer role on that mount, selected via `vault { role =
### "redis-cache-<job>" }` — same pattern as `vault_jwt_auth_backend_role.acme`
### above, bound to exactly one `nomad_job_id`, not a namespace-wide
### claim.
###
### token_policies carries BOTH policies deliberately, per the one-token
### rule (docs/explanation/workload-identity.md): naming a dedicated role REPLACES
### `nomad-workloads` rather than adding to it, so a caller that also needs
### its own KV secrets must keep that policy attached too.
resource "vault_jwt_auth_backend_role" "redis_cache" {
  for_each  = local.redis_cache_consumers
  backend   = "jwt-nomad"
  role_name = "redis-cache-${each.key}"
  role_type = "jwt"

  bound_audiences = ["vault.io"]
  bound_claims = {
    nomad_namespace = "default"
    nomad_job_id    = each.key
  }

  user_claim              = "/nomad_job_id"
  user_claim_json_pointer = true

  claim_mappings = {
    nomad_namespace = "nomad_namespace"
    nomad_job_id    = "nomad_job_id"
    nomad_task      = "nomad_task"
  }

  token_type             = "service"
  token_policies         = ["nomad-workloads", vault_policy.redis_cache_read[each.key].name]
  token_period           = 1800
  token_explicit_max_ttl = 0
}

### --- postgres engine consumers ----------------------------------------------

### Jobs that log in to Postgres as a user Vault mints per lease. The engine,
### its connection and the database role per job are in the APPLICATIONS root's
### database.tf, because only that root can create the engine's admin role
### (draft ADR 0060); the policy and JWT role stay here with every other one.
### That root's `local.postgres_dynamic_consumers` must name the same jobs, and
### a test checks it. Apply this root first: a job whose JWT role is missing
### cannot log in to Vault.
locals {
  postgres_dynamic_consumers = toset(["agentgateway"])
}

### Read on the job's own creds path only. The path is a literal because the
### mount is in the other root; Vault accepts a policy before its path exists.
resource "vault_policy" "postgres_creds" {
  for_each = local.postgres_dynamic_consumers
  name     = "postgres-creds-${each.key}"

  policy = <<-EOT
    path "postgres/creds/${each.key}" {
      capabilities = ["read"]
    }
  EOT
}

### Same shape as `redis_cache` above, per ADR 0006: bound to one job, and
### token_policies keeps nomad-workloads because naming a role replaces it,
### and the job still reads its own KV secrets.
resource "vault_jwt_auth_backend_role" "postgres" {
  for_each  = local.postgres_dynamic_consumers
  backend   = "jwt-nomad"
  role_name = "postgres-${each.key}"
  role_type = "jwt"

  bound_audiences = ["vault.io"]
  bound_claims = {
    nomad_namespace = "default"
    nomad_job_id    = each.key
  }

  user_claim              = "/nomad_job_id"
  user_claim_json_pointer = true

  claim_mappings = {
    nomad_namespace = "nomad_namespace"
    nomad_job_id    = "nomad_job_id"
    nomad_task      = "nomad_task"
  }

  token_type             = "service"
  token_policies         = ["nomad-workloads", vault_policy.postgres_creds[each.key].name]
  token_period           = 1800
  token_explicit_max_ttl = 0
}

### --- agentgateway -----------------------------------------------------------

### Each caller may mint its own agentgateway token (oidc.tf) and no other.
resource "vault_policy" "agentgateway_token" {
  for_each = vault_identity_oidc_role.agentgateway

  name = each.value.name

  policy = <<-EOT
    path "identity/oidc/token/${each.value.name}" {
      capabilities = ["read"]
    }
  EOT
}

### The role a job's `llm-token-proxy` sidecar logs in with. Bound to that task,
### so no other task of the job can mint the token, and without nomad-workloads,
### because the sidecar reads no KV secret.
resource "vault_jwt_auth_backend_role" "agentgateway_caller" {
  for_each = var.vault_agentgateway_jobs

  backend   = "jwt-nomad"
  role_name = "agentgateway-${each.key}"
  role_type = "jwt"

  bound_audiences = ["vault.io"]
  bound_claims = {
    nomad_namespace = "default"
    nomad_job_id    = each.key
    nomad_task      = "llm-token-proxy"
  }

  user_claim              = "/nomad_job_id"
  user_claim_json_pointer = true

  claim_mappings = {
    nomad_namespace = "nomad_namespace"
    nomad_job_id    = "nomad_job_id"
    nomad_task      = "nomad_task"
  }

  token_type             = "service"
  token_policies         = [vault_policy.agentgateway_token[each.key].name]
  token_period           = 1800
  token_explicit_max_ttl = 0
}

### --- OpenViking workload identity -------------------------------------------

### A job reaches OpenViking by minting a Vault identity token for itself, not
### by holding a key. One policy and one JWT role per job, because the identity
### token's account is a literal in its own role (oidc.tf) and the ACL is the
### only thing stopping another caller minting a token for someone else's
### account.
###
### The read is scoped to that job's own role path, never to
### `identity/oidc/token/*`: a wildcard would let any workload holding it mint
### as any account this cluster maps.
resource "vault_policy" "openviking_workload" {
  for_each = var.vault_openviking_workloads

  name = "openviking-workload-${each.key}"

  policy = <<-EOT
    path "identity/oidc/token/${vault_identity_oidc_role.openviking_workload[each.key].name}" {
      capabilities = ["read"]
    }
  EOT
}

### token_policies carries BOTH, per the one-token rule recorded above: a task
### performs a single JWT login and holds a single token, so naming a dedicated
### role REPLACES `nomad-workloads` rather than adding to it. Dropping it here
### would take away the job's ordinary KV reads.
###
### claim_mappings mirror the shared role for the same reason acme's do: the
### nomad-workloads policy is templated on the alias metadata these produce.
resource "vault_jwt_auth_backend_role" "openviking_workload" {
  for_each = var.vault_openviking_workloads

  backend   = "jwt-nomad"
  role_name = each.key
  role_type = "jwt"

  bound_audiences = ["vault.io"]
  bound_claims = {
    nomad_namespace = "default"
    nomad_job_id    = each.key
  }

  user_claim              = "/nomad_job_id"
  user_claim_json_pointer = true

  claim_mappings = {
    nomad_namespace = "nomad_namespace"
    nomad_job_id    = "nomad_job_id"
    nomad_task      = "nomad_task"
  }

  token_type     = "service"
  token_policies = ["nomad-workloads", vault_policy.openviking_workload[each.key].name]

  # Both siblings on this mount set these, and so does the Ansible-owned
  # default role. Without them the token is not periodic and is capped by the
  # system max TTL instead of renewing for the life of the alloc, which the
  # task only survives because something else restarts it.
  token_period           = 1800
  token_explicit_max_ttl = 0
}

### --- GitHub Actions callers -------------------------------------------------

### The lab-auth action (.github/actions/lab-auth) logs in here with the
### calling job's GitHub OIDC token. The action is public, so these roles are
### the whole gate: one per `var.vault_ci_callers` entry, bound on the four
### claims that pin a caller to one workflow file on one branch in one GitHub
### Environment, and `hermes_event` below for every repository. Nothing binds
### on `sub`, because repositories created after mid-2026 put immutable numeric
### IDs in it.
resource "vault_jwt_auth_backend" "github" {
  path               = "jwt-github"
  type               = "jwt"
  description        = "GitHub Actions OIDC tokens, for the lab-auth action"
  oidc_discovery_url = "https://token.actions.githubusercontent.com"
  bound_issuer       = "https://token.actions.githubusercontent.com"
}

### An `ov_sync` caller may mint its own identity token for SeaweedFS
### (vault_identity_oidc_role.ci_ov_sync, oidc.tf) and nothing else. The path
### is that caller's role, never `identity/oidc/token/*`, which would let one
### repository mint a token claiming another's prefix.
resource "vault_policy" "ci_ov_sync" {
  for_each = vault_identity_oidc_role.ci_ov_sync

  name = "ci-ov-sync-${each.key}"

  policy = <<-EOT
    path "identity/oidc/token/${each.value.name}" {
      capabilities = ["read"]
    }
  EOT
}

### token_policies is Vault's default policy, plus the caller's ov-sync token
### and agentgateway token policies when it has them. A caller that
### needs another path gets its own policy attached here by the ticket that needs
### it.
###
### An `any_ref` caller drops `ref` and matches by glob, so `@refs/*` pins
### the workflow file on every ref while the other values still match whole
### (ADR 0040). It still cannot stop a branch that edits the workflow file
### itself, so anyone who can push to that repository gets what its policies
### grant.
resource "vault_jwt_auth_backend_role" "github_ci" {
  for_each = var.vault_ci_callers

  backend   = vault_jwt_auth_backend.github.path
  role_name = each.key
  role_type = "jwt"

  bound_audiences   = ["vault.io"]
  bound_claims_type = each.value.any_ref ? "glob" : "string"
  bound_claims = each.value.any_ref ? {
    repository   = each.value.repository
    environment  = each.value.environment
    workflow_ref = "${each.value.repository}/.github/workflows/${each.value.workflow}@refs/*"
    } : {
    repository   = each.value.repository
    ref          = each.value.ref
    environment  = each.value.environment
    workflow_ref = "${each.value.repository}/.github/workflows/${each.value.workflow}@${each.value.ref}"
  }

  user_claim = "repository"

  token_policies = concat(
    ["default"],
    each.value.ov_sync ? [vault_policy.ci_ov_sync[each.key].name] : [],
    each.value.agentgateway ? [vault_policy.agentgateway_token[each.key].name] : [],
  )
  token_ttl     = 300
  token_max_ttl = 600
}

### .github/workflows/hermes-event.yaml sends an issue's event to Hermes, for every
### repository that calls it. `job_workflow_ref` names the called file wherever the
### caller is, so this role needs no entry for each repository: a copy, a branch or
### another workflow has another value. The ids keep out forks and everyone else who
### may set a label (ADR 0087).
resource "vault_policy" "hermes_event" {
  name = "hermes-event"

  policy = <<-EOT
    path "${var.secret_mount}/data/default/hermes/github-triage" {
      capabilities = ["read"]
    }
  EOT
}

resource "vault_jwt_auth_backend_role" "hermes_event" {
  backend   = vault_jwt_auth_backend.github.path
  role_name = "hermes-event"
  role_type = "jwt"

  bound_audiences   = ["vault.io"]
  bound_claims_type = "string"
  bound_claims = {
    repository_owner_id = "8079803"
    actor_id            = "8079803"
    environment         = "lab"
    job_workflow_ref    = "JasperHG90/localstack/.github/workflows/hermes-event.yaml@refs/heads/main"
  }

  user_claim = "repository"

  token_policies = ["default", vault_policy.hermes_event.name]
  token_ttl      = 300
  token_max_ttl  = 600
}

### --- GitHub App tokens ------------------------------------------------------

### vault-plugin-secrets-github mints 1-hour installation tokens for the
### operator's GitHub App. Ansible puts the binary in Vault's plugin_directory
### (vault_server role); this registers it by the same pinned SHA-256.
### The App's id and private key go to `github/config` from
### scripts/github_app_create.py, never through Terraform, so the key stays out
### of state (.okf/practices/terraform-write-only-credentials.md).
###
### Lease settings stay at the mount's defaults. Each token read is a
### non-renewable lease that Vault revokes at GitHub when it ends, so capping
### it kills the token early (spike:hermes-github-app-tokens/6).
resource "vault_plugin" "github" {
  type    = "secret"
  name    = "vault-plugin-secrets-github"
  command = "vault-plugin-secrets-github"
  version = "v2.4.0"
  sha256  = var.vault_github_plugin_sha256
}

resource "vault_mount" "github" {
  path        = "github"
  type        = vault_plugin.github.name
  description = "GitHub App installation tokens (vault-plugin-secrets-github)"
}

### Hermes's permissions: work in existing repositories, pull requests,
### workflow runs and issues. No administration, so no repository creation,
### and no workflows, so no edits under .github/workflows.
resource "vault_generic_endpoint" "github_permissionset_hermes" {
  count = var.github_app_installation_id == null ? 0 : 1

  path                 = "${vault_mount.github.path}/permissionset/hermes"
  ignore_absent_fields = true
  disable_read         = true

  data_json = jsonencode({
    installation_id = var.github_app_installation_id
    permissions = {
      contents      = "write"
      pull_requests = "write"
      actions       = "write"
      issues        = "write"
      metadata      = "read"
    }
  })
}

### Only the named set, never the bare `github/token`, which mints whatever
### permissions the caller asks for.
resource "vault_policy" "github_token_hermes" {
  count = var.github_app_installation_id == null ? 0 : 1

  name = "github-token-hermes"

  policy = <<-EOT
    path "github/token/hermes" {
      capabilities = ["read"]
    }
  EOT
}

### The one Vault role that can mint hermes's GitHub tokens, bound to the
### refresher task alone through the nomad_task claim. Every task in a Nomad
### job logs in with its own workload identity, so hermes's other tasks keep
### the `hermes` role and cannot use this one. No `nomad-workloads`: the
### refresher renders no templates and reads nothing else.
resource "vault_jwt_auth_backend_role" "hermes_github" {
  count = var.github_app_installation_id == null ? 0 : 1

  backend   = "jwt-nomad"
  role_name = "hermes-github"
  role_type = "jwt"

  bound_audiences = ["vault.io"]
  bound_claims = {
    nomad_namespace = "default"
    nomad_job_id    = "hermes"
    nomad_task      = "github-token-refresher"
  }

  user_claim              = "/nomad_job_id"
  user_claim_json_pointer = true

  claim_mappings = {
    nomad_namespace = "nomad_namespace"
    nomad_job_id    = "nomad_job_id"
    nomad_task      = "nomad_task"
  }

  token_type             = "service"
  token_policies         = [vault_policy.github_token_hermes[0].name]
  token_period           = 1800
  token_explicit_max_ttl = 0
}
