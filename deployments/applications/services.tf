data "consul_service" "seaweedfs" {
  name       = "seaweedfs"
  datacenter = "localstack"
}

data "consul_service" "postgres" {
  name       = "postgres-db"
  datacenter = "localstack"
}

ephemeral "vault_kv_secret_v2" "seaweedfs_admin" {
  mount = var.secret_mount
  name  = "default/seaweedfs/admin"
}

ephemeral "vault_kv_secret_v2" "postgres_admin" {
  mount = var.secret_mount
  name  = "default/postgres/localstack"
}

locals {
  ### Vault's `lab` OIDC provider, for HUMAN logins. Byte-identical to what
  ### Vault advertises and to the issuer in the human's client config, or
  ### provider selection by `iss` fails.
  vault_oidc_issuer = "https://vault.lab.orangecluster.nl/v1/identity/oidc/provider/lab"

  ### Dex's issuer, which OpenObserve also uses for its own token and key
  ### calls, so they loop through the edge (spike:openobserve-enterprise/11).
  ### The infrastructure root's Vault client for Dex holds the callback below
  ### it; nothing links the two roots but this string.
  dex_issuer = "https://dex.lab.orangecluster.nl/dex"

  ### Must be in Dex's static client and in OpenObserve's O2_DEX_REDIRECT_URL.
  openobserve_dex_redirect_url = "https://openobserve.lab.orangecluster.nl/config/redirect"
}

### The cross-root channel: the Hermes dashboard's public client is created in
### the infrastructure root, and this reads its client_id back by static name,
### with no remote-state link. A public client returns an empty client_secret
### rather than erroring. Apply the infrastructure root first: this read fails
### until that client exists.
data "vault_identity_oidc_client_creds" "hermes_dashboard" {
  name = "hermes-dashboard"
}

### Firewall rules for application services
locals {
  firewall_rules = {
    # ov-dash on orangepi4a, in the room phoenix left. Single caller: .30 is
    # HAProxy, which is the only way to this dashboard. Its own host is absent
    # deliberately -- orangepi4a's Consul agent checks the service at a
    # locally-assigned address, and ufw's before-input accepts `-i lo`
    # unconditionally, so that check never reaches these rules.
    #
    # No rule is needed in the other direction. ov-dash dials OpenViking on
    # 192.168.2.50:1933, and the openviking entry below now admits .29.
    ov_dash = {
      host     = "192.168.2.29"
      ssh_user = "orangepi"
      rules    = ["allow from 192.168.2.30 to any port 4182 proto tcp"]
    }
    # OpenObserve on orangepi4a: UI and OTLP/HTTP ingest on one port. No
    # proxy sits in front of it: HAProxy on .30 reaches it directly and it
    # signs people in itself. Alloy is a system job that exports logs and traces here from
    # every node, so each node address must stay on this list; dropping one
    # stops that node's logs silently. .30 is also HAProxy's node.
    openobserve = {
      host     = "192.168.2.29"
      ssh_user = "orangepi"
      rules = [
        "allow from 192.168.2.30 to any port 5080 proto tcp",
        "allow from 192.168.2.29 to any port 5080 proto tcp",
        "allow from 192.168.2.46 to any port 5080 proto tcp",
        "allow from 192.168.2.47 to any port 5080 proto tcp",
        "allow from 192.168.2.50 to any port 5080 proto tcp",
        "allow from 192.168.2.32 to any port 5080 proto tcp",
      ]
    }
    # embark on jetson-orin-nano. Three named callers, not the cluster: embark
    # is reached through agentgateway (`embark/embedding`), so radxa is the only
    # node that dials the model routes and a direct consumer would have to be
    # added here on purpose. jetson-orin-nano admits itself because its own
    # Consul agent runs the health check against this address. .47 is
    # Prometheus scraping /metrics, which serves without a credential
    # (EMBARK_AUTH__GUARD_METRICS in services/embark.hcl), so this list is
    # what stands in front of it -- but these rules only ADD, and a wider rule
    # for port 8000 would outrank every one of them. A removed job left such a
    # rule on this host and port once (see the comment above null_resource.firewall);
    # it was gone when checked on 2026-11-24.
    embark = {
      host     = "192.168.2.46"
      ssh_user = "localstack"
      rules = [
        "allow from 192.168.2.50 to any port 8000 proto tcp",
        "allow from 192.168.2.46 to any port 8000 proto tcp",
        "allow from 192.168.2.47 to any port 8000 proto tcp",
      ]
    }
    # OCI registry on ubuntu (rpi4b). Single-caller shape: only HAProxy on
    # firebat dials it, because podman and docker refuse a plain-HTTP
    # registry and no node manages registries.conf, so the edge is the only
    # way in. Port 5001 is the unauthenticated debug/health listener and is
    # deliberately absent: ubuntu's own Consul agent checks it over
    # loopback, so nothing off-node should reach it.
    registry = {
      host     = "192.168.2.47"
      ssh_user = "raspberry"
      rules    = ["allow from 192.168.2.30 to any port 5000 proto tcp"]
    }
    # Dex on ubuntu. Single caller: every browser and OpenObserve itself reach
    # it through dex.lab.orangecluster.nl, so only HAProxy dials 5556. Its
    # health check uses the telemetry listener on loopback.
    dex = {
      host     = "192.168.2.47"
      ssh_user = "raspberry"
      rules    = ["allow from 192.168.2.30 to any port 5556 proto tcp"]
    }
    # agentgateway on radxa-dragon-q6a. Every caller comes in by name through
    # HAProxy on .30, so nothing else may dial 8090. .47 is Prometheus on the
    # metrics port, which has no login.
    agentgateway = {
      host     = local.agentgateway_host
      ssh_user = "radxa"
      rules = [
        "allow from 192.168.2.30 to any port 8090 proto tcp",
        "allow from 192.168.2.47 to any port 8091 proto tcp",
      ]
    }
    # Dash (landing page) on radxa-dragon-q6a (L3), colocated with
    # oauth2-proxy. oauth2-proxy reaches it over loopback
    # (127.0.0.1:8000), which never crosses this firewall; this rule is
    # the single-caller shape from infrastructure/services.tf's
    # oauth2_proxy rule, admitting only this same host in case that
    # ever changes.
    dash = {
      host     = "192.168.2.50"
      ssh_user = "radxa"
      rules    = ["allow from 192.168.2.50 to any port 8000 proto tcp"]
    }
    # OpenViking on radxa-dragon-q6a. Three named callers, not the LAN: this
    # was briefly `192.168.0.0/16` because headless clients had no route in at
    # all, and HAProxy fronting 1933 as openviking-api.lab.orangecluster.nl is
    # what made that unnecessary. .30 is HAProxy, .47 is Prometheus scraping
    # /metrics.
    #
    # 192.168.2.50 is this same host, and it stays for the reason the `dash`
    # entry above keeps its twin: nothing here dials it over the network today.
    #
    # This port is NOT unauthenticated. Under auth_mode oidc every call needs a
    # Vault-signed token -- /api/v1/fs/ls without one is a 401 -- so the edge is
    # not the only thing standing here.
    #
    # What IS open without a token, measured against the live service rather
    # than assumed: /ready, /health, /bot/v1/health, /docs, /openapi.json (the
    # full 113-path schema) and /metrics, which has no auth dependency and is
    # now enabled. That is why .47 is on this list and why narrowing it
    # mattered: those callers can read the metrics, the LAN cannot. The Studio
    # bundle was on that list until OPENVIKING_WEB_STUDIO_DIR unmounted it.
    openviking = {
      host     = "192.168.2.50"
      ssh_user = "radxa"
      rules = [
        "allow from 192.168.2.50 to any port 1933 proto tcp",
        "allow from 192.168.2.30 to any port 1933 proto tcp",
        "allow from 192.168.2.47 to any port 1933 proto tcp",
        "allow from 192.168.2.29 to any port 1933 proto tcp",
      ]
    }
  }
}

# ONE-WAY. Each rule is `ufw allow`, run once on create, and there is no
# destroy provisioner: deleting an entry above destroys the Terraform resource
# and leaves the rule live on the host. Narrowing a rule set is therefore two
# steps, and `terraform apply` is only the first -- finish it by hand:
#
#   ssh <ssh_user>@<host> sudo ufw status numbered
#   ssh <ssh_user>@<host> sudo ufw delete <n>     # highest number first
#
# A since-removed entry that used to sit above opened port 8000 LAN-wide on
# jetson-orin-nano. It outlived the job by a fortnight and silently subsumed
# every narrower rule embark added to the same port.
resource "null_resource" "firewall" {
  for_each = local.firewall_rules

  triggers = {
    rules = jsonencode(each.value.rules)
    host  = each.value.host
  }

  provisioner "remote-exec" {
    connection {
      host        = each.value.host
      user        = each.value.ssh_user
      private_key = file("${path.root}/../../.ssh/id_rsa")
    }

    inline = [for rule in each.value.rules : "sudo ufw ${rule}"]
  }
}

locals {
  hermes_runtime_host = "127.0.0.1"
  # The static port in services/hermes-runtime.hcl.
  hermes_runtime_ssh_port = 2222
  # The static port in services/hermes-ship-runtime.hcl.
  hermes_ship_runtime_ssh_port = 2223
  # The role macos_hermes builds `macos_hermes_version` in a folder of this name.
  hermes_version = "1.1.2"
  hermes_install = "/opt/nomad/hermes/${local.hermes_version}"
  # The role puts `macos_hermes_loop_version` in a folder of this name.
  loopctl_version    = "4.4.1"
  hermes_loop_plugin = "/opt/nomad/hermes/loop-harness-${local.loopctl_version}"
}

### Where Hermes's shell, files, Python and browser run: a gVisor sandbox with
### no credentials and no LAN. The node needs
### `just macbook` in bootstrap/ first.
resource "nomad_job" "hermes_runtime" {
  detach = false

  jobspec = templatefile("${path.module}/services/hermes-runtime.hcl", {
    version         = "0.1.7"
    ssh_secret      = vault_kv_secret_v2.hermes_runtime_host.path
    authorized_keys = trimspace(tls_private_key.hermes_runtime["client"].public_key_openssh)
    # The Mac, as its VM sees it.
    ov_proxy       = "192.168.5.2:1934"
    git_push_proxy = "192.168.5.2:1936"
    forage_proxy   = "192.168.5.2:3672"
  })
}

### The sandbox in which Hermes builds an issue: no OpenViking, and files of its own (ADR 0088).
### Its Docker network has to be in the Mac's VM first (.okf/nodes/macbook.md).
resource "nomad_job" "hermes_ship_runtime" {
  detach = false

  jobspec = templatefile("${path.module}/services/hermes-ship-runtime.hcl", {
    version         = "0.1.7"
    ssh_secret      = vault_kv_secret_v2.hermes_ship_runtime_host.path
    authorized_keys = trimspace(tls_private_key.hermes_runtime["client"].public_key_openssh)
    git_push_proxy  = "192.168.5.2:1936"
  })
}

### Reads web pages for Hermes. Its Docker network and that network's firewall rules have to be
### in the Mac's VM first (.okf/nodes/macbook.md).
resource "nomad_job" "hermes_forage" {
  detach = false

  jobspec = file("${path.module}/services/hermes-forage.hcl")
}

### Hermes
resource "nomad_job" "hermes" {
  jobspec = templatefile(
    "${path.module}/services/hermes.hcl",
    merge(local.llm_proxy_vars.hermes, {
      llm_proxy_placeholder = local.llm_proxy_placeholder

      hermes_install     = local.hermes_install
      hermes_loop_plugin = local.hermes_loop_plugin
      tunnel_dir         = "/opt/nomad/hermes"

      # Must equal the infrastructure root's `hermes_dashboard_redirect_url`
      # (oidc.tf) minus /auth/callback. Nothing links the two roots but this.
      config_yaml = trimspace(yamlencode(yamldecode(templatefile(
        "${path.module}/services/hermes/config.yaml",
        {
          hermes_dashboard_public_url = "https://hermes-gateway.lab.orangecluster.nl"
          runtime_host                = local.hermes_runtime_host
          runtime_ssh_port            = local.hermes_runtime_ssh_port
          hermes_install              = local.hermes_install
        }
      ))))
      ship_profile_yaml = trimspace(yamlencode(yamldecode(templatefile("${path.module}/services/hermes/ship_profile.yaml", {
        runtime_host     = local.hermes_runtime_host
        runtime_ssh_port = local.hermes_ship_runtime_ssh_port
      }))))
      triage_profile_yaml = trimspace(yamlencode(yamldecode(templatefile("${path.module}/services/hermes/triage_profile.yaml", {}))))
      ask_analyst = templatefile("${path.module}/services/hermes/ask_analyst.py", {
        llm_proxy_port = local.llm_proxy_ports.hermes
      })
      ask_analyst_yaml = trimspace(yamlencode(yamldecode(file("${path.module}/services/hermes/ask_analyst.yaml"))))
      ask_diagnostician = templatefile("${path.module}/services/hermes/ask_diagnostician.py", {
        llm_proxy_port = local.llm_proxy_ports.hermes
      })
      ask_diagnostician_yaml = trimspace(yamlencode(yamldecode(file("${path.module}/services/hermes/ask_diagnostician.yaml"))))
      ask_maintainer = templatefile("${path.module}/services/hermes/ask_maintainer.py", {
        llm_proxy_port = local.llm_proxy_ports.hermes
      })
      ask_maintainer_yaml             = trimspace(yamlencode(yamldecode(file("${path.module}/services/hermes/ask_maintainer.yaml"))))
      github_triage                   = trimspace(file("${path.module}/services/hermes/github_triage.py"))
      github_ship                     = trimspace(file("${path.module}/services/hermes/github_ship.py"))
      github_triage_yaml              = trimspace(yamlencode(yamldecode(file("${path.module}/services/hermes/github_triage.yaml"))))
      mac_tools_guard                 = trimspace(file("${path.module}/services/hermes/mac_tools_guard.py"))
      mac_tools_guard_yaml            = trimspace(yamlencode(yamldecode(file("${path.module}/services/hermes/mac_tools_guard.yaml"))))
      approval_no_fallback            = trimspace(file("${path.module}/services/hermes/approval_no_fallback.py"))
      approval_no_fallback_yaml       = trimspace(yamlencode(yamldecode(file("${path.module}/services/hermes/approval_no_fallback.yaml"))))
      plugin_yaml                     = trimspace(yamlencode(yamldecode(file("${path.module}/services/hermes/plugin.yaml"))))
      hermes_dashboard_oidc_client_id = data.vault_identity_oidc_client_creds.hermes_dashboard.client_id
      vault_oidc_issuer               = local.vault_oidc_issuer

      # The path is the route's in services/agentgateway/gateway.yaml.
      a2a_public_url = "https://${local.agentgateway_domain}/a2a/hermes"
      a2a_secret     = vault_kv_secret_v2.hermes_a2a.path
      a2a_callers    = join(",", var.hermes_a2a_callers)

      maintainer_report_secret = vault_kv_secret_v2.hermes_maintainer_report.path
      diagnosis_report_secret  = vault_kv_secret_v2.hermes_diagnosis_report.path
      trace_report_secret      = vault_kv_secret_v2.hermes_trace_report.path
      github_triage_secret     = vault_kv_secret_v2.hermes_github_triage.path
      github_ship_secret       = vault_kv_secret_v2.hermes_github_ship.path

      # Branch, tag, or full commit SHA — pin to a SHA for reproducibility.
      external_skills_jasperhg90_ref = "main"
      openviking_domain              = "openviking-api.lab.orangecluster.nl"
      agentgateway_domain            = local.agentgateway_domain
      # Must equal the ov_account this job's identity-token role emits, set in
      # the INFRASTRUCTURE root (var.vault_openviking_workloads). Two roots,
      # two states, so nothing links them but this comment: change one and the
      # job authenticates as one account while telling itself it is another.
      openviking_account = "lab"
      openviking_user    = "jasper"

      # Hermes talks to a loopback sidecar, not to OpenViking. Its endpoint has
      # to be constant for the life of the process (a running process cannot
      # have its environment changed) while the token behind it rotates every
      # few minutes, which is exactly what the sidecar exists to reconcile.
      openviking_proxy_port = 1934
      # Hermes requires the key to be set; the sidecar strips whatever arrives
      # and substitutes the real token, so this value never reaches OpenViking.
      openviking_proxy_placeholder  = "unused-the-sidecar-supplies-the-token"
      ov_auth_proxy_script          = file("${path.module}/services/hermes/ov_auth_proxy.py")
      git_push_proxy_port           = 1936
      git_push_branches             = join(" ", var.hermes_push_branches)
      git_push_proxy_script         = file("${path.module}/services/hermes/git_push_proxy.py")
      github_token_refresher_script = file("${path.module}/services/hermes/github_token_refresher.py")
      # In the alloc dir every task of the job shares. The refresher writes it;
      # hermes's git credential helper and GitHub MCP wrapper read it.
      github_token_file  = "$${NOMAD_ALLOC_DIR}/data/github-token"
      gitconfig          = file("${path.module}/services/hermes/gitconfig")
      runtime_ssh_secret = vault_kv_secret_v2.hermes_runtime_client.path
      runtime_known_hosts = join("\n", [
        "[${local.hermes_runtime_host}]:${local.hermes_runtime_ssh_port} ${trimspace(tls_private_key.hermes_runtime["host"].public_key_openssh)}",
        "[${local.hermes_runtime_host}]:${local.hermes_ship_runtime_ssh_port} ${trimspace(tls_private_key.hermes_runtime["ship_host"].public_key_openssh)}",
      ])
      telegram_secret        = "${var.secret_mount}/data/default/hermes/telegram"
      email_secret           = "${var.secret_mount}/data/default/hermes/email"
      nomad_secret           = "${var.secret_mount}/data/default/hermes/nomad"
      api_server_secret      = vault_kv_secret_v2.hermes_api_server.path
      approvals_secret       = vault_kv_secret_v2.hermes_approvals.path
      telegram_allowed_users = var.telegram_allowed_users
      hermes_email_address   = var.hermes_email_address
      hermes_digest_email    = var.hermes_digest_email
      soul_md                = file("${path.module}/services/hermes/SOUL.md")
      skills = {
        for f in fileset("${path.module}/services/hermes/skills", "**/SKILL.md") :
        trimsuffix(f, "/SKILL.md") => file("${path.module}/services/hermes/skills/${f}")
      }
    })
  )
  depends_on = [nomad_job.agentgateway, nomad_job.hermes_runtime, nomad_job.hermes_ship_runtime]
}

### OpenObserve — trace store on orangepi4a, SeaweedFS-backed.
###
### Takes no S3 key: it exchanges its Workload Identity JWT for SeaweedFS
### credentials through its `openobserve` role (infrastructure root,
### local.seaweedfs_iam). Apply that root first, for the role, the host
### volume and the oauth2-proxy in front of it.
resource "nomad_job" "openobserve" {
  # Registration is not readiness: the default (detach = true) returns as
  # soon as Nomad accepts the job, so terraform_data.openobserve_alloy_token
  # (secrets.tf) could mint against the old allocation while it stops.
  detach = false

  jobspec = templatefile(
    "${path.module}/services/openobserve.hcl",
    merge(local.llm_proxy_vars.openobserve, {
      root_secret       = vault_kv_secret_v2.openobserve_root.path
      s3_host           = data.consul_service.seaweedfs.service[0].node_address
      s3_bucket         = aws_s3_bucket.seaweedfs["openobserve"].bucket
      fga_key_secret    = vault_kv_secret_v2.openobserve_openfga_key.path
      dex_issuer        = local.dex_issuer
      dex_redirect_url  = local.openobserve_dex_redirect_url
      dex_client_secret = vault_kv_secret_v2.openobserve_dex_client.path
    })
  )

  # OpenObserve panics at start when OpenFGA does not answer, so it registers
  # only once nomad_job.openfga is healthy. Dex goes first too, so a sign-in
  # never meets an OpenObserve pointing at a Dex that is not there yet.
  depends_on = [nomad_job.openfga, nomad_job.dex]
}

### OpenObserve dashboards are JSON files in openobserve/dashboards/. OpenObserve
### keeps them in its own database, where a UI edit or a wiped volume changes
### nothing Terraform can see, so the push runs on every apply and leaves a
### dashboard that already matches its file alone.
resource "terraform_data" "openobserve_dashboards" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_push_dashboards.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "${abspath(path.module)}/openobserve/dashboards",
    ])
  }
}

### OpenObserve alerts are JSON files in openobserve/alerts/, pushed like the
### dashboards above. They send to Telegram through OrangeClusterAlertBot, whose
### token the operator writes by hand at default/alerting/telegram.
resource "terraform_data" "openobserve_alerts" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_push_alerts.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "default/alerting/telegram",
      "${abspath(path.module)}/openobserve/alerts",
    ])
    environment = {
      TELEGRAM_CHAT_ID = var.telegram_alert_chat_id
    }
  }
}

### OpenObserve's gen_ai agent mapping and model prices, from
### openobserve/gen_ai/, pushed like the alerts above. The mapping names
### the gateway's caller as the agent, so each caller shows as its own
### agent in the LLM section. The prices set $0 for models with no per-token
### cost, so their spans stop showing as unpriced. The tool-call pipeline runs
### tool_calls.sql every minute and adds an execute_tool row per tool call in a
### chat span, so the Session view counts tool calls. The cross-links add
### "Open trace" to a log line's trace_id.
resource "terraform_data" "openobserve_genai_settings" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_push_genai_settings.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "${abspath(path.module)}/openobserve/gen_ai/agent_mapping.json",
      "${abspath(path.module)}/openobserve/gen_ai/model_pricing.json",
      "${abspath(path.module)}/openobserve/gen_ai/tool_calls.sql",
      "${abspath(path.module)}/openobserve/gen_ai/tool_calls_pipeline.json",
      "${abspath(path.module)}/openobserve/cross_links.json",
    ])
  }
}

### OpenObserve's model providers, from openobserve/providers/, pushed like the
### alerts above. "agentgateway" is the default, so LLM judges, scorers and
### evaluations call it. "agentgateway decisions" is a System One provider on the
### gateway's decisions route, for scorers on the decision models, which chat
### completions refuse. Both reach agentgateway, through the
### llm-token-proxy sidecar in services/openobserve.hcl: OpenObserve refuses a
### provider on a private IP (spike:openobserve-model-provider/1). The
### script fills the model list from the gateway's, through the same sidecar.
resource "terraform_data" "openobserve_providers" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve, nomad_job.agentgateway]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_push_providers.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "${abspath(path.module)}/openobserve/providers",
      "http://127.0.0.1:${local.llm_proxy_ports.openobserve}",
    ])
  }
}

### OpenObserve's score configs, scorers, eval jobs and datasets, from
### openobserve/evals/, pushed like the alerts above. A scorer names its
### provider, so this runs after the providers push: on a fresh OpenObserve the
### "agentgateway decisions" provider would not exist yet. The script writes only
### what differs from the files, because every PUT bumps a version
### (spike:openobserve-evals-from-git/4).
resource "terraform_data" "openobserve_evals" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve, terraform_data.openobserve_providers]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_push_evals.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "${abspath(path.module)}/openobserve/evals",
    ])
  }
}

### Custom role `fulladmin`, which Vault group `fulladmin` (infrastructure
### root, identity.tf) maps to when its members sign in through Dex. An SSO
### user cannot hold the built-in admin role (spike:openobserve-enterprise/10),
### so the script grants this one AllowAll on every resource type, on every
### apply like the pushes above (spike:openobserve-dex-signin/1).
resource "terraform_data" "openobserve_admin_role" {
  triggers_replace = timestamp()

  depends_on = [nomad_job.openobserve]

  provisioner "local-exec" {
    command = join(" ", [
      "${abspath(path.root)}/../../scripts/openobserve_push_admin_role.sh",
      "orangepi@192.168.2.29",
      "${abspath(path.root)}/../../.ssh/id_rsa",
      var.secret_mount,
      vault_kv_secret_v2.openobserve_root.name,
      "fulladmin",
    ])
  }
}

### Checks OpenObserve from jetson-orin-nano every five minutes and tells
### Telegram when it goes down or comes back, since OpenObserve's own alerts
### stop with it. Needs the openobserve_watcher_state host volume, so apply the
### infrastructure root first.
resource "nomad_job" "openobserve_watcher" {
  jobspec = templatefile(
    "${path.module}/services/openobserve-watcher.hcl",
    {
      check_script           = file("${path.module}/services/openobserve-watcher/check.sh")
      healthz_url            = "http://192.168.2.29:5080/healthz"
      telegram_secret        = vault_kv_secret_v2.openobserve_watcher_telegram.path
      telegram_alert_chat_id = var.telegram_alert_chat_id
    }
  )
}

locals {
  # Named in openobserve/evals/datasets/, one file each.
  openviking_calls_dataset = "viking_search_calls"
  guard_prompts_dataset    = "guard_prompts"
  loop_judgements_dataset  = "loop_judgements"
}

### Copies OpenViking tool calls, the prompts llm-guard scored and the loop harness's
### judgements from the traces into three datasets, every 5 minutes, because OpenObserve cannot link spans to one.
resource "nomad_job" "openobserve_dataset_feeder" {
  depends_on = [terraform_data.openobserve_dataset_feeder_login]

  jobspec = templatefile(
    "${path.module}/services/openobserve-dataset-feeder.hcl",
    {
      feed_script     = file("${path.module}/services/openobserve-dataset-feeder/feed.py")
      login_secret    = vault_kv_secret_v2.openobserve_dataset_feeder_login.path
      openobserve_url = "https://openobserve.lab.orangecluster.nl"
      dataset         = local.openviking_calls_dataset
      guard_dataset   = local.guard_prompts_dataset
      loop_dataset    = local.loop_judgements_dataset
    }
  )
}

### Scrapes firebat's Postgres for OpenObserve's Infra > Databases Metrics tab.
### Nomad parses the jobspec as HCL2, which reads the collector's own
### `${env:...}` references as broken interpolations, so they are escaped to
### `$${` here and Nomad hands the collector the file as written.
resource "nomad_job" "otel_postgres" {
  jobspec = templatefile(
    "${path.module}/services/otel-postgres.hcl",
    {
      config_yaml              = replace(file("${path.module}/services/otel-postgres/config.yaml"), "$${", "$$${")
      db_secret                = vault_kv_secret_v2.otel_postgres_db_credentials.path
      openobserve_token_secret = vault_kv_secret_v2.otel_postgres_openobserve.path
    }
  )

  depends_on = [postgresql_grant_role.otel_postgres_monitor, terraform_data.openobserve_otel_postgres_token]
}

### OpenFGA: OpenObserve's role bindings, on loopback beside it on orangepi4a.
resource "nomad_job" "openfga" {
  # Wait for the health check, so OpenObserve never starts before OpenFGA answers.
  detach = false

  jobspec = templatefile(
    "${path.module}/services/openfga.hcl",
    {
      db_secret      = vault_kv_secret_v2.openfga_db_credentials.path
      postgres_host  = data.consul_service.postgres.service[0].node_address
      fga_key_secret = vault_kv_secret_v2.openfga_preshared_key.path
    }
  )

  depends_on = [postgresql_database.database]
}

### Dex: OpenObserve's sign-in through Vault (services/dex.hcl). The config is
### services/dex/config.yaml. It holds no secret: Dex expands $DEX_* in its
### storage and connector config, and the jobspec fills them from Vault.
### insecureSkipEmailVerified is there because Vault's email claim carries no
### email_verified, and insecureEnableGroups passes Vault's `groups` claim on
### to OpenObserve, which maps group `fulladmin` to its custom role.
resource "nomad_job" "dex" {
  # Wait for the health check, so OpenObserve never restarts onto a Dex that
  # is not answering yet.
  detach = false

  jobspec = templatefile(
    "${path.module}/services/dex.hcl",
    {
      config_yaml = trimspace(yamlencode(yamldecode(templatefile(
        "${path.module}/services/dex/config.yaml",
        {
          postgres_host            = data.consul_service.postgres.service[0].node_address
          dex_issuer               = local.dex_issuer
          openobserve_redirect_url = local.openobserve_dex_redirect_url
          vault_oidc_issuer        = local.vault_oidc_issuer
        }
      ))))
      db_secret                 = vault_kv_secret_v2.dex_db_credentials.path
      openobserve_client_secret = vault_kv_secret_v2.dex_openobserve_client.path
      # Written by the infrastructure root (secrets.tf there), so apply that
      # root first.
      vault_client_secret = "${var.secret_mount}/data/default/dex/vault-client"
    }
  )

  depends_on = [postgresql_database.database]
}

### OCI registry — container images and, via KitOps ModelKits, model
### weights. Blobs live in the `registry` SeaweedFS bucket, so this belongs in
### this root.
###
### Runs on ubuntu. It holds no local state, so placement is a capacity
### question, and firebat -- HAProxy's own node, which would have made the
### proxy hop loopback -- had no CPU headroom left behind Postgres.
###
### Every client reaches it through registry.lab.orangecluster.nl. The edge
### is required rather than optional: podman and docker refuse a plain-HTTP
### registry, and no node manages registries.conf, so TLS termination at
### HAProxy is what makes clients trust it at all. The stale LAN-wide rule
### for 5000/5001 that predated this job is removed in the infrastructure
### root, replaced by the single-caller rule in local.firewall_rules above.
### Keeps registry_auth_secret but takes no S3 key: the htpasswd still comes
### from Vault, while SeaweedFS credentials come from the credential_process
### helper through the `registry` role (infrastructure root,
### local.seaweedfs_iam). The static key at default/registry/seaweedfs stays
### provisioned as a rollback path that is not rendered into the job.
resource "nomad_job" "registry" {
  jobspec = templatefile(
    "${path.module}/services/registry.hcl",
    {
      registry_auth_secret = vault_kv_secret_v2.registry_auth.path
      s3_host              = data.consul_service.seaweedfs.service[0].node_address
      config_yml = trimspace(yamlencode(yamldecode(templatefile(
        "${path.module}/services/registry/config.yml",
        {
          s3_host   = data.consul_service.seaweedfs.service[0].node_address
          s3_bucket = aws_s3_bucket.seaweedfs["registry"].bucket
        }
      ))))
    }
  )
}

### embark — OpenAI-compatible embedding and reranker serving.
###
### Models are NOT baked into the image. Each is a KitOps ModelKit in the
### cluster registry, pulled by a prestart task into the embark_data host
### volume. services/embark/models.json is the single source of truth for
### which ones: it drives both the pull and what embark is told to serve, so
### the two cannot drift. Round-tripped through jsondecode/jsonencode so a
### syntax error fails `terraform plan` rather than reaching the job.
###
### config.toml is NOT round-tripped, because Terraform has no tomldecode: a
### typo there reaches the job and fails at embark's own startup validation
### instead of at plan time. That is why [models] lives in the JSON and only
### embark's own settings live in the TOML.
locals {
  embark_registry = "registry.lab.orangecluster.nl"

  # Served name -> ModelKit reference in the registry.
  embark_models = jsondecode(file("${path.module}/services/embark/models.json"))

  # Served name -> where the prestart task unpacks it. EMBARK_MODELS merges
  # with config.toml per key rather than replacing it (embark's docs are
  # explicit that no env var can unset a key the file declares).
  embark_models_env = jsonencode({
    for name, _ in local.embark_models : name => "/var/lib/embark/artifacts/${name}"
  })

  # The work list services/embark/pull.sh reads: one record per line, served
  # name then full registry reference. Data only -- the pull logic itself is
  # that script, not a string assembled here.
  embark_models_list = join("\n", [
    for name, ref in local.embark_models : "${name} ${local.embark_registry}/${ref}"
  ])
}

### Runs on jetson-orin-nano.
resource "nomad_job" "embark" {
  jobspec = templatefile(
    "${path.module}/services/embark.hcl",
    {
      # Target node. embark is built for the Orin Nano's GPU.
      embark_hostname = "jetson-orin-nano"
      embark_host     = "192.168.2.46"
      # NOT the image embark's release workflow publishes. That one is the
      # portable build and carries the CPU onnxruntime wheel, and config.toml
      # asks for CUDA. Built and pushed by hand; see applications/embark/README.md.
      # The `-1` is a build revision on top of base v0.1.0, not an upstream
      # version: nothing publishes embark:v0.1.0-1.
      embark_image = "ghcr.io/jasperhg90/embark-jetson:v0.2.4"

      credentials_json = jsonencode(jsondecode(templatefile(
        "${path.module}/services/embark/credentials.json",
        { registry_host = local.embark_registry }
      )))
      auth_keys_json = jsonencode(jsondecode(file("${path.module}/services/embark/auth-keys.json")))
      # embark's OWN copy of the registry credential. The nomad-workloads
      # role grants a job read only under secret/data/default/<job_id>/*,
      # so reading the registry's own path would 403.
      registry_auth_secret = vault_kv_secret_v2.embark_registry_credentials.path
      embark_auth_secret   = vault_kv_secret_v2.embark_auth.path

      embark_models = local.embark_models_env
      models_list   = local.embark_models_list
      pull_script   = file("${path.module}/services/embark/pull.sh")
      config_toml   = file("${path.module}/services/embark/config.toml")

      # Node-local Alloy, not OpenObserve directly: embark should not have to
      # know where the trace backend lives. 4319, not 4317: see Alloy's
      # `network` block in deployments/infrastructure/services/alloy.hcl.
      otlp_endpoint = "http://127.0.0.1:4319"
      redis_host    = "192.168.2.50"
    }
  )
}

### OpenViking's config lives in services/openviking/ov.conf.json, not inline
### in the jobspec, the same shape dash's tiles.json already uses. Two guarantees come out of that: a syntax error fails
### `terraform plan` instead of reaching the service, and
### scripts/check_openviking_config.py parses real JSON rather than a heredoc.
###
### Two kinds of token, and only one is ours. `${...}` is substituted here by
### templatefile, which ERRORS on a token with no matching variable, so a typo
### cannot reach the service as a literal. `{{ ... }}` entries are opaque to
### templatefile, which reads only `${` and `%{`, and are resolved by Nomad's
### own template engine against the secret variables openviking.hcl binds.
###
### Only values Terraform discovers at plan time are substituted, and the
### bucket name, which aws_s3_bucket.seaweedfs (storage.tf) owns. Every static
### address stays in the document, where check_openviking_config.py can assert
### it; a token there would hide the setting the check exists for.
locals {
  openviking_ov_conf = jsonencode(jsondecode(templatefile(
    "${path.module}/services/openviking/ov.conf.json",
    {
      s3_endpoint    = "http://${data.consul_service.seaweedfs.service[0].node_address}:8333"
      s3_bucket      = aws_s3_bucket.seaweedfs["openviking-v2"].bucket
      postgres_host  = data.consul_service.postgres.service[0].node_address
      llm_proxy_port = local.llm_proxy_ports.openviking
    }
  )))
}

### OpenViking — context store for agents, on radxa.
###
### The image is DERIVED: the upstream one carries neither ov-postgres nor
### psycopg, and storage.vectordb.backend names a dotted import path that
### OpenViking resolves at startup, so against the upstream image the backend
### does not exist. Both tags are pinned HERE and read by
### applications/openviking/justfile, so what is built and what is deployed cannot
### drift. `:latest` is not a pin: it moves with every upstream release.
###
### Built and pushed by hand; see applications/openviking/README.md.
resource "nomad_job" "openviking" {
  # Registration is not readiness: the default (detach = true) returns as
  # soon as Nomad accepts the job. The provisioner below polls /ready too,
  # but this stops the apply racing ahead of the deployment.
  detach = false

  jobspec = templatefile(
    "${path.module}/services/openviking.hcl",
    merge(local.llm_proxy_vars.openviking, {
      openviking_hostname = "radxa-dragon-q6a"
      openviking_host     = "192.168.2.50"

      openviking_base_image = "ghcr.io/volcengine/openviking:v0.5.6"
      openviking_image      = "ghcr.io/jasperhg90/openviking:v0.5.6-3"

      # The config document, already parsed, substituted and re-encoded. Every
      # host and endpoint it needs is baked in above, so the jobspec takes none
      # of them separately.
      ov_conf = local.openviking_ov_conf

      # Reflection's delta store. Same Consul lookup the ov.conf local does,
      # because ov-ext opens its own pool rather than borrowing the backend's.
      postgres_host = data.consul_service.postgres.service[0].node_address

      openviking_db_secret = vault_kv_secret_v2.openviking_db_credentials.path
      openviking_s3_secret = vault_kv_secret_v2.seaweedfs_credentials["openviking"].path

      # The root key. It authenticates ROOT for account and user management;
      # humans use their own per-user keys (secrets.tf).
      openviking_root_key_secret = vault_kv_secret_v2.openviking_root_key.path
    })
  )

  # The database must exist before the adapter creates its tables, and
  # agentgateway must serve before the readiness check embeds. No role
  # dependency: this job authenticates to SeaweedFS with a static key (see secrets.tf). The
  # bucket comes in through the ov.conf reference; the key's policy must also
  # exist before the first boot writes to the bucket. Moving the policy to a
  # new bucket replaces it, and the key's secret does not change, so nothing
  # else orders the job after it.
  depends_on = [
    postgresql_database.database,
    nomad_job.agentgateway,
    aws_iam_user_policy.seaweedfs,
  ]
}

### ov-dash — the browser face of OpenViking, on the node phoenix vacated.
###
### `openviking.lab.orangecluster.nl`, not a new name. That hostname used to
### reach OpenViking itself through an oauth2-proxy on 4182; the proxy is gone,
### the API answers on `openviking-api.lab` instead, and the shorter name is
### what a person now types. HAProxy's own comment in
### infrastructure/services/haproxy.hcl records the handover.
###
### SIGN-IN IS A THREE-HOP CHAIN, and every hop is here or in the
### infrastructure root:
###
###   1. The browser goes to Vault's `lab` provider and comes back to
###      /auth/callback with an ID token. The second factor is asked there, at
###      Vault's own page (infrastructure/identity.tf).
###   2. ov-dash trades that token for a Vault token on the `jwt-lab` mount,
###      which resolves to the person's entity through an alias.
###   3. It mints `identity/oidc/token/openviking` as them and revokes the
###      login token. That minted token is what every later request carries.
###
### Hop 3 is why this is not the plain `vault-oidc` mode: OpenViking pins one
### issuer and one audience (services/openviking/ov.conf.json), and a provider
### ID token carries neither, so the trade is what leaves ov-dash holding a
### credential the API already accepts.
###
### `vault_oidc_role` is the literal "openviking", not a reference: the role is
### `vault_identity_oidc_role.openviking` in the INFRASTRUCTURE root, and the two
### roots are linked by static name rather than remote state, the same way the
### Hermes dashboard's OIDC client is read above. That role templates `ov_account` and
### `ov_user` from the signing entity's metadata, which is the identity
### OpenViking answers as -- and the token is minted with the PERSON's Vault
### token, so this job needs no grant on that path. `vault_jwt_mount`,
### `vault_jwt_role` and the KV path under `ov_dash_oidc_client` are linked the
### same way.
###
### `vault_addr` is the edge hostname rather than 192.168.2.30:8200. The token
### exchange and the mint both carry credentials, so they go over TLS even
### in-cluster; every other address here is plaintext because none of them
### carries one.
###
### 0.5.0 is the release that carries hop 2: it trades the ID token at
### `auth/jwt-lab/login` and mints from `identity/oidc/token/openviking`
### itself, which is why the env below is `vault-oidc`. 0.4.0 read that mode
### but handed the ID token straight to OpenViking, and 0.3.0 did not know it.
###
### APPLY ORDER STILL MATTERS: the Vault chain in the infrastructure root has
### to exist first, or this job boots with an empty OIDC_CLIENT_ID and no
### sign-in completes. docs/how-to/roll-out-vault-login-mfa.md, steps 3 and 4.
resource "nomad_job" "ov_dash" {
  jobspec = templatefile(
    "${path.module}/services/ov-dash.hcl",
    {
      ov_dash_hostname = "orangepi4a"
      ov_dash_host     = "192.168.2.29"

      # Built and released from JasperHG90/openviking_extensions: Actions ->
      # release, package ov-dash. Pinned rather than `latest`, which that
      # workflow moves on every release. arm64 confirmed in the manifest list.
      ov_dash_image = "ghcr.io/jasperhg90/ov-dash:0.7.0"

      ov_dash_public_origin  = "https://openviking.lab.orangecluster.nl"
      ov_dash_session_secret = vault_kv_secret_v2.ov_dash_config.path
      ov_dash_oidc_client    = "${var.secret_mount}/data/default/ov-dash/oidc"

      openviking_host   = "192.168.2.50"
      vault_addr        = "https://vault.lab.orangecluster.nl"
      vault_oidc_issuer = local.vault_oidc_issuer
      vault_oidc_role   = "openviking"
      vault_jwt_mount   = "jwt-lab"
      vault_jwt_role    = "ov-dash"
    }
  )

  ### APPLY THIS IN TWO STEPS, phoenix first. Terraform draws no edge between
  ### a removed resource's destroy and an unrelated create, so this job can
  ### register while phoenix still holds 2000 CPU and 1024 MB on the same node.
  ### orangepi4a had 72 MB free before phoenix left, so the alloc does not fit
  ### and Nomad parks a blocked evaluation until phoenix's is reaped. It
  ### self-heals, but `terraform apply` reports a registered job with an
  ### unplaced alloc, which reads exactly like a broken deploy.
  depends_on = [vault_kv_secret_v2.ov_dash_config]
}

### ov-sync-consumer: applies filer events on the ov-sync bucket to
### OpenViking. The receiver half runs inside the seaweedfs job in the
### infrastructure root and publishes to NATS; this half reads the stream on
### radxa beside NATS and OpenViking. It listens on no port, so it needs no
### firewall rule.
###
### Its OpenViking identity (lab/jasper) is the `ov-sync-consumer` entry in
### the infrastructure root's var.vault_openviking_workloads, and its bucket
### role is its entry in local.seaweedfs_keyless_jobs there. Apply that root
### first.
resource "nomad_job" "ov_sync_consumer" {
  jobspec = templatefile(
    "${path.module}/services/ov-sync-consumer.hcl",
    {
      # applications/ov-sync-consumer/justfile builds and pushes THIS tag,
      # and refuses when the infrastructure root's line differs.
      ov_sync_consumer_image = "ghcr.io/jasperhg90/ov-sync-consumer:v0.3.1"

      s3_host         = data.consul_service.seaweedfs.service[0].node_address
      s3_bucket       = aws_s3_bucket.seaweedfs["ov-sync"].bucket
      openviking_host = "192.168.2.50"
      nats_url        = "nats://192.168.2.50:4222"

      # Bucket prefix <owner>/<repo>/ to the OpenViking folder its files land
      # in. A prefix not listed here is skipped.
      prefixes = jsonencode({
        "JasperHG90/localstack/"                 = "viking://user/jasper/resources/projects/localstack/"
        "JasperHG90/loop-engineering-harness/"   = "viking://user/jasper/resources/projects/loop-engineering-harness/"
        "JasperHG90/kmctl/"                      = "viking://user/jasper/resources/projects/kmctl/"
        "JasperHG90/Leo/"                        = "viking://user/jasper/resources/projects/leo/"
        "JasperHG90/openviking_extensions/"      = "viking://user/jasper/resources/projects/openviking_extensions/"
        "JasperHG90/pytest-linemap/"             = "viking://user/jasper/resources/projects/pytest-linemap/"
        "JasperHG90/arreios/"                    = "viking://user/jasper/resources/projects/arreios/"
        "JasperHG90/shakedown/"                  = "viking://user/jasper/resources/projects/shakedown/"
        "JasperHG90/embark/"                     = "viking://user/jasper/resources/projects/embark/"
        "JasperHG90/convert/"                    = "viking://user/jasper/resources/projects/convert/"
        "JasperHG90/data-platform-serious-game/" = "viking://user/jasper/resources/projects/data-platform-serious-game/"
        # The operator's local ovsq folders, each under its own subdir. Never
        # map a folder that holds another: catch-up deletes what it lacks.
        "JasperHG90/local/" = "viking://user/jasper/resources/local/"
      })
    }
  )
}

### NO ACCOUNT PROVISIONER HERE, AND THAT IS NOT AN OVERSIGHT.
###
### This root used to carry a `null_resource.openviking_users` that POSTed one
### account per person to /api/v1/admin/accounts with the root key. Under
### `auth_mode: "oidc"` that call cannot authenticate at all: the OIDC plugin
### never consults `server.root_api_key`, and it resolves every caller to role
### USER, so no admin route has a reachable credential.
###
### Leaving it in place would have failed the apply rather than been inert. Its
### trigger hashed the jobspec, the jobspec carries ov.conf.json, so flipping
### the auth mode re-ran it, and its guarded curl exits 1 on anything but
### 200/201/409.
###
### No account needs creating first. The OIDC plugin creates nothing, and on
### an empty bucket a token for lab/jasper listed, wrote, read and searched on
### the first try (spike:ov-fresh-instance/3), which is how openviking-v2
### started. `scripts/ov_identity_probe.py` checks who a token resolves to.

### Dash — the cluster landing page (L3), split into a frontend and a
### backend task in the same job (L4). The tile list lives in
### services/dash/tiles.json, round-tripped through jsondecode/jsonencode
### so a syntax error fails `terraform plan` rather than reaching the job.
### Still feeds the backend task only -- the frontend has no separate
### tile-metadata source (L4 P15).
locals {
  dash_tiles_json = jsonencode(jsondecode(file("${path.module}/services/dash/tiles.json")))
}

resource "nomad_job" "dash" {
  jobspec = templatefile(
    "${path.module}/services/dash.hcl",
    {
      # Two images, one per task (L4's frontend/backend split) — pinned
      # independently since the two build contexts are now separate
      # directories with no shared version.
      dash_frontend_version = "0.3.1"
      dash_backend_version  = "0.3.0"
      # Direct IP, not the `dash.lab.orangecluster.nl` edge hostname: this
      # is an internal, server-side read of Nomad's/Consul's own API, the
      # same convention prometheus.hcl's `consul_address` var already uses
      # (infrastructure/services.tf's prometheus resource) rather than the
      # devcontainer-only `localstack.local` convenience hostname.
      nomad_addr  = "http://192.168.2.30:4646"
      consul_addr = "http://192.168.2.30:8500"
      tiles_json  = local.dash_tiles_json
    }
  )
}

### registry-ui — what the cluster registry holds: KitOps ModelKits with
### their own model cards, and container images. Same two-task split dash
### uses (a static frontend, a backend that does the reading), and its own
### job so neither service can take the other down.
resource "nomad_job" "registry_ui" {
  jobspec = templatefile(
    "${path.module}/services/registry-ui.hcl",
    {
      registry_ui_frontend_version = "0.1.0"
      registry_ui_backend_version  = "0.1.0"

      # The edge hostname, not the registry's own port: that port admits
      # HAProxy's node alone (local.firewall_rules above), and TLS
      # terminates at the edge.
      registry_addr        = "https://${local.embark_registry}"
      registry_auth_secret = vault_kv_secret_v2.registry_ui_credentials.path
      registry_json        = jsonencode(jsondecode(file("${path.module}/services/registry-ui/registry.json")))
    }
  )
}

### agentgateway: the LLM gateway. Apply the infrastructure root first: it makes
### the Vault role, the UI's client secret, the HAProxy route and the caller
### tokens this job reads or trusts.
###
### yamldecode then jsonencode, so a broken file fails at plan.
locals {
  agentgateway_version = "1.8.1"

  # Also in the infrastructure root's HAProxy backend and Prometheus target.
  agentgateway_host = "192.168.2.50"
  # The one address callers use, served by HAProxy.
  agentgateway_domain = "agentgateway.lab.orangecluster.nl"

  # Where each job's `llm-token-proxy` sidecar listens, on loopback. hermes,
  # openviking and llm-guard share radxa, so the ports differ.
  llm_proxy_ports = { hermes = 8093, openviking = 8094, llm-guard = 8095, openobserve = 18080 }
  # Loopback, on agentgateway's node.
  llm_guard_port = 8096
  llm_proxy_vars = { for job, port in local.llm_proxy_ports : job => {
    agentgateway_version = local.agentgateway_version
    llm_proxy_port       = port
    llm_proxy_json = jsonencode(yamldecode(templatefile(
      "${path.module}/services/agentgateway/token_proxy.yaml",
      { port = port, gateway = "${local.agentgateway_domain}:443" }
    )))
  } }
  agentgateway_providers = "${var.secret_mount}/data/default/agentgateway/providers"
  # Clients that insist on a key send this, and the sidecar drops it.
  llm_proxy_placeholder = "unused-the-sidecar-supplies-the-token"

  # Seeded by hand, except embark's.
  agentgateway_provider_keys = {
    OLLAMA_KEY_PERSONAL = { path = "${local.agentgateway_providers}/ollama-personal", field = "API_KEY" }
    OLLAMA_KEY_SECOND   = { path = "${local.agentgateway_providers}/ollama-second", field = "API_KEY" }
    EMBARK_API_KEY      = { path = vault_kv_secret_v2.agentgateway_embark_key.path, field = "API_KEY" }
    LOCAL_API_KEY       = { path = "${local.agentgateway_providers}/local", field = "API_KEY" }
    GEMINI_API_KEY      = { path = "${local.agentgateway_providers}/gemini", field = "GOOGLE_API_KEY" }
    TYPESAFE_API_KEY    = { path = "${local.agentgateway_providers}/typesafe", field = "TYPESAFE_API_KEY" }
  }
  agentgateway_client_keys = {
    OIDC_CLIENT_ID     = { path = "${var.secret_mount}/data/default/agentgateway/vault-client", field = "client_id" }
    OIDC_CLIENT_SECRET = { path = "${var.secret_mount}/data/default/agentgateway/vault-client", field = "client_secret" }
    OIDC_COOKIE_SECRET = { path = vault_kv_secret_v2.agentgateway_session.path, field = "cookie_secret" }
  }
  agentgateway_virtual_keys = {
    for name in keys(var.agentgateway_virtual_keys) : "VK_${upper(replace(name, "-", "_"))}" => {
      path = vault_kv_secret_v2.agentgateway_virtual_key[name].path, field = "API_KEY"
    }
  }
  # Who calls each of the cluster maintainer's programs: the callers agentgateway
  # lets in, and for two of them the orchestrator.
  cluster_maintainer_callers = {
    analyst       = var.cluster_maintainer_a2a_callers["analyst"]
    diagnostician = setunion(var.cluster_maintainer_a2a_callers["diagnostician"], ["orchestrator"])
    maintainer    = toset(["orchestrator"])
    orchestrator  = var.cluster_maintainer_a2a_callers["orchestrator"]
  }
  cluster_maintainer_a2a_names = merge([
    for program, callers in var.cluster_maintainer_a2a_callers : {
      for caller in callers : "${program}/${caller}" => "CLUSTER_A2A_${upper(replace("${program}_${caller}", "-", "_"))}"
    }
  ]...)
  cluster_maintainer_a2a_tokens = {
    for name in values(local.cluster_maintainer_a2a_names) : name => {
      path = vault_kv_secret_v2.agentgateway_cluster_maintainer_a2a.path, field = name
    }
  }
  # The board is outside Nomad and Consul, so its address is written here. Its
  # playbook lets only this gateway's node connect.
  cluster_maintainer_routes = [
    { program = "orchestrator", path = "/a2a/cluster-maintainer", host = "192.168.2.48:8080" },
    { program = "diagnostician", path = "/a2a/cluster-diagnostician", host = "192.168.2.48:8081" },
    { program = "analyst", path = "/a2a/cluster-analyst", host = "192.168.2.48:8082" },
  ]
  # The token agentgateway shows Hermes for each A2A caller.
  hermes_a2a_names = {
    for caller in var.hermes_a2a_callers : caller => "HERMES_A2A_${upper(replace(caller, "-", "_"))}"
  }
  hermes_a2a_tokens = {
    for name in values(local.hermes_a2a_names) : name => {
      path = vault_kv_secret_v2.agentgateway_hermes_a2a.path, field = name
    }
  }
  agentgateway_env = { for group, secrets in {
    all       = merge(local.agentgateway_provider_keys, local.agentgateway_client_keys, local.agentgateway_virtual_keys, local.cluster_maintainer_a2a_tokens, local.hermes_a2a_tokens)
    providers = local.agentgateway_provider_keys
    } : group => join("\n", [
      for name, secret in secrets :
      "${name}={{ with secret \"${secret.path}\" }}{{ .Data.data.${secret.field} }}{{ end }}"
  ]) }
}

resource "nomad_job" "agentgateway" {
  # Wait until it is healthy: the jobs that call it are applied next.
  detach = false

  jobspec = templatefile(
    "${path.module}/services/agentgateway.hcl",
    {
      host              = local.agentgateway_host
      version           = local.agentgateway_version
      secrets_env       = local.agentgateway_env.all
      vault_role        = "postgres-agentgateway"
      db_secret         = "${vault_mount.postgres.path}/creds/${vault_database_secret_backend_role.postgres["agentgateway"].name}"
      postgres_host     = data.consul_service.postgres.service[0].node_address
      provider_keys_env = local.agentgateway_env.providers
      model_sync_script = file("${path.module}/services/agentgateway/model_sync.py")
      providers_json    = jsonencode(yamldecode(file("${path.module}/services/agentgateway/providers.yaml")))
      gateway_json = jsonencode(yamldecode(templatefile(
        "${path.module}/services/agentgateway/gateway.yaml",
        {
          oidc_issuer     = local.vault_oidc_issuer
          token_issuer    = "https://vault.lab.orangecluster.nl/v1/identity/oidc"
          ui_redirect_url = "https://${local.agentgateway_domain}/oauth/callback"
          callers         = jsonencode(var.agentgateway_callers)
          llm_guard       = "127.0.0.1:${local.llm_guard_port}"
          virtual_keys = jsonencode([
            for name, models in var.agentgateway_virtual_keys : {
              key           = "$VK_${upper(replace(name, "-", "_"))}"
              metadata      = { name = name }
              allowedModels = models
            }
          ])

          hermes_a2a_callers = jsonencode(var.hermes_a2a_callers)
          hermes_a2a_tokens = jsonencode({
            for caller, name in local.hermes_a2a_names : caller => format("$%s", name)
          })
          cluster_maintainer_routes = [
            for route in local.cluster_maintainer_routes : merge(route, {
              callers = jsonencode(sort(contains(var.cluster_maintainer_a2a_callers[route.program], "agent") ? keys(var.agentgateway_callers) : tolist(var.cluster_maintainer_a2a_callers[route.program])))
              tokens = jsonencode({
                for caller in setsubtract(var.cluster_maintainer_a2a_callers[route.program], ["agent"]) :
                caller => format("$%s", local.cluster_maintainer_a2a_names["${route.program}/${caller}"])
              })
              ### `agent` is every caller without a token of its own.
              choose = contains(var.cluster_maintainer_a2a_callers[route.program], "agent") ? format(
                ".with(own, jwt.gateway_caller in own ? own[jwt.gateway_caller] : \"$%s\")",
                local.cluster_maintainer_a2a_names["${route.program}/agent"]
              ) : "[jwt.gateway_caller]"
            })
          ]
        }
      )))
    }
  )

  depends_on = [null_resource.firewall, postgresql_database.database]
}

### llm-guard: the moderation webhook agentgateway calls before each chat call.
### Apply the infrastructure root first: it makes the job's token role.
resource "nomad_job" "llm_guard" {
  # Wait until it is healthy: a bad policy file stops it at start.
  detach = false

  jobspec = templatefile(
    "${path.module}/services/llm-guard.hcl",
    merge(local.llm_proxy_vars["llm-guard"], {
      # applications/llm-guard/justfile builds and pushes THIS tag.
      llm_guard_image = "ghcr.io/jasperhg90/llm-guard:v0.2.5"
      port            = local.llm_guard_port
      model           = "local/d1-2B-MLX-4bit"
      policies_json = jsonencode({
        for name in fileset("${path.module}/services/llm-guard/policies", "*") :
        name => file("${path.module}/services/llm-guard/policies/${name}")
      })
    })
  )

  depends_on = [nomad_job.agentgateway]
}
