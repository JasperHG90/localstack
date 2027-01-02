# Both programs of Hermes, the gateway and the dashboard, run the agent, so both get this.
locals {
  hermes_secrets = <<EOF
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
{{- with secret "${approvals_secret}" }}
HERMES_APPROVALS_API_KEY={{ .Data.data.API_KEY }}
{{- end }}
{{- with secret "${a2a_secret}" }}
A2A_PEER_TOKENS={{ .Data.data.peer_tokens }}
{{- end }}
{{- with secret "${maintainer_report_secret}" }}
WEBHOOK_SECRET={{ .Data.data.secret }}
{{- end }}
{{- with secret "${diagnosis_report_secret}" }}
DIAGNOSIS_WEBHOOK_SECRET={{ .Data.data.secret }}
{{- end }}
{{- with secret "${trace_report_secret}" }}
TRACES_WEBHOOK_SECRET={{ .Data.data.secret }}
{{- end }}
{{- with secret "${github_triage_secret}" }}
GITHUB_TRIAGE_WEBHOOK_SECRET={{ .Data.data.secret }}
{{- end }}
{{- with secret "${github_ship_secret}" }}
GITHUB_SHIP_WEBHOOK_SECRET={{ .Data.data.secret }}
{{- end }}
EOF

  hermes_ssh_key = <<EOF
{{- with secret "${runtime_ssh_secret}" }}{{ .Data.data.private_key }}{{ end }}
EOF

  hermes_env = {
    # The image set these.
    HOME                    = "/opt/data"
    HERMES_WRITE_SAFE_ROOT  = "/opt/data"
    HERMES_WEB_DIST         = "${hermes_install}/web"
    HERMES_TUI_DIR          = "${hermes_install}/tui"
    PYTHONUNBUFFERED        = "1"
    PYTHONDONTWRITEBYTECODE = "1"
    PATH                    = "${hermes_install}/bin:${hermes_install}/src/.venv/bin:${hermes_install}/node/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    # The container had no local time, and the Mac has Dutch time.
    TZ                = "UTC"
    GIT_CONFIG_SYSTEM = "$${NOMAD_TASK_DIR}/gitconfig"

    HERMES_HOME            = "/opt/data"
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
    # At least terminal.timeout in config.yaml. Hermes's own cap is 600.
    TERMINAL_MAX_FOREGROUND_TIMEOUT = "900"

    # Other agents reach Hermes through agentgateway and the tunnel below. The
    # reply timeout stays under HAProxy's 600s.
    A2A_HOST          = "127.0.0.1"
    A2A_PORT          = "9900"
    A2A_TRUSTED_PEERS = "${a2a_callers}"
    A2A_PUBLIC_URL    = "${a2a_public_url}"
    A2A_AGENT_NAME    = "Hermes"
    A2A_REPLY_TIMEOUT = "570"

    HERMES_DASHBOARD_OIDC_ISSUER    = "${vault_oidc_issuer}"
    HERMES_DASHBOARD_OIDC_CLIENT_ID = "${hermes_dashboard_oidc_client_id}"
    HERMES_DASHBOARD_OIDC_SCOPES    = "openid email"
  }
}

job "hermes" {
  datacenters = ["localstack"]
  type        = "service"
  node_pool   = "macbook"

  group "hermes" {
    # `delay`: on macOS a port stays reserved in TIME_WAIT for about 30 seconds
    # after a connection on it closes (net.inet.tcp.msl is 15000). The old
    # gateway has exited, but Hermes binds without SO_REUSEADDR, so its bind
    # fails with errno 48 during that time. start-hermes.sh waits for 8642 to be
    # free and fails loudly instead of letting Hermes park the API server, so
    # retry until the port is free.
    restart {
      attempts = 10
      interval = "5m"
      delay    = "10s"
      mode     = "delay"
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
      driver = "raw_exec"

      lifecycle {
        hook    = "prestart"
        sidecar = false
      }

      # The job's OWN Vault role, not the default `nomad-workloads`. It carries
      # both policies, because a task holds a single token and naming a role
      # replaces the default rather than adding to it. The extra policy is the
      # one read that lets this job mint its OpenViking identity token.
      vault {
        role = "hermes"
      }

      config {
        command = "/bin/sh"
        args    = ["$${NOMAD_TASK_DIR}/setup.sh"]
      }

      template {
        data = <<EOF
#!/bin/sh
set -e

# First, so that a stop here changes nothing. Hermes says nothing about a plugin it
# cannot find, and would run without the loop's gates.
KMCTL_PLUGIN="${hermes_install}/kmctl/packages/kmctl/apm"
for folder in "${hermes_loop_plugin}/hermes" "${hermes_loop_plugin}/skills" \
              "${hermes_loop_plugin}/agents" "$KMCTL_PLUGIN"; do
  if [ ! -d "$folder" ]; then
    echo "hermes: $folder is missing: run \`just macbook\` in bootstrap/" >&2
    exit 1
  fi
done

mkdir -p /opt/data/sessions /opt/data/memories /opt/data/cron \
         /opt/data/hooks /opt/data/logs /opt/data/skills /opt/data/plugins

cd "$NOMAD_TASK_DIR"
cp hermes.env /opt/data/.env
cp config.yaml /opt/data/config.yaml
cp SOUL.md /opt/data/SOUL.md
chmod 0600 /opt/data/.env /opt/data/config.yaml

# The ssh settings that name this file are the role macos_hermes's.
mkdir -p -m 0700 /opt/data/.ssh
cp runtime_known_hosts /opt/data/.ssh/runtime_known_hosts

# IaC-managed read-only skill library. Refreshed from scratch every deploy
# so removed skills are pruned. Wired into config.yaml via
# skills.external_dirs; the agent cannot modify files here (enforced by
# Hermes: skill_manage refuses writes outside HERMES_HOME/skills).
# Writable agent skills live in /opt/data/skills/ and are never touched here.
if [ -f skills-bundle.tsv ]; then
  rm -rf /opt/data/skills-library
  mkdir -p /opt/data/skills-library
  while IFS='|' read -r path_b64 body_b64; do
    [ -n "$path_b64" ] || continue
    skill_path=$(printf '%s' "$path_b64" | base64 -d)
    mkdir -p "/opt/data/skills-library/$skill_path"
    printf '%s' "$body_b64" | base64 -d > "/opt/data/skills-library/$skill_path/SKILL.md"
  done < skills-bundle.tsv
fi

# External read-only library: JasperHG90/skills (public, refresh per deploy).
# Failure here is non-fatal: the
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
if [ -d model-providers ]; then
  rm -rf /opt/data/plugins/model-providers
  mkdir -p /opt/data/plugins/model-providers
  cp -r model-providers/* /opt/data/plugins/model-providers/
  echo "hermes: model-provider plugins synced"
fi

rm -rf /opt/data/plugins/approval_no_fallback \
       /opt/data/plugins/ask_analyst /opt/data/plugins/ask_diagnostician /opt/data/plugins/ask_maintainer \
       /opt/data/plugins/github_triage /opt/data/plugins/mac_tools_guard
cp -r approval_no_fallback ask_analyst ask_diagnostician ask_maintainer github_triage mac_tools_guard /opt/data/plugins/

# Unpacks a pinned commit into the folder $1. Arguments: folder, repository, commit, SHA-256.
fetch() {
  curl -fsSL --max-time 120 -o "$1.tar.gz" "https://github.com/$2/archive/$3.tar.gz" \
    && echo "$4  $1.tar.gz" | shasum -a 256 -c - \
    && mkdir -p "$1" && tar xzf "$1.tar.gz" -C "$1" --strip-components=1
}

# When a download fails, the plugins of the last deploy stay.

# A link, because the plugin reads the skills and agents beside its real folder.
rm -rf /opt/data/plugins/loop-harness
ln -s "${hermes_loop_plugin}/hermes" /opt/data/plugins/loop-harness
rm -rf /opt/data/plugins/kmctl
ln -s "$KMCTL_PLUGIN" /opt/data/plugins/kmctl

# Plugins of Nous Research. Hermes Desktop does not read their pages from here.
LABS_REF="114e41d364297704c6da20bb7ca611fed70fe5d2"
LABS_SHA256="4a59e5e9dc0957df648afeabc14290063463257ffebc842db4de3281271971f8"
if fetch labs NousResearch/hermes-labs-plugins "$LABS_REF" "$LABS_SHA256"; then
  for plugin in inbox market-desk; do
    rm -rf /opt/data/plugins/$plugin
    cp -r labs/$plugin /opt/data/plugins/
  done
  echo "hermes: hermes-labs-plugins@$LABS_REF synced"
else
  echo "hermes: WARN failed to fetch hermes-labs-plugins@$LABS_REF (continuing)"
fi

# Asks the decision model in auxiliary.approval of config.yaml (ADR 0092).
JEV_REF="f4e2d75bf14b13b2336464a5baeb3c11e967ad36"
JEV_SHA256="319904ce31df1dafa748751bb37b30f8ed4aae8eac7cea235ae52f01eabbc2fd"
if fetch jev anpicasso/hermes-jev-approvals "$JEV_REF" "$JEV_SHA256"; then
  rm -rf /opt/data/plugins/jev-approvals
  cp -r jev/plugin /opt/data/plugins/jev-approvals
  echo "hermes: hermes-jev-approvals@$JEV_REF synced"
else
  echo "hermes: WARN failed to fetch hermes-jev-approvals@$JEV_REF (continuing)"
fi

# On trial: lets Hermes come back to a chat by itself. Its limits are in config.yaml.
HEARTBEAT_REF="2caa79e6e8e94736808183356e04c2b188f82a64"
HEARTBEAT_SHA256="80a3f050d7b88132d23122f4323735a5d189bfe828afe377929d7c37dd1fdc86"
if fetch heartbeat electricsheephq/heartbeat2 "$HEARTBEAT_REF" "$HEARTBEAT_SHA256"; then
  rm -rf /opt/data/plugins/heartbeat2
  cp -r heartbeat /opt/data/plugins/heartbeat2
  echo "hermes: heartbeat2@$HEARTBEAT_REF synced"
else
  echo "hermes: WARN failed to fetch heartbeat2@$HEARTBEAT_REF (continuing)"
fi

# Reads web pages, from the job hermes-forage. Its is_available() has to say no, or Hermes searches
# with it too (spike:hermes-forage/7).
FORAGE_REF="52a543779b259bfc77f2a94cacd0128a7f0d12aa"
FORAGE_SHA256="e373194ad1a65ab1814c1e2667f86c474ebcd20b15f6f64ac4a5f07a04a5c83a"
if fetch forage aldemaroc/forage "$FORAGE_REF" "$FORAGE_SHA256" \
  && sed '/def is_available(self) -> bool:/{n;s/return bool(_forage_url())$/return False/;}' \
    forage/plugins/web/forage/provider.py > forage.py \
  && ! cmp -s forage.py forage/plugins/web/forage/provider.py; then
  cp forage.py forage/plugins/web/forage/provider.py
  rm -rf /opt/data/plugins/web-forage
  cp -r forage/plugins/web/forage /opt/data/plugins/web-forage
  echo "hermes: forage@$FORAGE_REF synced"
else
  echo "hermes: WARN failed to fetch or change forage@$FORAGE_REF (continuing)"
fi
# Without the plugin, Hermes keeps its free services for pages.
[ -d /opt/data/plugins/web-forage ] || grep -v '"extract_backend"' config.yaml > /opt/data/config.yaml
rm -rf labs labs.tar.gz jev jev.tar.gz heartbeat heartbeat.tar.gz forage forage.tar.gz forage.py

for profile in triage ship; do
  rm -rf /opt/data/profiles/$profile/plugins
  mkdir -p /opt/data/profiles/$profile/plugins
  cp -r github_triage model-providers /opt/data/profiles/$profile/plugins/
  cp "$profile"_profile.yaml /opt/data/profiles/$profile/config.yaml
  cp profile.env /opt/data/profiles/$profile/.env
  chmod 0600 /opt/data/profiles/$profile/.env /opt/data/profiles/$profile/config.yaml
done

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
the only hook that gets the session id per request (hermes-agent v1.1.2).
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
${ask_analyst}
EOF

        destination = "local/ask_analyst/__init__.py"
      }

      template {
        data = <<EOF
${ask_analyst_yaml}
EOF

        destination = "local/ask_analyst/plugin.yaml"
      }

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

      template {
        data = <<EOF
${github_triage}
EOF

        destination = "local/github_triage/__init__.py"
      }

      template {
        data = <<EOF
${github_ship}
EOF

        destination = "local/github_triage/ship.py"
      }

      template {
        data = <<EOF
${github_triage_yaml}
EOF

        destination = "local/github_triage/plugin.yaml"
      }

      template {
        data = <<EOF
${mac_tools_guard}
EOF

        destination = "local/mac_tools_guard/__init__.py"
      }

      template {
        data = <<EOF
${mac_tools_guard_yaml}
EOF

        destination = "local/mac_tools_guard/plugin.yaml"
      }

      template {
        data = <<EOF
${approval_no_fallback}
EOF

        destination = "local/approval_no_fallback/__init__.py"
      }

      template {
        data = <<EOF
${approval_no_fallback_yaml}
EOF

        destination = "local/approval_no_fallback/plugin.yaml"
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

      # A profile gets no other variable of the job.
      template {
        data = <<EOF
AGENTGATEWAY_API_KEY=${llm_proxy_placeholder}
NOMAD_ALLOC_DIR={{ env "NOMAD_ALLOC_DIR" }}
EOF

        destination = "local/profile.env"
      }

      template {
        data = <<EOF
${triage_profile_yaml}
EOF

        destination = "local/triage_profile.yaml"
      }

      template {
        data = <<EOF
${ship_profile_yaml}
EOF

        destination = "local/ship_profile.yaml"
      }

      template {
        data        = <<EOF
${runtime_known_hosts}
EOF
        destination = "local/runtime_known_hosts"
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
      driver = "raw_exec"

      lifecycle {
        hook    = "prestart"
        sidecar = true
      }

      vault {
        role = "hermes"
      }

      config {
        command = "${hermes_install}/src/.venv/bin/python"
        args    = ["-I", "-u", "$${NOMAD_TASK_DIR}/ov_auth_proxy.py"]
      }

      env {
        OV_UPSTREAM    = "https://${openviking_domain}"
        OV_TOKEN_FILE  = "$${NOMAD_SECRETS_DIR}/ov_token"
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
    ### 127.0.0.1:${llm_proxy_port}. agentgateway, which the other jobs use for this, has no
    ### build for an Intel Mac.
    task "llm-token-proxy" {
      driver = "raw_exec"

      lifecycle {
        hook    = "prestart"
        sidecar = true
      }

      vault {
        role = "agentgateway-hermes"
      }

      config {
        command = "${hermes_install}/src/.venv/bin/python"
        args    = ["-I", "-u", "$${NOMAD_TASK_DIR}/ov_auth_proxy.py"]
      }

      env {
        OV_UPSTREAM    = "https://${agentgateway_domain}"
        OV_TOKEN_FILE  = "$${NOMAD_SECRETS_DIR}/token"
        OV_LISTEN_PORT = "${llm_proxy_port}"
      }

      template {
        data        = <<EOPROXY
${ov_auth_proxy_script}
EOPROXY
        destination = "local/ov_auth_proxy.py"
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
      driver = "raw_exec"

      lifecycle {
        hook    = "prestart"
        sidecar = true
      }

      vault {
        role = "hermes-github"
      }

      config {
        command = "${hermes_install}/src/.venv/bin/python"
        args    = ["-I", "-u", "$${NOMAD_TASK_DIR}/github_token_refresher.py"]
      }

      env {
        VAULT_ADDR        = "http://192.168.2.30:8200"
        VAULT_TOKEN_FILE  = "$${NOMAD_SECRETS_DIR}/vault_token"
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

    # The sandbox pushes through this, so it needs no token (ADR 0080).
    task "git-push-proxy" {
      driver = "raw_exec"

      lifecycle {
        hook    = "prestart"
        sidecar = true
      }

      config {
        command = "${hermes_install}/src/.venv/bin/python"
        args    = ["-I", "-u", "$${NOMAD_TASK_DIR}/git_push_proxy.py"]
      }

      env {
        GH_TOKEN_FILE   = "${github_token_file}"
        GIT_OWNER       = "JasperHG90"
        GIT_BRANCHES    = "${git_push_branches}"
        GIT_LISTEN_PORT = "${git_push_proxy_port}"
      }

      template {
        data        = <<EOPUSH
${git_push_proxy_script}
EOPUSH
        destination = "local/git_push_proxy.py"
      }

      resources {
        cpu    = 100
        memory = 64
      }
    }

    task "hermes" {
      driver = "raw_exec"

      service {
        name     = "hermes"
        port     = "gateway"
        provider = "nomad"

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
        data        = local.hermes_secrets
        destination = "secrets/file.env"
        env         = true
      }

      # skills_sync.py copies Hermes's bundled skills into /opt/data/skills. Several
      # collide with skills we ship via skills-library, and Hermes refuses to load
      # ambiguous names, which silently breaks cron jobs like hermes-watcher and
      # cluster-watchdog. So the prune comes after it. The image's start-up ran the first
      # two scripts.
      template {
        data        = <<-EOT
          #!/bin/sh
          set -e
          # On macOS a port stays reserved in TIME_WAIT for about 30 seconds
          # after a connection on it closes (net.inet.tcp.msl is 15000). The old
          # gateway has exited, but Hermes binds without SO_REUSEADDR, so its
          # bind fails with errno 48 during that time. Check with a plain bind
          # like Hermes, wait for 8642 to be free, and fail the task if it is
          # still held: Hermes would otherwise log a bind error, park the API
          # server and keep running.
          i=0
          while ! python -c '
          import socket, sys
          s = socket.socket()
          try:
              s.bind(("0.0.0.0", 8642))
          except OSError:
              sys.exit(1)
          finally:
              s.close()
          '; do
            if [ $i -ge 45 ]; then
              echo "hermes: port 8642 is still in use after $i s; refusing to start" >&2
              exit 1
            fi
            sleep 1
            i=$((i + 1))
          done
          # Without one of them Hermes would take the reference in config.yaml, which is in
          # git, as the secret. With an empty one its webhook would not start.
          case "$DIAGNOSIS_WEBHOOK_SECRET" in
            "" | "$"*) echo "DIAGNOSIS_WEBHOOK_SECRET has no value" >&2; exit 1 ;;
          esac
          case "$TRACES_WEBHOOK_SECRET" in
            "" | "$"*) echo "TRACES_WEBHOOK_SECRET has no value" >&2; exit 1 ;;
          esac
          case "$GITHUB_TRIAGE_WEBHOOK_SECRET" in
            "" | "$"*) echo "GITHUB_TRIAGE_WEBHOOK_SECRET has no value" >&2; exit 1 ;;
          esac
          case "$GITHUB_SHIP_WEBHOOK_SECRET" in
            "" | "$"*) echo "GITHUB_SHIP_WEBHOOK_SECRET has no value" >&2; exit 1 ;;
          esac
          cd ${hermes_install}/src
          python scripts/docker_config_migrate.py || echo "WARN: config migration failed"
          python tools/skills_sync.py || echo "WARN: skills sync failed"
          cd /opt/data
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
          while [ ! -s "${github_token_file}" ] && [ $i -lt 60 ]; do i=$((i+1)); sleep 1; done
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

      template {
        data        = local.hermes_ssh_key
        destination = "secrets/runtime_key"
        perms       = "0400"
      }

      env = local.hermes_env

      # Nomad's default is SIGINT.
      kill_signal  = "SIGTERM"
      kill_timeout = "20s"

      config {
        command = "/bin/sh"
        args    = ["$${NOMAD_TASK_DIR}/start-hermes.sh"]
      }

      # The gateway and one voice transcription peak at 1.34 GB together. Shell,
      # Python and browser memory is the hermes-runtime job's.
      resources {
        cpu    = 2000
        memory = 1536
      }
    }

    # What Hermes Desktop connects to. It refuses to start on 0.0.0.0 without an auth
    # provider.
    task "dashboard" {
      driver = "raw_exec"

      service {
        name     = "hermes-dashboard"
        port     = "dashboard"
        provider = "nomad"

        check {
          type     = "tcp"
          port     = "dashboard"
          interval = "15s"
          timeout  = "5s"
        }
      }

      vault {
        role = "hermes"
      }

      template {
        data        = local.hermes_secrets
        destination = "secrets/file.env"
        env         = true
      }

      template {
        data        = <<EOGITCONFIG
${gitconfig}
EOGITCONFIG
        destination = "local/gitconfig"
      }

      env = local.hermes_env

      kill_signal = "SIGTERM"

      config {
        command  = "${hermes_install}/src/.venv/bin/hermes"
        args     = ["dashboard", "--host", "0.0.0.0", "--port", "9119", "--no-open"]
        work_dir = "/opt/data"
      }

      resources {
        cpu    = 500
        memory = 512
      }
    }
  }

  # agentgateway dials Hermes's A2A and webhook listeners on its own loopback, and this
  # brings them there (ADR 0075). The key can open these two and nothing else
  # (bootstrap/roles/hermes_tunnel). A group of its own, so that a tunnel that is down
  # leaves Hermes running.
  group "tunnel" {
    restart {
      attempts = 10
      interval = "5m"
      delay    = "10s"
      mode     = "delay"
    }

    task "tunnel" {
      driver = "raw_exec"

      config {
        command = "/usr/bin/ssh"
        args = [
          "-F", "none", "-N", "-T",
          "-i", "${tunnel_dir}/tunnel_key",
          "-o", "IdentitiesOnly=yes",
          "-o", "BatchMode=yes",
          "-o", "StrictHostKeyChecking=yes",
          "-o", "UserKnownHostsFile=${tunnel_dir}/tunnel_known_hosts",
          "-o", "ConnectTimeout=10",
          "-o", "ExitOnForwardFailure=yes",
          "-o", "ServerAliveInterval=15",
          "-o", "ServerAliveCountMax=3",
          "-R", "127.0.0.1:9900:127.0.0.1:9900",
          "-R", "127.0.0.1:8644:127.0.0.1:8644",
          "hermes-tunnel@192.168.2.50",
        ]
      }

      resources {
        cpu    = 50
        memory = 32
      }
    }
  }
}
