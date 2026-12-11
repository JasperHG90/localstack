### o2-ai: the closed-source agent behind OpenObserve's AI assistant and
### AutoInvestigate. OpenObserve (orangepi4a) calls it at O2_AGENT_URL; it
### calls Bifrost for the model and OpenObserve's MCP endpoint for data.
###
### On jetson-orin-nano because no node beside OpenObserve has the memory, and
### firebat has no unallocated CPU (spike:openobserve-bifrost-llm/8).
###
### The bash sandbox is off, so bash is denied to the model and the job runs
### under the default seccomp profile. With the sandbox on it needs
### seccomp=unconfined for bubblewrap (spike:openobserve-bifrost-llm/6).
###
### Every start downloads opencode's gateway provider SDK and plugins from
### registry.npmjs.org; the image does not ship them, and with npm unreachable
### every chat turn fails (spike:openobserve-bifrost-llm/8).
job "openobserve-agent" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "agent" {
    count = 1

    ### The first start pulls a 586 MiB image, then npm packages, and the agent
    ### waits up to 300 s for opencode's guard plugins: past Nomad's default
    ### 5-minute healthy deadline.
    update {
      healthy_deadline  = "15m"
      progress_deadline = "20m"
    }

    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "jetson-orin-nano"
    }

    ### 8000, the image default, is embark's on this node. 8004 is also in
    ### OpenObserve's agent_url and the openobserve_agent firewall entry
    ### (services.tf).
    network {
      port "http" {
        static = 8004
      }
    }

    task "agent" {
      driver = "podman"

      vault {}

      ### O2_REQUIRE_INTERNAL_SECRET: the port is reachable off the node, so
      ### the agent refuses to start without the secret OpenObserve sends.
      ###
      ### Title generation and opencode's auto-compaction are off, and so are
      ### the fetches of opencode's model catalog, LSP servers, the docs tool
      ### and LiteLLM's cost map: each reached a host other than Bifrost or
      ### OpenObserve (spike:openobserve-bifrost-llm/2, /7, /8).
      env {
        O2_AI_PORT                       = "8004"
        O2_TOOL_API_URL                  = "${openobserve_url}/api/default/mcp"
        O2_AI_GATEWAY_ENABLED            = "true"
        O2_AI_GATEWAY_URL                = "${bifrost_url}"
        O2_AI_MODEL                      = "ollama/deepseek-v4.1-flash"
        O2_REQUIRE_INTERNAL_SECRET       = "true"
        O2_TITLE_GENERATION_ENABLED      = "false"
        O2_OPENCODE_BASH_SANDBOX         = "false"
        O2_OPENCODE_GUARD_BANNER_TIMEOUT = "300"
        O2_DOCS_URL                      = ""
        LITELLM_LOCAL_MODEL_COST_MAP     = "True"
        OPENCODE_DISABLE_AUTOCOMPACT     = "1"
        OPENCODE_DISABLE_MODELS_FETCH    = "1"
        OPENCODE_DISABLE_LSP_DOWNLOAD    = "1"
      }

      template {
        data        = <<-EOH
        O2_AI_API_KEY="{{ with secret "${agent_secret}" }}{{ .Data.data.API_KEY }}{{ end }}"
        O2_INTERNAL_API_SECRET="{{ with secret "${agent_secret}" }}{{ .Data.data.INTERNAL_SECRET }}{{ end }}"
        EOH
        destination = "secrets/agent.env"
        env         = true
      }

      service {
        name = "openobserve-agent"
        port = "http"
        tags = ["http", "monitoring"]

        check {
          name     = "openobserve-agent health"
          type     = "http"
          port     = "http"
          path     = "/health"
          method   = "GET"
          interval = "15s"
          timeout  = "3s"
        }
      }

      config {
        ### Pinned by digest ALONE (tag v1.2.0, multi-arch index; linux/arm64 is
        ### sha256:9e39b642...). A tag beside the digest is rejected by the podman
        ### driver.
        image        = "ghcr.io/openobserve/o2-ai@sha256:7b88425132b35aaf495550233a13e183c96b5d9fb1d1466ca0fd0c2c77ea04a5"
        ports        = ["http"]
        network_mode = "host"
        ### Equal to memory, so no swap. Without it the cap limits RAM only: the
        ### agent pushed 4 GB into jetson's swap and never turned healthy. The
        ### spikes ran with --memory-swap equal to the cap.
        memory_swap = "990m"
      }

      ### memory is the hard limit: oversubscription is off, so headroom above
      ### it would be ignored. Peak 894 MiB anon under a 990 MiB cap, which
      ### leaves the 32 MB watcher room on this node
      ### (spike:openobserve-bifrost-llm/9). Uncapped, opencode grew to 9.6 GB
      ### (spike:openobserve-bifrost-llm/6). An OOM kill is the first thing to
      ### check if the agent restarts.
      resources {
        cpu    = 1000
        memory = 990
      }
    }
  }
}
