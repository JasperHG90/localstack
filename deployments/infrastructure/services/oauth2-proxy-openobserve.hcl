### oauth2-proxy: OIDC forward-gate for OpenObserve. A copy of
### oauth2-proxy-registry-ui.hcl against Vault's `lab` provider, and the same
### seven settings decide whether it works at all; that file's header lists
### them. Only what differs is here.
###
### OpenObserve keeps its own login behind this gate, so a person signs in
### twice. OAUTH2_PROXY_PASS_BASIC_AUTH is false because oauth2-proxy otherwise
### replaces the browser's Authorization header with `Basic <sub>:`, and
### OpenObserve would read that as a failed login.
###
### Runs on orangepi4a beside OpenObserve, not on radxa with the other two
### proxies: radxa has no memory to spare.
job "oauth2-proxy-openobserve" {
  datacenters = ["localstack"]
  type        = "service"
  namespace   = "default"

  group "oauth2-proxy-openobserve" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "orangepi4a"
    }

    network {
      port "http" {
        static = 4183
      }
    }

    task "oauth2-proxy" {
      driver = "podman"

      vault {}

      template {
        data        = <<-EOH
        OAUTH2_PROXY_PROVIDER="oidc"
        OAUTH2_PROXY_OIDC_ISSUER_URL="{{ with secret "${oidc_secret}" }}{{ .Data.data.issuer }}{{ end }}"
        OAUTH2_PROXY_CLIENT_ID="{{ with secret "${oidc_secret}" }}{{ .Data.data.client_id }}{{ end }}"
        OAUTH2_PROXY_CLIENT_SECRET="{{ with secret "${oidc_secret}" }}{{ .Data.data.client_secret }}{{ end }}"
        OAUTH2_PROXY_COOKIE_SECRET="{{ with secret "${cookie_secret}" }}{{ .Data.data.secret }}{{ end }}"
        OAUTH2_PROXY_COOKIE_SECURE="true"
        OAUTH2_PROXY_REDIRECT_URL="${redirect_url}"
        OAUTH2_PROXY_EMAIL_DOMAINS="*"
        OAUTH2_PROXY_UPSTREAMS="${upstream}"
        OAUTH2_PROXY_OIDC_EMAIL_CLAIM="sub"
        OAUTH2_PROXY_SCOPE="openid"
        OAUTH2_PROXY_SKIP_PROVIDER_BUTTON="false"
        OAUTH2_PROXY_HTTP_ADDRESS="0.0.0.0:4183"
        OAUTH2_PROXY_PASS_BASIC_AUTH="false"
        EOH
        destination = "secrets/file.env"
        env         = true
      }

      service {
        name = "oauth2-proxy-openobserve"
        port = "http"
        tags = ["http", "auth", "oidc"]

        check {
          name     = "oauth2-proxy ping"
          type     = "http"
          port     = "http"
          path     = "/ping"
          method   = "GET"
          interval = "10s"
          timeout  = "3s"
        }
      }

      config {
        image        = "quay.io/oauth2-proxy/oauth2-proxy:v7.13.0"
        ports        = ["http"]
        network_mode = "host"
      }

      resources {
        cpu    = 200
        memory = 128
      }
    }
  }
}
