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
    hermes            = ["embark/", "gemini/", "local/", "ollama/"]
    localstack-claude = ["ollama/deepseek-v4.1-flash"]
    openobserve       = ["ollama/"]
    openviking        = ["embark/", "ollama/"]
    operator          = ["embark/", "gemini/", "local/", "ollama/", "typesafe/"]
  }
}

variable "agentgateway_virtual_keys" {
  description = "Callers that cannot get a Vault token, each with the models its key may use (`*` is a wildcard). Each key is made here and written to Vault at `default/agentgateway/keys/<name>`."
  type        = map(list(string))
  default = {
    # kmctl's audit and release jobs, until that repository mints a token.
    # A GitHub secret holds it, so it names its models.
    kmctl-ci = ["ollama/deepseek-v4.1-flash", "ollama/gemma4:31b", "ollama/inkling-2-small"]
    leo      = ["ollama/*"]
  }
}
