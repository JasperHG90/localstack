---
type: proposal
title: "Agents acting on behalf of a person through Vault"
description: "Unbuilt design for on-behalf-of (OBO) agent calls on Community Vault: the agent trades a person's ID token at a dedicated jwt-obo mount, mints a per-agent identity token naming both, and the service checks both, since Vault cannot intersect their rights."
tags: [proposal, vault, oidc, agents, obo, identity, delegation]
status: draft
generated:
  by: claude-opus/5.5
  at: 2026-12-08
stale_after: 2027-06-08T15:21:28Z
sources:
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "deployments/infrastructure/identity.tf"
  - resource: "deployments/infrastructure/machine_roles.tf"
  - resource: "bootstrap/inventory/group_vars/all.yml"
---

# Agents acting on behalf of a person through Vault

## Problem

Agents on the cluster act as themselves. Hermes logs in on `jwt-nomad` and
mints OpenViking tokens from a per-job role with a hardcoded account
(`vault_identity_oidc_role.openviking_workload` in
`deployments/infrastructure/oidc.tf`). Nothing lets an agent act for a
person, so that a service sees both who asked and which agent did the work.
That is an on-behalf-of (OBO) call: the token names the person as subject and
the agent as actor, and the service grants only what both may do.

The standard for this is RFC 8693 token exchange, which puts the agent in an
`act` claim. Vault's own OIDC provider supports only the `authorization_code`
grant. It has no token exchange, no refresh tokens and no `act` claim.

HashiCorp shipped real OBO as "agentic IAM": public beta in Vault 2.0.3, GA in
2.1.0 (2026-09-01). It does not fit this cluster:

- It is Vault Enterprise only. The cluster runs Community Vault `2.0.3-1`
  (`bootstrap/inventory/group_vars/all.yml`).
- Vault only validates the delegated JWT. An outside identity provider has to
  issue it with `act` set, and HashiCorp's tutorial uses Auth0 Custom Token
  Exchange, which needs an Auth0 Enterprise plan. A third-party test found
  that Keycloak and Entra ID do not emit `act` natively. Keycloak 26.8 has
  since added it as a preview, covered under the alternatives below.

What it gets right is the authorization model. A request passes only if the
person's policies and the agent's "ceiling" policies both allow it. Community
Vault cannot do that: policies from a person's groups attach to the entity
and apply to every token for it, child tokens included, so Vault only ever
adds policies together.

## Proposal

Build OBO from parts the cluster already runs, and let the service, not
Vault, apply the intersection. Vault mints the token, the service decides
what it allows.

The obvious build copies ov-dash: trade the person's ID token at `jwt-lab`
and mint from the resulting token. That token belongs to the person's main
entity, so it carries every group policy the person has. For the operator
that includes `developer`'s `identity/*` and `admin`'s `path "*"`
(`deployments/infrastructure/identity.tf`). An agent would hold a full admin
token for its TTL. It could mint a plain 30-day OpenViking token with no
`act` claim, or another agent's OBO token. ov-dash gets away with this
because it is fixed code with one purpose. An LLM agent can be steered by
prompt injection, so this design keeps the person's rights out of the
agent's hands entirely.

1. **The person consents.** Each agent gets a `vault_identity_oidc_client`,
   appended to `local.oidc_provider_client_ids`, and an assignment, as ov-dash
   has. The person signs in through it with the authorization code flow and
   PKCE, and the agent receives an ID token whose `aud` is that client. Its
   `sub` is the person's entity id.
2. **The agent trades the ID token on a separate mount.** A new `jwt-obo`
   mount, configured like `jwt-lab` but where Terraform creates no aliases.
   One `vault_jwt_auth_backend_role` per agent, with `bound_audiences` set to
   the agent's client, `user_claim = "sub"` and
   `token_no_default_policy = true`. Each login lands on an entity that
   belongs to no group, so the token carries only the role's
   `token_policies`: one policy that reads `identity/oidc/token/obo-<agent>`
   and nothing else. The person's entity id comes along as the alias name.
   The TTL is minutes.
3. **The agent mints the OBO token.** One `vault_identity_oidc_role` per agent,
   say `obo-hermes`, takes the person from the `jwt-obo` alias and the agent
   as a literal:

   ```
   {"person": {{identity.entity.aliases.<jwt-obo accessor>.name}},
    "act": {"sub": "hermes"}}
   ```

   Its `client_id` is an audience used only for OBO tokens, one per consuming
   service, added to `allowed_client_ids` on
   `vault_identity_oidc_key.identity_tokens`. It never reuses
   `local.openviking_audience`. OpenViking pins that one audience today and
   would accept an OBO token as a plain one, ignoring `act`.
4. **The service checks both.** It verifies the token against Vault's
   identity-token JWKS. It identifies the person by `person`, the entity id,
   which is unique, and never by `ov_user`, which two workloads already share
   on purpose. It rejects a token whose `person` is empty. It allows a call
   only when the person may make it and its own table permits the agent in
   `act.sub`. It logs both ids on every call.

Rules the build would hold to:

- No agent can mint another agent's `act` claim. Each `jwt-obo` role accepts
  only ID tokens for its own agent's client and grants a read on its own OIDC
  role only. A person whose groups grant `identity/*` (`developer`, `admin`)
  can still read any `obo-<agent>` role. Their entity has no `jwt-obo` alias,
  so the token should render `person` empty, which step 4 rejects. That
  rendering is expected from how Vault treats a missing metadata key
  (`oidc.tf`), but nobody has measured it.
- A `jwt-obo` entity stays in no group. The mount sets no `groups_claim`. No
  one adds a `jwt-obo` entity to a group by hand, which `admin`'s
  `external_member_entity_ids = true` would allow. No one merges a `jwt-obo`
  entity into the person's main entity: the alias would move with it, and
  every later OBO login would carry all of the person's groups.
- Following `.claude/rules/terraform-file-layout.md`, the clients and OIDC
  roles go in `oidc.tf`, the `jwt-obo` mount and its roles in `identity.tf`,
  and the per-agent read policy in `machine_roles.tf`. No new file.
- Tracing a call to both identities comes from the service's own log. The
  cluster has no Vault audit device (`identity.tf`), so Vault records
  neither the login nor the mint. Enabling one is a separate change, already
  listed in the `vault-login-mfa` proposal.
- Making OBO the way agents reach a person's data changes how the team builds
  auth, so the build also writes a decision record.

Four alternatives were set aside for now:

- **Trading at `jwt-lab`**, as described above. Simpler, but the agent holds
  the person's full rights until it revokes its token.
- **Agentic IAM** (Enterprise plus an identity provider that issues `act`).
  It is the only option where Vault enforces the intersection, but it needs
  an Enterprise license, and a second one unless authentik's open-source
  edition has delegation. It becomes the answer if the cluster ever runs
  Enterprise.
- **`vault-plugin-identity-delegation`**, a third-party plugin from a demo repo
  on a personal GitHub account. The agent authenticates as itself, sends the
  person's token to `/token/:role`, and Vault signs an RFC 8693-shaped JWT with
  `act`. That gives a similar token without the `jwt-obo` mount, but services
  still enforce the rights, and its support for Community Vault and its
  maintenance are unknown. Worth a spike before choosing it over step 2.
- **A second identity provider that issues OBO tokens**, beside Vault rather
  than in place of it. Vault keeps secrets, workload identity and its
  existing clients. The new provider runs the RFC 8693 exchange, and
  services, or a Vault JWT mount, trust its JWKS. Services still enforce the
  rights. As of 2026-12-08:
  - **authentik** documents delegation with `act` as released in 2026.8.0.
    Of the four self-hosted providers checked, it is the only one where
    that is not a preview. Whether
    the feature is in the open-source edition is unconfirmed.
  - **Keycloak** has standard token exchange on by default since 26.2, but
    delegation with `act` is a 26.8 preview feature
    (`token-exchange-delegation`), and one report says 26.8.2 emits no `act`.
  - **Zitadel** documents token exchange with an actor token, but not
    whether the token carries `act`.
  - **Ory Hydra** has no RFC 8693 grant. Its 2.0 "token exchange" is the
    JWT-bearer grant.
  - **Okta** (Cross App Access), **Auth0** (Custom Token Exchange, Enterprise
    plan), **PingAM** and **IBM Verify** document it, but are paid and hosted.
    **Entra ID**'s OBO uses RFC 7523 and cannot emit `act`.

  authentik is a `server` and a `worker` container from one image, about 300 to
  500 MB each when idle, with roughly 2 GB as the stated minimum host. Since
  2025.10 it needs only PostgreSQL, which the cluster's Postgres on firebat
  could provide. These figures come from third-party guides, and authentik's own
  architecture page still mentions Redis. No node has a clear gigabyte free:
  firebat's CPU is fully reserved, radxa had 598 MB free on 2026-09-09,
  orangepi4a is memory-bound, and the jetson's memory belongs to embark
  (`.okf/nodes/`). The ubuntu node had 2.6 GiB available on 2026-08-22, before a
  trace store and the registry arrived. The trace store has since left, which
  freed its 768 MB reservation. The cost is also a second identity system:
  people sign in to it, or it trusts Vault's OIDC provider as an upstream
  sign-in, which nobody has tested.

## Open questions

- Groups: the `jwt-obo` entity has none, so the OBO token carries no
  `groups` claim. Either the service resolves the person's rights from the
  entity id itself, or `claim_mappings` copies the ID token's `groups` claim
  into alias metadata. The JWT plugin may refuse a list claim there and fail
  the whole login, so this needs a spike.
- A service that needs an account rather than a person, such as OpenViking's
  `ov_user`, would need that claim mapped in step 2 and added to the template
  as data, not as identity. Not designed until a service asks for it.
- Headless agents: the authorization code flow needs a redirect URI the
  person's browser can reach and a client secret on the agent. How Hermes,
  which runs on radxa, receives the code is not designed.
- Long-running agents: Vault's OIDC provider issues no refresh tokens, so a
  delegation ends with the minted token's TTL. Hermes would need either a
  long TTL, which cannot be revoked token by token (the trade the
  `openviking` role already makes), or the person to sign in again.
- Agent to agent: an `act` claim from step 3 does not nest. If Hermes calls
  another agent over A2A (the `hermes-a2a-agentgateway` ticket covers
  calls to Hermes), the second agent loses the chain unless it copies the
  claim, and Vault would not check the copy.
- Which service consumes the token first: OpenViking, or the lab MCP server
  from the `lab-mcp-read` ticket. Each needs its own OBO audience and its own
  check of `act.sub`.
- Whether the third-party plugin runs on Community Vault `2.0.3`, which a
  spike can answer.
- Whether authentik 2026.8 issues `act` end to end with one agent, and
  whether it can take Vault's OIDC provider as its upstream sign-in. A spike
  on a laptop with Docker Compose and a throwaway Postgres answers both
  without placing anything on the cluster. Only if it works does the
  placement question above matter.

Sources read on 2026-12-08:
[agentic IAM GA](https://www.hashicorp.com/en/blog/hashicorp-vault-agentic-iam-is-now-generally-available),
[Vault 2.x release notes](https://developer.hashicorp.com/vault/docs/updates/release-notes),
[agent permissions tutorial](https://developer.hashicorp.com/vault/tutorials/enterprise/secure-agent-permissions-with-vault),
[third-party test of identity providers](https://danquack.dev/blog/vault-agent-registry-delegation/),
[delegation plugin demo](https://github.com/nicholasjackson/demo-zero-trust-agentic-ai),
[Vault OIDC provider](https://developer.hashicorp.com/vault/docs/concepts/oidc-provider),
[authentik token exchange](https://docs.goauthentik.io/add-secure-apps/providers/oauth2/token_exchange/),
[authentik 2026.8](https://goauthentik.io/blog/2026-09-01-authentik-version-2026-8/),
[authentik architecture](https://docs.goauthentik.io/docs/core/architecture),
[Keycloak token exchange](https://www.keycloak.org/securing-apps/token-exchange),
[Keycloak 26.8.0](https://github.com/keycloak/keycloak/releases/tag/26.8.0),
[Keycloak 26.8.2 report](https://dev.to/cr0hn/mcp-on-behalf-of-how-an-mcp-server-calls-your-api-as-the-user-without-forwarding-their-token-527b),
[Zitadel token exchange](https://zitadel.com/docs/guides/integrate/token-exchange),
[Hydra token exchange thread](https://archive.ory.sh/t/5038989/hi-folks-the-release-notes-for-hydra-2-0-states-that-gt-http),
[PingAM delegation](https://docs.pingidentity.com/pingam/7.4/am-oauth2/token-exchange-delegation.md),
[IBM Verify token exchange](https://docs.verify.ibm.com/verify/v2.0/docs/oauth-20-token-exchange),
[Okta agent token exchange](https://developer.okta.com/docs/guides/ai-agent-to-agent-token-exchange/agent-to-agent/main/),
[Railway authentik sizing](https://railway.com/deploy/authentik).
