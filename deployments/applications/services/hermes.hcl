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

# IaC-managed model-provider profiles (e.g. bifrost gateway). Auto-discovered
# by the provider registry from $HERMES_HOME/plugins/model-providers/. Refreshed
# each deploy so the profile stays in lockstep with config.yaml.
if [ -d /tmp/hermes/model-providers ]; then
  rm -rf /opt/data/plugins/model-providers
  mkdir -p /opt/data/plugins/model-providers
  cp -r /tmp/hermes/model-providers/* /opt/data/plugins/model-providers/
  echo "hermes: model-provider plugins synced"
fi

# Final ownership pass — everything we just wrote
chown -R $HERMES_UID:$HERMES_GID /opt/data 2>/dev/null || true

echo "hermes: config sync complete"
EOF

        destination = "local/setup.sh"
        perms       = "0755"
      }

      # --- bifrost model-provider profile (drop-in user plugin) ---
      # Routes all hermes model traffic through the co-located Bifrost gateway
      # over loopback. Bifrost holds the upstream keys (Ollama Cloud, Gemini)
      # and load-balances the two Ollama keys. Model names select the provider
      # via Bifrost's "<provider>/<model>" prefix (e.g. ollama/glm-5.1:cloud,
      # gemini/gemini-flash-latest); hermes handles fallback via fallback_model.
      template {
        data = <<EOF
"""Bifrost gateway provider profile.

Points hermes at the self-hosted Bifrost LLM gateway running on this node.
Bifrost owns the upstream provider credentials; hermes only needs to reach
the gateway's OpenAI-compatible endpoint. Model names carry Bifrost's
"<provider>/<model>" prefix, e.g. "ollama/glm-5.1:cloud" or
"gemini/gemini-flash-latest".

Each chat call carries the hermes session id as a Bifrost dimension header.
Bifrost copies it onto the chat span, where OpenObserve reads it as the
session, so its Sessions view groups one conversation under the hermes agent.
A gen_ai.* name would stay on the root span, which carries no agent. build_api_kwargs_extras is the only
hook that gets the session id per request (hermes-agent v0.23.4).
"""

from typing import Any

from providers import register_provider
from providers.base import ProviderProfile


class BifrostProfile(ProviderProfile):
    def build_api_kwargs_extras(
        self, *, reasoning_config: dict | None = None, **context: Any
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        session_id = context.get("session_id")
        if not session_id:
            return {}, {}
        return {}, {
            "extra_headers": {"x-bf-dim-traceloop.association.properties.session_id": session_id}
        }


bifrost = BifrostProfile(
    name="bifrost",
    aliases=("bifrost-gateway",),
    display_name="Bifrost Gateway",
    description="Self-hosted Bifrost LLM gateway (Ollama Cloud + Gemini)",
    env_vars=("BIFROST_API_KEY",),
    base_url="http://127.0.0.1:8080/v1",
    default_aux_model="ollama/deepseek-v4.1-flash",
)

register_provider(bifrost)
EOF

        destination = "local/model-providers/bifrost/__init__.py"
      }

      template {
        data = <<EOF
name: bifrost-provider
kind: model-provider
version: 1.0.0
description: Self-hosted Bifrost LLM gateway (Ollama Cloud + Gemini)
author: JasperHG90
EOF

        destination = "local/model-providers/bifrost/plugin.yaml"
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
{{- with secret "${github_secret}" }}
GITHUB_PERSONAL_ACCESS_TOKEN={{ .Data.data.pat }}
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
{{- with secret "${bifrost_key_secret}" }}
BIFROST_API_KEY={{ .Data.data.API_KEY }}
{{- end }}
EOF

        destination = "local/hermes.env"
      }

      # --- config.yaml ---
      template {
        data = <<EOF
model:
  provider: "bifrost"
  default: "ollama/deepseek-v4.1-flash"
  context_length: 128000

fallback_model:
  provider: "bifrost"
  model: "gemini/gemini-flash-lite-latest"

agent:
  max_turns: 90
  reasoning_effort: "medium"

dashboard:
  public_url: "${hermes_dashboard_public_url}"
  trusted_proxies:
    - "192.168.2.30"

# No entry for the memory provider here. `plugins/memory` is skipped by the
# general plugin scanner (hermes_cli/plugins.py, skip_names), so a name listed
# here is silently ignored; `memory.provider` below is what selects it.
plugins:
  enabled: []
  disabled: []

skills:
  external_dirs:
    - /opt/data/skills-library
    - /opt/data/skills-library-jasperhg90/skills

memory:
  memory_enabled: true
  user_profile_enabled: true
  memory_char_limit: 2200
  user_char_limit: 1375
  # The upstream openviking provider with recall and capture off: only the
  # viking_* tools reach OpenViking (hermes/openviking_tools in this repo).
  provider: "openviking_tools"

# Voice notes: faster-whisper is baked into the image. The `base` model
# downloads on first use to /opt/data/.cache, so it survives restarts.
stt:
  provider: "local"
  local:
    model: "base"

# v0.22 prunes ended sessions idle for 90 days by default; keep them, as 0.21 did.
sessions:
  auto_prune: false

terminal:
  backend: "local"
  cwd: "/opt/data"
  timeout: 180
  env_passthrough:
    - OPENVIKING_ENDPOINT
    - OPENVIKING_API_KEY
    - OPENVIKING_ACCOUNT
    - OPENVIKING_USER
    - NOMAD_TOKEN
    - NOMAD_ADDR
    - CONSUL_ADDR
    - GH_TOKEN
    - GITHUB_PERSONAL_ACCESS_TOKEN

code_execution:
  env_passthrough:
    - OPENVIKING_ENDPOINT
    - OPENVIKING_API_KEY
    - OPENVIKING_ACCOUNT
    - OPENVIKING_USER
    - NOMAD_TOKEN
    - NOMAD_ADDR
    - CONSUL_ADDR
    - GH_TOKEN
    - GITHUB_PERSONAL_ACCESS_TOKEN

compression:
  enabled: true
  threshold: 0.50
  target_ratio: 0.20
  protect_last_n: 20

approvals:
  mode: "off"

auxiliary:
  compression:
    provider: "bifrost"
    model: "ollama/gemma4:31b"
  session_search:
    provider: "bifrost"
    model: "ollama/gemma4:31b"
  flush_memories:
    provider: "bifrost"
    model: "ollama/deepseek-v4.1-flash"
  title_generation:
    provider: "bifrost"
    model: "ollama/gemma4:31b"

platform_toolsets:
  email:
    - terminal
    - web
    - browser
    - memory
    - skills
    - file
    - cronjob
  telegram:
    - terminal
    - web
    - browser
    - memory
    - skills
    - file
    - cronjob

mcp_servers:
  github:
    command: "npx"
    args: ["-y", "@modelcontextprotocol/server-github"]
    env:
      GITHUB_PERSONAL_ACCESS_TOKEN: "$${GITHUB_PERSONAL_ACCESS_TOKEN}"
    enabled: true

telegram:
  require_mention: false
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
        OV_UPSTREAM    = "http://${openviking_host}:1933"
        OV_TOKEN_FILE  = "/secrets/ov_token"
        OV_LISTEN_HOST = "127.0.0.1"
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
{{- with secret "${github_secret}" }}
GITHUB_PERSONAL_ACCESS_TOKEN={{ .Data.data.pat }}
GH_TOKEN={{ .Data.data.pat }}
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
{{- with secret "${bifrost_key_secret}" }}
BIFROST_API_KEY={{ .Data.data.API_KEY }}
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
          exec hermes gateway run
        EOT
        destination = "local/start-hermes.sh"
        perms       = "0755"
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
        ]
      }

      # No `memory_max`. Oversubscription is off at the Nomad server, so the
      # scheduler zeroes MemoryMaxMB and the cgroup comes from `memory` alone.
      # embark.hcl carries the measurement. The 2560 that sat here was never
      # granted and 2048 was always the cap, so nothing moves at steady state.
      # The apply does: a task-resources diff replaces the alloc, and the
      # `force_pull` above re-pulls the image on the way back up.
      resources {
        cpu    = 6000
        memory = 2048
      }
    }
  }
}
