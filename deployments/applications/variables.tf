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

variable "bifrost_unmonitored_keys" {
  description = "Bifrost provider keys the OpenObserve key-health panel skips, as a regex alternation without the ollama- prefix (for example \"a|b\"). Set in vars/prod.tfvars, which git ignores, so the key names stay out of the public repo. Same value as the infrastructure root's."
  type        = string
}
