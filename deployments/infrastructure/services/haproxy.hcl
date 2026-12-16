job "haproxy" {
  datacenters = ["localstack"]
  type        = "service"

  group "haproxy" {
    constraint {
      attribute = "$${attr.unique.hostname}"
      value     = "firebat"
    }

    network {
      port "http" {
        static = 80
        to     = 8080
      }
      port "https" {
        static = 443
      }
      port "stats" {
        static = 8404
      }
    }

    task "haproxy" {
      driver = "podman"

      config {
        image        = "docker.io/library/haproxy:3.1-alpine"
        args         = ["-f", "/local/haproxy.cfg"]
        network_mode = "host"
        cap_add      = ["NET_BIND_SERVICE"]
      }

      ### Bare `vault {}`: the job lands on the default `nomad-workloads` role,
      ### whose policy already grants a read on this job's own KV prefix, which
      ### is exactly where the certificate is stored. No dedicated role or
      ### policy is needed, and adding one back would widen the grant for no
      ### gain.
      vault {}

      ### Leaf + issuing chain + key concatenated into the single PEM HAProxy's
      ### `crt` argument expects. `certificate` already carries the leaf AND
      ### its chain, so `issuer_chain` is deliberately not appended: it repeats
      ### the intermediate, which is harmless but pointless.
      ###
      ### KV2 nests the payload one level deeper than a PKI issue response did,
      ### hence `.Data.data.x` rather than `.Data.x`. Getting that wrong renders
      ### blank lines, HAProxy cannot parse `crt`, and every routed service goes
      ### down at once.
      ###
      ### The certificate is renewed by the acme job rather than issued here, so
      ### this template re-renders when the stored secret changes.
      ### `change_mode = "restart"` reloads HAProxy with it, because
      ### haproxy:3.1-alpine has no confirmed hitless reload under podman and a
      ### brief restart on a ~60-day renewal cycle is acceptable here.
      ###
      ### perms 0644, not 0600: this image runs as USER haproxy (uid 99), while
      ### Nomad renders template files as the agent user. A 0600 file would be
      ### unreadable to the process that must load it and the alloc would fail
      ### to start. The key's protection is the per-alloc secrets/ tmpfs, which
      ### is private to this task and torn down with the alloc — not the mode.
      template {
        data        = <<-EOH
{{ with secret "${tls_secret}" }}
{{ .Data.data.certificate }}
{{ .Data.data.private_key }}
{{ end }}
        EOH
        destination = "secrets/haproxy.pem"
        perms       = "0644"
        change_mode = "restart"
      }

      template {
        data        = <<-EOH
global
    log stdout format raw local0

defaults
    log     global
    mode    http
    option  httplog
    timeout connect 5s
    timeout client  300s
    timeout server  300s
    timeout tunnel  3600s

frontend http_in
    bind *:80
    http-request redirect scheme https code 301 unless { ssl_fc }

frontend https_in
    bind *:443 ssl crt /secrets/haproxy.pem

    acl is_s3         hdr(host) -i s3.lab.orangecluster.nl
    acl is_vault      hdr(host) -i vault.lab.orangecluster.nl
    acl is_nomad      hdr(host) -i nomad.lab.orangecluster.nl
    acl is_consul     hdr(host) -i consul.lab.orangecluster.nl
    acl is_agentgateway hdr(host) -i agentgateway.lab.orangecluster.nl
    acl is_dash       hdr(host) -i dash.lab.orangecluster.nl
    acl is_registry   hdr(host) -i registry.lab.orangecluster.nl
    acl is_registryui hdr(host) -i registry-ui.lab.orangecluster.nl
    acl is_ovapi      hdr(host) -i openviking-api.lab.orangecluster.nl
    acl is_ovdash     hdr(host) -i openviking.lab.orangecluster.nl
    acl is_hermesgw   hdr(host) -i hermes-gateway.lab.orangecluster.nl
    acl is_openobserve hdr(host) -i openobserve.lab.orangecluster.nl
    acl is_dex         hdr(host) -i dex.lab.orangecluster.nl

    use_backend s3         if is_s3
    use_backend vault      if is_vault
    use_backend nomad      if is_nomad
    use_backend consul     if is_consul
    use_backend agentgateway if is_agentgateway
    use_backend dash       if is_dash
    use_backend registry   if is_registry
    use_backend registryui if is_registryui
    use_backend ovapi      if is_ovapi
    use_backend ovdash     if is_ovdash
    use_backend hermesgw   if is_hermesgw
    use_backend openobserve if is_openobserve
    use_backend dex         if is_dex

frontend stats
    bind *:8404
    http-request use-service prometheus-exporter if { path /metrics }
    stats enable
    stats uri /
    stats refresh 10s

backend s3
    server s3_1 192.168.2.29:8333 check

backend vault
    server vault1 192.168.2.30:8200 check

backend nomad
    server nomad1 192.168.2.30:4646 check

backend consul
    server consul1 192.168.2.30:8500 check

# The registry runs on ubuntu, not here: it is stateless (blobs live in
# SeaweedFS) and firebat had no CPU headroom left. It carries its own auth
# (htpasswd), so no `http-request auth` here: podman and docker cannot
# answer HAProxy's challenge, and the registry's own 401 is what drives
# `docker login`.
#
# The default 300s `timeout server` is an INACTIVITY timer, so a streaming
# push resets it and is safe. What is not safe is the silence while the
# registry finalizes a multi-GB multipart upload into SeaweedFS, which is one
# long server-side pause. 1800s covers a model-sized layer.
backend registry
    timeout server 1800s
    # Tell the registry it is fronted by TLS. It is otherwise blind to that
    # and builds absolute URLs with the scheme it sees on the wire (http),
    # which breaks chunked blob uploads. The registry also sets
    # `relativeurls: true`, which fixes this independently; both are here
    # because the header is correct for any proxied backend and the
    # relative-URL setting is what actually carries the guarantee.
    http-request set-header X-Forwarded-Proto https
    server registry1 192.168.2.47:5000 check

# agentgateway: the only way in, for the jobs on the nodes as well. It checks
# each caller's token itself. It tries a call up to three times at 120s each,
# which outlasts the default `timeout server`.
backend agentgateway
    timeout server 600s
    server agentgateway1 192.168.2.50:8090 check

backend dash
    server dash1 192.168.2.50:4180 check

backend registryui
    server registryui1 192.168.2.50:4181 check

# openviking-api: the ONLY route to OpenViking itself. `openviking.lab` used to
# reach the same service through oauth2-proxy on 4182; that proxy is gone and
# the short name now belongs to ov-dash below, which is the dashboard this
# comment was holding it for. An unmatched host gets a 503 here, since this
# frontend declares no default_backend.
#
# Not an auth exemption. OpenViking runs auth_mode oidc and refuses an
# unauthenticated call on this port with a 401 -- measured against the live
# service, on /api/v1/fs/ls and on /mcp. Only /ready and /health are open, and
# they carry no data. Same shape as the agentgateway backend above, which skips the
# proxy for the same reason: the service authenticates its own callers.
backend ovapi
    server ovapi1 192.168.2.50:1933 check

# ov-dash: the browser face of OpenViking, on orangepi4a rather than beside the
# service it fronts -- radxa had no memory left and its neighbours there are
# pinned by host volumes. It reuses 4182, the port the retired oauth2-proxy held
# for this hostname.
#
# No `http-request auth`. The dashboard signs people into Vault itself and holds
# the credential server-side, so a basic-auth prompt in front would be a second
# password for the same person. Same reasoning as the agentgateway and ovapi backends
# above: the service authenticates its own callers.
backend ovdash
    server ovdash1 192.168.2.29:4182 check

# hermes-gateway: the Hermes dashboard, which is what Hermes Desktop connects
# to. Not the OpenAI-compatible API server on 8642; Desktop does not speak it.
#
# No `http-request auth`: the dashboard runs its own Vault OIDC login. It marks
# its session cookies Secure from X-Forwarded-Proto, which it accepts from this
# node because `dashboard.trusted_proxies` in services/hermes.hcl lists it.
# X-Forwarded-For is set, not appended, so a client cannot pick the address the
# dashboard logs and rate-limits sign-ins by.
backend hermesgw
    http-request set-header X-Forwarded-Proto https
    http-request set-header X-Forwarded-For %[src]
    server hermesgw1 192.168.2.50:9119 check

# openobserve: straight to OpenObserve's 5080, with no proxy in front. It signs
# people in itself, through Dex ("Login with SSO") or as root (ADR 0057). The
# applications root's firewall admits this node to 5080.
backend openobserve
    server openobserve1 192.168.2.29:5080 check

# dex: OpenObserve's sign-in through Vault, on ubuntu. No proxy in front: Dex
# is itself a sign-in page, and OpenObserve calls its token and key endpoints
# through this route.
backend dex
    server dex1 192.168.2.47:5556 check
        EOH
        destination = "local/haproxy.cfg"
      }

      service {
        name = "haproxy"
        port = "http"
        tags = ["http", "proxy"]

        check {
          name     = "haproxy health"
          type     = "tcp"
          interval = "10s"
          timeout  = "2s"
        }
      }

      service {
        name = "haproxy-stats"
        port = "stats"
        tags = ["http", "monitoring"]
      }

      resources {
        cpu    = 500
        memory = 128
      }
    }
  }
}
