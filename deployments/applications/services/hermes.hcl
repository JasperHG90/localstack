job "hermes" {
  datacenters = ["localstack"]
  type        = "service"

  group "hermes" {
    # A new image takes about 1.5 minutes to pull on radxa, then the `config`
    # prestart task runs for over a minute before `hermes` starts, so Nomad's
    # default 5-minute healthy deadline failed the 0.21 and 0.22 deployments
    # while every task ran fine.
    update {
      healthy_deadline  = "10m"
      progress_deadline = "15m"
    }

    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "${hermes_hostname}"
    }

    volume "hermes_data_volume" {
      type            = "host"
      source          = "hermes_data"
      access_mode     = "single-node-writer"
      attachment_mode = "file-system"
    }

    network {
      port "gateway" {
        static = 8642
      }
      port "dashboard" {
        static = 9119
      }
    }

    # ── Prestart: sync IaC config files to the persistent volume ──
    # The main Hermes entrypoint only copies defaults when files are MISSING,
    # so writing our files here ensures they take precedence.
    task "config" {
      driver = "podman"

      lifecycle {
        hook    = "prestart"
        sidecar = false
      }

      volume_mount {
        volume      = "hermes_data_volume"
        destination = "/opt/data"
      }

      # The job's OWN Vault role, not the default `nomad-workloads`. It carries
      # both policies, because a task holds a single token and naming a role
      # replaces the default rather than adding to it. The extra policy is the
      # one read that lets this job mint its OpenViking identity token.
      vault {
        role = "hermes"
      }

      user = "0"

      config {
        image      = "ghcr.io/jasperhg90/hermes:${hermes_version}"
        entrypoint = ["/bin/sh"]
        args       = ["/tmp/setup.sh"]

        volumes = [
          "local/hermes.env:/tmp/hermes/hermes.env",
          "local/config.yaml:/tmp/hermes/config.yaml",
          "local/SOUL.md:/tmp/hermes/SOUL.md",
          "local/setup.sh:/tmp/setup.sh",
          "local/skills-bundle.tsv:/tmp/hermes/skills-bundle.tsv:ro",
          "local/model-providers:/tmp/hermes/model-providers:ro",
          "local/ask_diagnostician:/tmp/hermes/ask_diagnostician:ro",
          "local/ask_maintainer:/tmp/hermes/ask_maintainer:ro",
        ]
      }

      template {
        data = <<EOF
#!/bin/sh
set -e

mkdir -p /opt/data/sessions /opt/data/memories /opt/data/cron \
         /opt/data/hooks /opt/data/logs /opt/data/skills /opt/data/plugins

# Ensure ownership so subsequent hermes user processes can write
HERMES_UID=$(id -u hermes 2>/dev/null || echo 1000)
HERMES_GID=$(id -g hermes 2>/dev/null || echo 1000)
chown -R $HERMES_UID:$HERMES_GID /opt/data 2>/dev/null || true

cp /tmp/hermes/hermes.env /opt/data/.env
cp /tmp/hermes/config.yaml /opt/data/config.yaml
cp /tmp/hermes/SOUL.md /opt/data/SOUL.md

# IaC-managed read-only skill library. Refreshed from scratch every deploy
# so removed skills are pruned. Wired into config.yaml via
# skills.external_dirs; the agent cannot modify files here (enforced by
# Hermes: skill_manage refuses writes outside HERMES_HOME/skills).
# Writable agent skills live in /opt/data/skills/ and are never touched here.
if [ -f /tmp/hermes/skills-bundle.tsv ]; then
  rm -rf /opt/data/skills-library
  mkdir -p /opt/data/skills-library
  while IFS='|' read -r path_b64 body_b64; do
    [ -n "$path_b64" ] || continue
    skill_path=$(printf '%s' "$path_b64" | base64 -d)
    mkdir -p "/opt/data/skills-library/$skill_path"
    printf '%s' "$body_b64" | base64 -d > "/opt/data/skills-library/$skill_path/SKILL.md"
  done < /tmp/hermes/skills-bundle.tsv
fi

# External read-only library: JasperHG90/skills (public, refresh per deploy).
# Tarball avoids needing git in the image. Failure here is non-fatal: the
# agent loses access to those skills but the deploy continues.
EXT_JG_REF="${external_skills_jasperhg90_ref}"
rm -rf /opt/data/skills-library-jasperhg90
mkdir -p /opt/data/skills-library-jasperhg90
if curl -fsSL "https://github.com/JasperHG90/skills/archive/$EXT_JG_REF.tar.gz" \
   | tar xz -C /opt/data/skills-library-jasperhg90 --strip-components=1 2>/dev/null; then
  echo "hermes: external skills jasperhg90@$EXT_JG_REF synced"
else
  echo "hermes: WARN failed to fetch external skills jasperhg90@$EXT_JG_REF (continuing)"
fi

# IaC-managed model-provider profiles (e.g. the LLM gateway). Auto-discovered
# by the provider registry from $HERMES_HOME/plugins/model-providers/. Refreshed
# each deploy so the profile stays in lockstep with config.yaml.
if [ -d /tmp/hermes/model-providers ]; then
  rm -rf /opt/data/plugins/model-providers
  mkdir -p /opt/data/plugins/model-providers
  cp -r /tmp/hermes/model-providers/* /opt/data/plugins/model-providers/
  echo "hermes: model-provider plugins synced"
fi

rm -rf /opt/data/plugins/ask_diagnostician /opt/data/plugins/ask_maintainer
cp -r /tmp/hermes/ask_diagnostician /tmp/hermes/ask_maintainer /opt/data/plugins/

# Final ownership pass — everything we just wrote
chown -R $HERMES_UID:$HERMES_GID /opt/data 2>/dev/null || true

echo "hermes: config sync complete"
EOF

        destination = "local/setup.sh"
        perms       = "0755"
      }

      # --- LLM gateway model-provider profile (drop-in user plugin) ---
      # What it does is in its docstring. hermes handles fallback via
      # fallback_model.
      template {
        data = <<EOF
"""LLM gateway provider profile.

Points hermes at agentgateway through the llm-token-proxy sidecar, which adds
the job's Vault token, so hermes holds no key. Model names carry the
"<provider>/<model>" prefix, e.g. "ollama/glm-5.1:cloud" or
"gemini/gemini-flash-latest". Sessions saved before the gateway changed name
the old provider, so its name stays as an alias.

Each chat call carries the hermes session id in a header. The gateway copies it
onto the chat span, where OpenObserve reads it as the session, so its Sessions
view groups one conversation under the hermes agent. build_api_kwargs_extras is
the only hook that gets the session id per request (hermes-agent v0.23.4).
"""

from typing import Any

from providers import register_provider
from providers.base import ProviderProfile


class AgentgatewayProfile(ProviderProfile):
    def build_api_kwargs_extras(
        self, *, reasoning_config: dict | None = None, **context: Any
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        session_id = context.get("session_id")
        if not session_id:
            return {}, {}
        return {}, {
            "extra_headers": {"x-session-id": session_id}
        }


agentgateway = AgentgatewayProfile(
    name="agentgateway",
    aliases=("bifrost", "bifrost-gateway"),
    display_name="LLM Gateway",
    description="Self-hosted agentgateway LLM gateway (Ollama Cloud + Gemini)",
    env_vars=("AGENTGATEWAY_API_KEY",),
    base_url="http://127.0.0.1:${llm_proxy_port}/v1",
    default_aux_model="ollama/deepseek-v4.1-flash",
)

register_provider(agentgateway)
EOF

        destination = "local/model-providers/agentgateway/__init__.py"
      }

      template {
        data = <<EOF
${plugin_yaml}
EOF

        destination = "local/model-providers/agentgateway/plugin.yaml"
      }

      # --- the tools that ask the cluster maintainer ---
      template {
        data = <<EOF
${ask_diagnostician}
EOF

        destination = "local/ask_diagnostician/__init__.py"
      }

      template {
        data = <<EOF
${ask_diagnostician_yaml}
EOF

        destination = "local/ask_diagnostician/plugin.yaml"
      }

      template {
        data = <<EOF
${ask_maintainer}
EOF

        destination = "local/ask_maintainer/__init__.py"
      }

      template {
        data = <<EOF
${ask_maintainer_yaml}
EOF

        destination = "local/ask_maintainer/plugin.yaml"
      }

      # --- .env (secrets from Vault) ---
      template {
        data = <<EOF
{{- with secret "${telegram_secret}" }}
TELEGRAM_BOT_TOKEN={{ .Data.data.bot_token }}
{{- end }}
TELEGRAM_ALLOWED_USERS=${telegram_allowed_users}
TELEGRAM_HOME_CHANNEL=${telegram_allowed_users}
{{- with secret "${email_secret}" }}
EMAIL_ADDRESS=${hermes_email_address}
EMAIL_PASSWORD={{ .Data.data.EMAIL_PASSWORD }}
EMAIL_IMAP_HOST=imap.gmail.com
EMAIL_SMTP_HOST=smtp.gmail.com
{{- end }}
{{- with secret "${nomad_secret}" }}
NOMAD_TOKEN={{ .Data.data.token }}
{{- end }}
OPENVIKING_API_KEY=${openviking_proxy_placeholder}
OPENVIKING_ACCOUNT=${openviking_account}
OPENVIKING_USER=${openviking_user}
OPENVIKING_ENDPOINT=http://127.0.0.1:${openviking_proxy_port}
NOMAD_ADDR=http://192.168.2.30:4646
CONSUL_ADDR=http://192.168.2.30:8500
HERMES_YOLO_MODE=true
HERMES_HOME=/opt/data
AGENTGATEWAY_API_KEY=${llm_proxy_placeholder}
EOF

        destination = "local/hermes.env"
      }

      # --- config.yaml ---
      template {
        data = <<EOF
${config_yaml}
EOF

        destination = "local/config.yaml"
      }

      template {
        data        = <<-EOT
${soul_md}
EOT
        destination = "local/SOUL.md"
      }

      # One line per skill: "<base64 path>|<base64 SKILL.md body>". Both columns
      # are base64 so the "|" separator can never collide with path or markdown
      # content, and each skill stays on a single line; setup.sh reconstructs the
      # tree. Kept as a single template (the loop lives inside the heredoc) so the
      # jobspec stays valid HCL — a top-level for-directive emitting blocks is
      # unparseable by nomad fmt.
      template {
        data        = <<-EOT
%{for path, body in skills~}
${base64encode(path)}|${base64encode(body)}
%{endfor~}
EOT
        destination = "local/skills-bundle.tsv"
      }

      resources {
        cpu    = 200
        memory = 64
      }
    }

    # ── Gateway: main Hermes agent process ──
    # Uses the ORIGINAL entrypoint which creates dirs, syncs bundled skills,
    # then runs `hermes gateway run`.

    # Hermes reads its OpenViking credential from the environment, and a running
    # process cannot have its environment changed. Vault identity tokens carry
    # no lease, so consul-template re-reads one every five minutes by default and
    # every read mints a different JWT; rendering it into Hermes's env restarted
    # the task on every poll. Measured, not predicted.
    #
    # So the token lives here instead. Nomad keeps the file fresh with
    # `change_mode = "noop"`, the proxy reads it per request, and Hermes holds a
    # constant endpoint for the life of the process.
    task "ov-auth-proxy" {
      driver = "podman"

      lifecycle {
        hook    = "prestart"
        sidecar = true
      }

      vault {
        role = "hermes"
      }

      config {
        image        = "docker.io/library/python:3.13-alpine"
        network_mode = "host"
        entrypoint   = ["python3"]
        args         = ["/local/ov_auth_proxy.py"]

        volumes = [
          "local/ov_auth_proxy.py:/local/ov_auth_proxy.py:ro",
        ]
      }

      env {
        OV_UPSTREAM   = "http://${openviking_host}:1933"
        OV_TOKEN_FILE = "/secrets/ov_token"
        # The runtime calls it across the sandbox bridge. ufw admits that
        # bridge and nothing else.
        OV_LISTEN_HOST = "0.0.0.0"
        OV_LISTEN_PORT = "${openviking_proxy_port}"
      }

      template {
        data        = <<EOPROXY
${ov_auth_proxy_script}
EOPROXY
        destination = "local/ov_auth_proxy.py"
      }

      # noop is the whole point: this file changes on every consul-template
      # poll because each read mints a new token, and the proxy picks the new
      # one up on the next request without anything restarting.
      template {
        data        = <<EOTOKEN
{{- with secret "identity/oidc/token/openviking-hermes" }}{{ .Data.token }}{{ end }}
EOTOKEN
        destination = "secrets/ov_token"
        change_mode = "noop"
      }

      resources {
        cpu    = 100
        memory = 64
      }
    }

    ### Adds this job's Vault token to its model calls, on
    ### 127.0.0.1:${llm_proxy_port} (services/agentgateway/token_proxy.yaml).
    task "llm-token-proxy" {
      driver = "podman"

      lifecycle {
        hook    = "prestart"
        sidecar = true
      }

      vault {
        role = "agentgateway-hermes"
      }

      config {
        image        = "cr.agentgateway.dev/agentgateway:v${agentgateway_version}"
        args         = ["-f", "/local/proxy.json"]
        network_mode = "host"
      }

      template {
        data        = <<EOF
${llm_proxy_json}
EOF
        destination = "local/proxy.json"
      }

      ### noop: each poll mints a new token, and the proxy reads the new file by
      ### itself.
      template {
        data        = <<EOF
{{- with secret "identity/oidc/token/agentgateway-hermes" }}{{ .Data.token }}{{ end }}
EOF
        destination = "secrets/token"
        change_mode = "noop"
      }

      ### 81 MiB peak with 6 parallel calls of 3 MB.
      resources {
        cpu    = 50
        memory = 96
      }
    }

    # GitHub App installation tokens expire after an hour and Vault cannot
    # renew them, and a Nomad template re-reads one at 85 to 95% of its lease,
    # which can leave hermes 3 minutes (spike:hermes-github-app-tokens/6). This
    # task mints a new one whenever the file's token has under 20 minutes left,
    # so the file in the alloc dir always holds at least that. Only this task
    # can mint: the `hermes-github` role binds on the task name.
    task "github-token-refresher" {
      driver = "podman"

      lifecycle {
        hook    = "prestart"
        sidecar = true
      }

      vault {
        role = "hermes-github"
      }

      config {
        image        = "docker.io/library/python:3.13-alpine"
        network_mode = "host"
        entrypoint   = ["python3"]
        args         = ["/local/github_token_refresher.py"]

        volumes = [
          "local/github_token_refresher.py:/local/github_token_refresher.py:ro",
        ]
      }

      env {
        VAULT_ADDR        = "http://192.168.2.30:8200"
        VAULT_TOKEN_FILE  = "/secrets/vault_token"
        GH_VAULT_PATH     = "github/token/hermes"
        GH_TOKEN_FILE     = "${github_token_file}"
        GH_MARGIN_SECONDS = "1200"
      }

      template {
        data        = <<EOREFRESHER
${github_token_refresher_script}
EOREFRESHER
        destination = "local/github_token_refresher.py"
      }

      resources {
        cpu    = 50
        memory = 32
      }
    }

    task "hermes" {
      driver = "podman"

      volume_mount {
        volume      = "hermes_data_volume"
        destination = "/opt/data"
      }

      service {
        name    = "hermes"
        port    = "gateway"
        address = "${hermes_host}"

        tags = ["http", "hermes", "agent"]

        check {
          type     = "tcp"
          port     = "gateway"
          interval = "15s"
          timeout  = "5s"
        }
      }

      # The job's OWN Vault role, not the default `nomad-workloads`. It carries
      # both policies, because a task holds a single token and naming a role
      # replaces the default rather than adding to it. The extra policy is the
      # one read that lets this job mint its OpenViking identity token.
      vault {
        role = "hermes"
      }


      template {
        data = <<EOF
{{- with secret "${telegram_secret}" }}
TELEGRAM_BOT_TOKEN={{ .Data.data.bot_token }}
{{- end }}
{{- with secret "${email_secret}" }}
EMAIL_PASSWORD={{ .Data.data.EMAIL_PASSWORD }}
{{- end }}
{{- with secret "${nomad_secret}" }}
NOMAD_TOKEN={{ .Data.data.token }}
{{- end }}
OPENVIKING_API_KEY=${openviking_proxy_placeholder}
OPENVIKING_ACCOUNT=${openviking_account}
OPENVIKING_USER=${openviking_user}
{{- with secret "${api_server_secret}" }}
API_SERVER_KEY={{ .Data.data.key }}
{{- end }}
AGENTGATEWAY_API_KEY=${llm_proxy_placeholder}
{{- with secret "${a2a_secret}" }}
A2A_PEER_TOKENS={{ .Data.data.peer_tokens }}
{{- end }}
{{- with secret "${maintainer_report_secret}" }}
WEBHOOK_SECRET={{ .Data.data.secret }}
{{- end }}
{{- with secret "${diagnosis_report_secret}" }}
DIAGNOSIS_WEBHOOK_SECRET={{ .Data.data.secret }}
{{- end }}
EOF

        destination = "secrets/file.env"
        env         = true
      }

      # Prune bundled skills overridden by IaC skills-library, then run gateway.
      # The base image's entrypoint runs skills_sync.py which copies bundled
      # skills into /opt/data/skills/. Several of those collide with skills we
      # ship via skills-library, and Hermes refuses to load ambiguous names —
      # silently breaking cron jobs like hermes-watcher and cluster-watchdog.
      # We invoke the prune AFTER entrypoint setup (entrypoint execs $@ if $1
      # is on PATH) so the venv is active and skills_sync.py has already run.
      template {
        data        = <<-EOT
          #!/bin/sh
          set -e
          # Without it Hermes would take the reference in config.yaml, which is in
          # git, as the secret. With an empty one its webhook would not start.
          case "$DIAGNOSIS_WEBHOOK_SECRET" in
            "" | "$"*) echo "DIAGNOSIS_WEBHOOK_SECRET has no value" >&2; exit 1 ;;
          esac
          if [ -d /opt/data/skills-library ]; then
            find /opt/data/skills-library -name SKILL.md \
              | sed -e 's|^/opt/data/skills-library/||' -e 's|/SKILL.md$||' \
              | while IFS= read -r rel; do
                  if [ -e "/opt/data/skills/$rel" ]; then
                    echo "prune: /opt/data/skills/$rel (overridden by IaC)"
                    rm -rf "/opt/data/skills/$rel"
                  fi
                done
          fi
          # The refresher starts alongside; give it a moment to write the
          # GitHub token before the MCP server first reads it.
          i=0
          while [ ! -s ${github_token_file} ] && [ $i -lt 60 ]; do i=$((i+1)); sleep 1; done
          exec hermes gateway run
        EOT
        destination = "local/start-hermes.sh"
        perms       = "0755"
      }

      template {
        data        = <<EOGITCONFIG
${gitconfig}
EOGITCONFIG
        destination = "local/gitconfig"
      }

      # uid 10000 is the image's `hermes` user. ssh refuses a key that others
      # can read.
      template {
        data        = <<EOF
{{- with secret "${runtime_ssh_secret}" }}{{ .Data.data.private_key }}{{ end }}
EOF
        destination = "secrets/runtime_key"
        perms       = "0400"
        uid         = 10000
        gid         = 10000
      }

      template {
        data        = <<EOF
${runtime_known_host}
EOF
        destination = "local/ssh_known_hosts"
      }

      # Hermes shares one SSH connection and sets no keepalive. When the runtime
      # restarts, the peer vanishes and every command hangs for 11 minutes.
      template {
        data        = <<EOF
Host *
  ServerAliveInterval 5
  ServerAliveCountMax 3
EOF
        destination = "local/ssh_keepalive.conf"
      }

      env {
        HERMES_HOME            = "/opt/data"
        HERMES_YOLO_MODE       = "true"
        OPENVIKING_ENDPOINT    = "http://127.0.0.1:${openviking_proxy_port}"
        NOMAD_ADDR             = "http://192.168.2.30:4646"
        CONSUL_ADDR            = "http://192.168.2.30:8500"
        TELEGRAM_ALLOWED_USERS = "${telegram_allowed_users}"
        TELEGRAM_HOME_CHANNEL  = "${telegram_allowed_users}"
        EMAIL_ADDRESS          = "${hermes_email_address}"
        EMAIL_IMAP_HOST        = "imap.gmail.com"
        EMAIL_SMTP_HOST        = "smtp.gmail.com"
        DIGEST_EMAIL           = "${hermes_digest_email}"
        API_SERVER_ENABLED     = "true"
        API_SERVER_HOST        = "0.0.0.0"
        GATEWAY_HEALTH_TIMEOUT = "5"

        # Other agents reach Hermes through agentgateway, which runs on this
        # node. The reply timeout stays under HAProxy's 600s.
        A2A_HOST          = "127.0.0.1"
        A2A_PORT          = "9900"
        A2A_TRUSTED_PEERS = "${a2a_callers}"
        A2A_PUBLIC_URL    = "${a2a_public_url}"
        A2A_AGENT_NAME    = "Hermes"
        A2A_REPLY_TIMEOUT = "570"

        # The dashboard is what Hermes Desktop connects to. s6 supervises it
        # beside the gateway once HERMES_DASHBOARD is set. It binds 0.0.0.0:9119
        # and refuses to start on that bind without an auth provider.
        HERMES_DASHBOARD                = "1"
        HERMES_DASHBOARD_OIDC_ISSUER    = "${vault_oidc_issuer}"
        HERMES_DASHBOARD_OIDC_CLIENT_ID = "${hermes_dashboard_oidc_client_id}"
        HERMES_DASHBOARD_OIDC_SCOPES    = "openid email"
      }

      config {
        image        = "ghcr.io/jasperhg90/hermes:${hermes_version}"
        args         = ["sh", "/local/start-hermes.sh"]
        network_mode = "host"
        shm_size     = "1g"
        force_pull   = true

        volumes = [
          "local/start-hermes.sh:/local/start-hermes.sh:ro",
          "local/gitconfig:/etc/gitconfig:ro",
          "local/ssh_known_hosts:/etc/ssh/ssh_known_hosts:ro",
          "local/ssh_keepalive.conf:/etc/ssh/ssh_config.d/keepalive.conf:ro",
        ]
      }

      # The gateway and one voice transcription peak at 1.34 GB together. Shell,
      # Python and browser memory is the hermes-runtime job's.
      resources {
        cpu    = 2000
        memory = 1536
      }
    }
  }
}
