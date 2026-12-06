variable "secret_mount" {
  description = "The mount path for the Vault KV secret engine"
  type        = string
}

variable "gcp_project" {
  description = "GCP project ID for backup infrastructure"
  type        = string
}

variable "gcs_backup_bucket" {
  description = "GCS bucket name for off-site backups"
  type        = string
}

variable "telegram_alert_chat_id" {
  description = <<-EOT
    Telegram chat that receives Grafana alerts. The value is the operator's own
    numeric user ID, which is also the id of their private chat with
    OrangeClusterAlertBot, so it survives a bot swap unchanged.

    It is that bot's entire outbound scope: Grafana writes to this chat and no
    other, so nobody else receives an alert. Inbound is not scoped here at all,
    because nothing reads the bot's updates. See "Where alerts go" in
    docs/reference/monitoring.md.
  EOT
  type        = string
  default     = "10650075"
}

variable "acme_domain" {
  description = "Lab zone the ACME wildcard covers. lego is asked for both *.<domain> and <domain>, since a wildcard does not match the bare name."
  type        = string
  default     = "lab.orangecluster.nl"
}

variable "acme_email" {
  description = "Registration address for the Let's Encrypt ACME account (expiry notices)."
  type        = string
  default     = "jasperginn@gmail.com"
}

variable "acme_server" {
  description = <<-EOT
    ACME directory URL. Production, since the staging gate has been cleared:
    the job was run twice against the staging endpoint and lego reported
    "Skip renewal" with an unchanged certificate serial, proving it does not
    re-issue on every run. That mattered because Let's Encrypt allows only 5
    certificates per exact identifier set per 7 days, and an over-issuing job
    locks out issuance for a week.

    Point this back at https://acme-staging-v02.api.letsencrypt.org/directory
    to test changes to the job. State is namespaced by environment, so the two
    keep separate accounts and certificates and a staging leaf can never
    satisfy a production run's not-due check.
  EOT
  type        = string
  default     = "https://acme-v02.api.letsencrypt.org/directory"
}

variable "vault_issuer_host" {
  description = "Host the Vault OIDC provider advertises as its issuer. Baked into every issued token and into each consumer's client config, so changing it later means re-issuing everywhere. Uses the edge hostname, not the backend IP, so it survives a backend change."
  type        = string
  default     = "vault.lab.orangecluster.nl"
}

variable "vault_operator_username" {
  description = "Username for the human userpass account whose entity OIDC assignments gate on. The password is generated and written to Vault KV2; it is never set here."
  type        = string
  default     = "operator"
}

variable "vault_operator_email" {
  description = "Email address published as the operator entity's `email` claim. Grafana refuses an SSO login whose resolved email is empty, so this is load-bearing rather than descriptive."
  type        = string
  default     = "jasperginn@gmail.com"
}

variable "vault_operator_ov_identity" {
  description = "The operator's OpenViking identity: which account, and which user inside it. Two values because they differ. The account is `lab`, which everyone shared before OV2 split them; OV2 created the per-person accounts and migrated nothing, so the content is still in `lab`. The user is `jasper`, because the tree is at `lab/user/jasper` and there is no `lab/user/lab`. Neither is the Vault entity name: that entity is a cluster-admin identity and these are data identities."
  type = object({
    account = string
    user    = string
  })
  default = {
    account = "lab"
    user    = "jasper"
  }
}

variable "vault_openviking_consumers" {
  description = "People who use OpenViking and nothing else on this cluster, keyed by username. Each gets a userpass login, an entity carrying `ov_account`, and membership of the `openviking-user` group, whose policy grants exactly one Vault path. They are in no other group, so no Grafana, no Nomad UI and no localstack CLI. The key is the username and the entity name. The account and user are separate because they differ: everyone shares the `lab` account, and the user inside it is what isolates one person's tree from another's while `viking://resources` stays common. `email` is optional and only feeds the OIDC provider's `email` scope, which a consumer has no client to use."
  type = map(object({
    account = string
    user    = string
    email   = optional(string)
  }))
  default = {}
}

variable "oidc_smoke_redirect_uris" {
  description = "Redirect URIs for F2's throwaway smoke-test OIDC client. A placeholder is fine: the client exists to prove the issuer completes an auth-code flow, not to serve a real app. Consumer tickets set their own. WARNING: the default hardcodes the issuer host, because Terraform forbids interpolation in a default. Change vault_issuer_host and this must be changed with it, or the redirect silently stops matching."
  type        = list(string)
  default     = ["https://vault.lab.orangecluster.nl/ui/vault/auth/oidc/oidc/callback"]
}

variable "vault_openviking_workloads" {
  description = "Nomad jobs that reach OpenViking, keyed by job id. The key IS the alias name Vault's jwt-nomad mount creates, because that role sets `user_claim = /nomad_job_id`. The value is the account and the user the job writes as: hermes gets `lab`/`jasper`, its principal's tree, because OpenViking grants no cross-user read and an assistant with its own user could not see the scope it works for. Each entry mints one identity-token role (oidc.tf) whose read is granted by one policy on that job's own JWT role (machine_roles.tf)."
  type = map(object({
    account = string
    user    = string
  }))
  default = {
    hermes = {
      account = "lab"
      user    = "jasper"
    }
    # The Leo transcript consumer (talat-webhook-parser). Writes into
    # viking://user/jasper/resources/leo/..., so it needs jasper's tree for the
    # same reason hermes does: OpenViking grants no cross-user write, and the
    # transcripts belong to the person, not the job.
    leo-consumer = {
      account = "lab"
      user    = "jasper"
    }
    # Syncs repo docs from the ov-sync bucket into
    # viking://user/jasper/resources/projects/<repo>/, so it writes as jasper.
    ov-sync-consumer = {
      account = "lab"
      user    = "jasper"
    }
  }
}

variable "vault_ci_callers" {
  description = "GitHub Actions workflows that may log in to Vault through the lab-auth action (.github/actions/lab-auth), keyed by Vault role name. Each entry mints one `jwt-github` role (machine_roles.tf) bound to all four values, so one repository, one branch, one GitHub Environment and one workflow file, except an `any_ref` entry (below), which drops the branch. `workflow` is the file name under .github/workflows. Every value is matched exactly: a role bound only on repository and ref would also accept a token from any other workflow on that branch, such as one that runs an agent on issue text. `ov_sync = true` lets the caller write the repository's own `<owner>/<repo>/` prefix of the ov-sync bucket through the openviking-sync action: it mints a Vault identity-token role `ci-<key>` (oidc.tf), a policy that reads only that role's token path (machine_roles.tf), and a SeaweedFS role and policy `ci-<key>` (local.seaweedfs_iam in services.tf). `any_ref = true` replaces `ref`: the role matches by glob and accepts the workflow file on any ref, for a job that runs on pull requests. Give it only to a caller whose role grants something that is safe on an unmerged branch. `mlflow_user` lets the caller mint a one-hour MLflow identity token for that user: it mints an identity-token role `ci-mlflow-<key>` (oidc.tf) and a policy that reads only its path (machine_roles.tf)."
  type = map(object({
    repository  = string
    ref         = optional(string)
    any_ref     = optional(bool, false)
    environment = string
    workflow    = string
    ov_sync     = optional(bool, false)
    mlflow_user = optional(string)
  }))
  validation {
    condition     = alltrue([for caller in var.vault_ci_callers : caller.any_ref == (caller.ref == null)])
    error_message = "Each caller sets exactly one of `ref` and `any_ref = true`."
  }
  default = {
    localstack-lab-auth-check = {
      repository  = "JasperHG90/localstack"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "lab-auth-check.yaml"
    }
    localstack-openviking-sync = {
      repository  = "JasperHG90/localstack"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    loop-engineering-harness-openviking-sync = {
      repository  = "JasperHG90/loop-engineering-harness"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    # Runs on pull requests, so it cannot bind one ref. Its role grants only
    # a one-hour MLflow token for its own user (ADR 0040).
    kmctl-knowledge-audit = {
      repository  = "JasperHG90/kmctl"
      any_ref     = true
      environment = "lab"
      workflow    = "knowledge-audit.yml"
      mlflow_user = "kmctl-ci@mlflow.lab"
    }
    kmctl-openviking-sync = {
      repository  = "JasperHG90/kmctl"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    # Lowercase key for JasperHG90/Leo: Vault lowercases policy names, so a
    # capital here would leave ci-ov-sync-<key> drifting on every plan.
    leo-openviking-sync = {
      repository  = "JasperHG90/Leo"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    openviking_extensions-openviking-sync = {
      repository  = "JasperHG90/openviking_extensions"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    skills-openviking-sync = {
      repository  = "JasperHG90/skills"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
    }
    pytest-linemap-openviking-sync = {
      repository  = "JasperHG90/pytest-linemap"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    arreios-openviking-sync = {
      repository  = "JasperHG90/arreios"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    toiminnot-openviking-sync = {
      repository  = "JasperHG90/toiminnot"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
    }
    devcontainers-openviking-sync = {
      repository  = "JasperHG90/devcontainers"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
    }
    shakedown-openviking-sync = {
      repository  = "JasperHG90/shakedown"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    embark-openviking-sync = {
      repository  = "JasperHG90/embark"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    convert-openviking-sync = {
      repository  = "JasperHG90/convert"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
    clx-openviking-sync = {
      repository  = "JasperHG90/clx"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
    }
    data-platform-serious-game-openviking-sync = {
      repository  = "JasperHG90/data-platform-serious-game"
      ref         = "refs/heads/main"
      environment = "lab"
      workflow    = "openviking-sync.yaml"
      ov_sync     = true
    }
  }
}

variable "bifrost_unmonitored_keys" {
  description = "Bifrost provider keys the key-health alert and panel skip, as a regex alternation without the ollama- prefix (for example \"a|b\"). Set in vars/prod.tfvars, which git ignores, so the key names stay out of the public repo."
  type        = string
}
