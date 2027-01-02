variable "secret_mount" {
  description = "The mount path for the Vault KV secret engine"
  type        = string
}

variable "hermes_email_address" {
  description = "Gmail mailbox Hermes uses to send and receive mail (EMAIL_ADDRESS)"
  type        = string
}

variable "hermes_digest_email" {
  description = "Recipient address for the Hermes weekly-digest cron"
  type        = string
}

variable "telegram_allowed_users" {
  description = "Telegram numeric user ID authorised to interact with the Hermes bot (also used as the home channel)"
  type        = string
}

variable "telegram_alert_chat_id" {
  description = "Telegram chat that receives OpenObserve alerts. Same value as the infrastructure root's, where its description says why it is the operator's own user ID."
  type        = string
}

variable "agentgateway_callers" {
  description = "Callers that reach agentgateway with a Vault identity token, keyed by the token's `gateway_caller` claim, which the infrastructure root's `agentgateway-<key>` role sets (oidc.tf). The value is the models each may use: a full name such as `ollama/gemma4:31b`, or a provider with its slash, such as `ollama/`, for all of its models, new ones included."
  type        = map(list(string))
  default = {
    hermes                = ["embark/", "gemini/", "local/", "ollama/"]
    kmctl-knowledge-audit = ["ollama/deepseek-v4.1-flash:1214"]
    kmctl-release         = ["ollama/deepseek-v4.1-flash"]
    llm-guard             = ["local/d1-2B-MLX-4bit"]
    openobserve           = ["gemini/gemini-decision-1", "local/d1-2B-MLX-4bit", "ollama/", "typesafe/"]
    openviking            = ["embark/", "ollama/"]
    operator              = ["embark/", "gemini/", "local/", "ollama/", "typesafe/"]
  }
}

variable "hermes_a2a_callers" {
  description = "Agents that may send Hermes tasks over A2A, by the `gateway_caller` name in their Vault token, so each must also be in `agentgateway_callers`. A caller gets what a Telegram chat with Hermes gets: its tools and its saved memory."
  type        = set(string)
  default     = ["operator"]

  # With no token to check, Hermes serves anyone on its node without a login.
  validation {
    condition     = length(var.hermes_a2a_callers) > 0
    error_message = "Name at least one caller. To turn A2A off, set gateway.platforms.a2a.enabled to false in services/hermes/config.yaml."
  }
  validation {
    condition     = alltrue([for name in var.hermes_a2a_callers : can(regex("^[a-z0-9-]+$", name))])
    error_message = "A caller's name may hold lowercase letters, digits and dashes."
  }
}

variable "hermes_push_branches" {
  description = "What code in Hermes's sandboxes may push to, in every public repository of the operator. An entry that ends in `/` allows each name below it, and any other entry allows that one name. An entry is a branch, or a full name that starts with `refs/`. `loopctl state push` needs both `loop-state` and `refs/loop-landed/`. Hermes builds GitHub issues on `hermes/issue-N`, so it needs `hermes/`."
  type        = list(string)
  default     = ["hermes/", "loop-state", "refs/loop-landed/"]

  validation {
    condition     = length(var.hermes_push_branches) > 0
    error_message = "Name at least one branch."
  }
  validation {
    condition = alltrue([
      for name in var.hermes_push_branches :
      can(regex("^[A-Za-z0-9_][A-Za-z0-9._-]*(/[A-Za-z0-9_][A-Za-z0-9._-]*)*/?$", name)) && !strcontains(name, "..")
    ])
    error_message = "An entry is a branch such as `loop-state`, a prefix such as `hermes/`, or a full name such as `refs/loop-landed/`, in letters, digits, dots, dashes and underscores."
  }
}

variable "agentgateway_virtual_keys" {
  description = "Callers that cannot get a Vault token, each with the models its key may use (`*` is a wildcard). Each key is made here and written to Vault at `default/agentgateway/keys/<name>`."
  type        = map(list(string))
  default = {
    cluster-analyst       = ["ollama/deepseek-v4.1-flash:1214", "embark/embedding"]
    cluster-diagnostician = ["ollama/deepseek-v4.1-flash:1214", "embark/embedding"]
    cluster-maintainer    = ["ollama/deepseek-v4.1-flash:1214"]
    cluster-orchestrator  = ["ollama/deepseek-v4.1-flash:1214"]
    hermes-approvals      = ["ollama/clef:27b"]
    leo                   = ["local/*", "ollama/*"]
    local-dev             = ["local/*", "ollama/*", "typesafe/*"]
  }
}

variable "cluster_maintainer_a2a_callers" {
  description = "Who may call the cluster maintainer's agents over A2A through agentgateway, per program, by the `gateway_caller` name in their Vault token, so each must also be in `agentgateway_callers`. The name `agent` stands for every other caller in `agentgateway_callers`, and lets them all in. The diagnostician gives anyone but `operator` the cause and the next step only, and takes nothing but alerts from `openobserve`. The orchestrator gives anyone but `operator` the maintainer's last report, and lets `hermes` start a check or an update. The analyst reads the AI traces, which hold every caller's prompts, so beside `operator` only `hermes` may ask it, and Hermes's own guard lets only the operator's Telegram messages do so."
  type        = map(set(string))
  default = {
    analyst       = ["hermes", "operator"]
    diagnostician = ["hermes", "openobserve", "operator"]
    orchestrator  = ["agent", "hermes", "operator"]
  }
}
