---
description: "Open the one public path for GitHub's events with Tailscale Funnel, and point the GitHub App of Hermes at it."
sources:
  - resource: bootstrap/playbooks/configure_tailscale.yml
  - resource: bootstrap/roles/tailscale/tasks/main.yml
  - resource: deployments/applications/secrets.tf
---

# How to turn on GitHub triage

## Introduction

Let GitHub tell Hermes that an issue got the label `Hermes`. This makes one path
of the lab public on the internet. You do it once for all repositories.

## Prerequisites

- The applications root, applied with the triage in it, so that Hermes and
  agentgateway know the path.
- A `vault` login as the operator. See [How to log in to Vault](log-in-to-vault.md).
- The admin console of the tailnet, and the settings of the GitHub App
  `localstack-hermes`.
- The devcontainer, whose ssh key reaches firebat.

## Directions

### Step 1: Allow Funnel in the tailnet

Open the [DNS page](https://login.tailscale.com/admin/dns) of the admin console.
Turn on MagicDNS and HTTPS Certificates. The certificate puts firebat's tailnet
name in public certificate logs for good.

Then open [Access controls](https://login.tailscale.com/admin/acls) and allow the
node attribute `funnel` for firebat. Give it to no other device.

### Step 2: Publish the path

```sh
cd bootstrap && ansible-playbook playbooks/configure_tailscale.yml
```

The play stops before Funnel if firebat runs a Tailscale version that is not safe
to publish. If the last task fails after a minute, the tailnet does not allow
Funnel yet. Its output holds a link that shows what is missing.

### Step 3: Read the public address

Run this on firebat:

```sh
tailscale funnel status
```

You should see one address with port 8443 and the path
`/webhooks/github-triage`, and nothing else.

### Step 4: Check that only the signature opens it

Send the path a request without a signature, from outside the lab:

```sh
curl -s -o /dev/null -w '%{http_code}\n' -X POST -d '{}' \
  https://firebat.YOUR-TAILNET.ts.net:8443/webhooks/github-triage
```

You should see a `4xx` code. A new certificate can take a few minutes.

### Step 5: Read the secret

```sh
vault kv get -mount=secret -field=secret default/hermes/github-triage
```

### Step 6: Turn on the webhook of the App

Open the [GitHub Apps page](https://github.com/settings/apps), choose
`localstack-hermes` and select Active under Webhook. Fill in the address from
step 3, the content type `application/json` and the secret from step 5. Under
Permissions & events, subscribe to `Issues`. Save both pages.

Under Advanced, the App lists a `ping` delivery. It should have a green check.

### Step 7: Try it

Follow [How to hand a GitHub issue to Hermes](hand-a-github-issue-to-hermes.md)
with a test issue. You should get a draft on Telegram.

## Additional resources

- [What the lab serves to the internet](../reference/edge-routes.md#open-to-the-internet)
- [ADR 0085](../../.okf/decisions/0085-github-reaches-hermes-through-one-public-path.md):
  why the path is public, and what protects it.
