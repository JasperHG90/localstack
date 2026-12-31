---
description: Every hostname the HAProxy edge serves, the backend and port behind it, who may reach it, and the edge's ports and certificate.
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/services/haproxy.hcl
  - resource: deployments/infrastructure/services.tf
  - resource: deployments/infrastructure/oidc.tf
  - resource: bootstrap/playbooks/configure_tailscale.yml
---

# HAProxy Reverse Proxy

HAProxy runs as a Nomad job on `firebat` (192.168.2.30) and is the single
HTTPS entry point for the cluster, routing by hostname. It terminates TLS with
a publicly-trusted Let's Encrypt wildcard certificate, so browsers trust it
with nothing installed on the client.

## Service Routes

Every route is `https://<name>`. Plain HTTP on port 80 answers only with a 301
to the HTTPS URL.

| Hostname | Backend | Port |
|---|---|---|
| `s3.lab.orangecluster.nl` | orangepi4a (192.168.2.29) | 8333 (SeaweedFS S3 API) |
| `vault.lab.orangecluster.nl` | firebat (192.168.2.30) | 8200 |
| `nomad.lab.orangecluster.nl` | firebat (192.168.2.30) | 4646 |
| `consul.lab.orangecluster.nl` | firebat (192.168.2.30) | 8500 |
| `agentgateway.lab.orangecluster.nl` | radxa-dragon-q6a (192.168.2.50) | 8090 (the LLM gateway's API and UI, and Hermes for other agents) |
| `dash.lab.orangecluster.nl` | radxa-dragon-q6a (192.168.2.50) | 4180 |
| `registry.lab.orangecluster.nl` | ubuntu (192.168.2.47) | 5000 |
| `registry-ui.lab.orangecluster.nl` | radxa-dragon-q6a (192.168.2.50) | 4181 |
| `openviking-api.lab.orangecluster.nl` | radxa-dragon-q6a (192.168.2.50) | 1933 |
| `openviking.lab.orangecluster.nl` | orangepi4a (192.168.2.29) | 4182 |
| `hermes-gateway.lab.orangecluster.nl` | hermes-macbook (192.168.2.32) | 9119 |
| `openobserve.lab.orangecluster.nl` | orangepi4a (192.168.2.29) | 5080 (OpenObserve, no proxy in front) |
| `dex.lab.orangecluster.nl` | ubuntu (192.168.2.47) | 5556 (Dex, OpenObserve's sign-in through Vault) |

`agentgateway` checks a Vault
token or a key on every model call and signs people in to its UI through Vault,
so it has no gate in front. `dash` and `registry-ui`
each sit behind their own oauth2-proxy instance, on 4180 and 4181, gated by
Vault SSO. `openobserve` has no proxy: it signs people in itself. "Login with
SSO" goes through `dex` and Vault, and the root user can still sign in with
its password, which is in Vault at `default/openobserve/root`. `dex` has no gate in front because it is itself a sign-in
page, and OpenObserve calls its token and key endpoints through this route. Vault admits only members of `developer` or `admin`,
through the `operators` assignment in `deployments/infrastructure/oidc.tf`. The
proxies are network gates and forward no Vault ID token: each service decides
for itself who the caller is. `openviking-api` skips the proxy for the same reason
`agentgateway` does, and answers 401 without a Vault identity token. `openviking` is ov-dash,
the browser face of that same service: it signs a person into Vault itself,
mints their identity token server-side and never gives the browser one, so a
proxy in front would be a second password for the same person. `hermes-gateway` is the Hermes dashboard that Hermes
Desktop connects to, not the API server on 8642. It also runs its own Vault OIDC
login, limited to operators. The rest are open to anyone who reaches the edge.

**Prometheus is deliberately not routed here.** It serves its query API with
no authentication, and nothing needs it through the proxy: OpenObserve gets
the metrics it needs by remote write. Routing it would have meant every metric
readable by anyone who can reach the edge, to save a browser tab. To reach it
while debugging, use an SSH tunnel: see
[How to reach Prometheus directly](../how-to/reach-prometheus-directly.md).

The stats dashboard is at `http://192.168.2.30:8404`, outside the TLS
frontend. The same port serves HAProxy's Prometheus metrics at `/metrics`.

## Ports

- **80** HTTP, 301-redirects everything to HTTPS
- **443** HTTPS, terminates TLS and does all hostname routing
- **8404** stats dashboard and `/metrics`

## Open to the internet

One path does not go through HAProxy. Tailscale Funnel on `firebat` publishes it
on port 8443 of firebat's tailnet name, and nothing else in the lab answers there.

| Public path | Backend | Who gets in |
|---|---|---|
| `POST /webhooks/github-triage` | agentgateway on radxa-dragon-q6a, port 8090, then Hermes | Only a request that GitHub signed. Hermes acts on the label `Hermes` from `JasperHG90` |

See [How to turn on GitHub triage](../how-to/turn-on-github-triage.md).

## DNS

Nothing to configure. `*.lab.orangecluster.nl` and the bare
`lab.orangecluster.nl` resolve from public DNS to `192.168.2.30`, so any
device reaches the cluster through whatever resolver it already uses,
including phones and guests. No `/etc/hosts` entries, no local resolver.

The address is private, so the names only work from the LAN or over
Tailscale's subnet route (`192.168.2.0/24`). Resolving from elsewhere returns
an address that goes nowhere. See [DNS for the lab zone](dns.md).

## TLS

The certificate is a Let's Encrypt wildcard covering `*.lab.orangecluster.nl`
and the bare `lab.orangecluster.nl`, issued over DNS-01 by the `acme` job and
stored in Vault at `secret/default/haproxy/tls`. HAProxy reads it from there
with a Vault template, concatenates the certificate and key into the single
PEM its `crt` argument expects, and restarts when the stored secret changes.

Renewal is automatic. [TLS certificates](tls-certificates.md) covers issuance
and the storage format, and
[How to recover a failed certificate renewal](../how-to/recover-a-failed-certificate-renewal.md)
covers what to check when a renewal does not land.

## PostgreSQL

PostgreSQL is not routed through HAProxy. The proxy runs in HTTP mode and has
no TCP frontend, so there is no `postgres` hostname. Connect to the node
directly:

```bash
psql -h 192.168.2.30 -p 5432 -U <user> -d <database>
```

This works on the LAN and over Tailscale's subnet route. PostgreSQL runs on
firebat, the same host as HAProxy, so proxying it would mean a second port for
no benefit.

## Adding a New Service

See [How to add a service to the edge](../how-to/add-a-service-to-the-edge.md).

## Files

- `deployments/infrastructure/services/haproxy.hcl`: Nomad job spec with the
  embedded HAProxy config and the certificate template
- `deployments/infrastructure/services.tf`: Terraform resource that deploys
  the job
