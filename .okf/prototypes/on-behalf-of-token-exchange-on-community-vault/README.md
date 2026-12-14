---
type: prototype
title: "On-behalf-of token exchange on Community Vault"
description: "A spike, run 2026-12-14, of a small Go service that does RFC 8693 token exchange for agents acting for a person, built from Community Vault's OIDC provider, identity tokens, Transit and KV, with 93 checks against Vault 2.0.3 and Nomad 2.0.4 dev agents."
tags: [prototype, vault, oidc, agents, obo, rfc8693, token-exchange]
generated:
  by: claude-opus/5.5
  at: 2026-12-14T09:08:09Z
stale_after: 2027-06-14T09:08:09Z
sources:
  - resource: ".okf/proposals/agents-acting-on-behalf-of-a-person-through-vault.md"
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "deployments/infrastructure/machine_roles.tf"
---

# On-behalf-of token exchange on Community Vault

A Go service of about 1,200 lines can give the cluster on-behalf-of (OBO)
tokens on Community Vault. Vault keeps the signing key, the sign-in and
every record, and the service checks tokens and decides. A spike ran it
against Vault 2.0.3 and Nomad 2.0.4, the cluster's versions, and all 93
checks passed.

## Question

The proposal
[agents acting on behalf of a person](../../proposals/agents-acting-on-behalf-of-a-person-through-vault.md)
wants an agent to call a service for a person, so that the service sees
both: the person as `sub` (the subject, who the token is about) and the
agent in an `act` claim (the actor, who is doing the work). RFC 8693 (OAuth
2.0 Token Exchange) defines that token and the request that produces it.
Community Vault has no token exchange. HashiCorp's own answer, agentic IAM,
needs Vault Enterprise.

Can a small service of our own do the exchange, using only what Community
Vault offers, and close these gaps?

- How the service logs in to Vault on the cluster.
- TLS on every URL a token names.
- One-time use of the person's ID token.
- Long-running agents, since Vault's OIDC provider issues no refresh tokens.
- Revocation: of one token, of a whole delegation, of a person's consent,
  and of an agent.
- Headless agents, which cannot receive a browser redirect.
- Whether RFC 8693's `may_act` claim, in which the person's token names
  who may act for them, can come from Vault.

## Method

Everything ran on one machine on 127.0.0.1, with no contact with the
cluster. `run.sh` in this folder starts the pieces, runs every check and
stops them. The Go code is in `cmd/` and `internal/`, the last output in
`results.txt`, and the decoded tokens quoted below in `examples.txt`.

To run it yourself you need Docker and the `vault` and `nomad` binaries in
`~/.localstack/bin`. `./run.sh` runs the checks and stops. `KEEP=1 ./run.sh`
then leaves everything running and prints a consent link for hermes.
Open it in a browser and sign in to Vault as `alice`, password `pw`. That
walks the one leg the checks only imitate, Vault's sign-in page. The
browser must trust `tls/ca.pem` or accept its warning, and it must reach
ports 18443 and 18444 on 127.0.0.1 under those same numbers, because
Vault's redirect names them. Ctrl-C stops everything.

### The parts

The diagrams follow the C4 model: a context view of the whole system,
then a container view of its parts. Here the system is the token
service plus the Transit key and KV mount it owns in Vault.

```mermaid
---
title: System Context diagram for the on-behalf-of token system
---
flowchart TB
  person["<b>Person</b><br/>[Person]<br/>A cluster user who lets agents act for them"]
  operator["<b>Operator</b><br/>[Person]<br/>Runs the cluster, can turn an agent off"]
  agent["<b>Agent</b><br/>[Software System, external]<br/>Works for the person, such as hermes or agent-b"]
  obo["<b>On-behalf-of token system</b><br/>[Software System]<br/>Trades a person's sign-in for short tokens<br/>that name both the person and the agent"]
  vault["<b>Vault OIDC provider</b><br/>[Software System, external]<br/>Signs people in, issues identity tokens to agents"]
  api["<b>Downstream API</b><br/>[Software System, external]<br/>Accepts on-behalf-of tokens; the mock API in the spike"]
  nomad["<b>Nomad</b><br/>[Software System, external]<br/>Runs the token service, logs it in to Vault"]

  person -- "Signs in to an agent's client at<br/>[HTTPS]" --> vault
  person -- "Approves headless agents,<br/>withdraws consent in<br/>[HTTPS, Vault CLI]" --> obo
  operator -- "Turns agents off in<br/>[Vault CLI]" --> obo
  agent -- "Gets its own identity token from<br/>[HTTPS]" --> vault
  agent -- "Trades sign-ins and grants<br/>for API tokens with<br/>[RFC 8693, HTTPS]" --> obo
  agent -- "Calls, carrying an API token<br/>[HTTPS]" --> api
  api -- "Gets public keys and<br/>revocation status from<br/>[HTTPS]" --> obo
  obo -- "Gets signing keys and client secrets from,<br/>redeems sign-in codes at<br/>[HTTPS]" --> vault
  api -- "Gets its own identity token from<br/>[HTTPS]" --> vault
  nomad -- "Starts, writes a Vault token file for<br/>[Nomad job, secrets/vault_token]" --> obo
  nomad -- "Logs the token service in at<br/>[jwt-nomad, HTTPS]" --> vault

  classDef person fill:#08427b,color:#fff,stroke:#052e56
  classDef system fill:#1168bd,color:#fff,stroke:#0b4884
  classDef external fill:#999,color:#fff,stroke:#6b6b6b
  class person,operator person
  class obo system
  class agent,vault,api,nomad external
```

Dark blue boxes are people, blue boxes are the system or its containers,
and grey boxes are systems outside it. Arrows point from the caller to
what it calls, and the brackets name the protocol.

```mermaid
---
title: Container diagram for the on-behalf-of token system
---
flowchart TB
  person["<b>Person</b><br/>[Person]<br/>Lets agents act for them"]
  operator["<b>Operator</b><br/>[Person]<br/>Can turn an agent off"]
  agent["<b>Agent</b><br/>[Software System, external]<br/>Works for the person"]
  api["<b>Downstream API</b><br/>[Software System, external]<br/>Accepts on-behalf-of tokens"]
  vault["<b>Vault OIDC provider</b><br/>[Software System, external]<br/>Sign-in, identity tokens"]
  nomad["<b>Nomad</b><br/>[Software System, external]<br/>Runs the token service"]

  subgraph obo ["On-behalf-of token system [Software System]"]
    sts["<b>Token service</b><br/>[Container: Go, Nomad job]<br/>Checks tokens, decides which agent<br/>may reach what, issues grants and API tokens"]
    transit["<b>Signing key</b><br/>[Container: Vault Transit, ECDSA P-256]<br/>Signs every token; the key never leaves Vault"]
    kv[("<b>Record store</b><br/>[Container: Vault KV v2 mount obo]<br/>Used ID tokens, consent,<br/>withdrawals, revoked tokens")]
  end

  agent -- "Trades sign-ins and grants for API tokens with<br/>[RFC 8693, HTTPS]" --> sts
  agent -- "Gets its own identity token from<br/>[HTTPS]" --> vault
  agent -- "Calls, carrying an API token<br/>[HTTPS]" --> api
  person -- "Signs in to an agent's client at<br/>[HTTPS]" --> vault
  person -- "Approves headless agents on<br/>the consent page of<br/>[HTTPS]" --> sts
  person -- "Withdraws consent by writing to<br/>[Vault CLI]" --> kv
  operator -- "Turns agents off by writing to<br/>[Vault CLI]" --> kv
  api -- "Gets public keys and revocation status from<br/>[JWKS, RFC 7662, HTTPS]" --> sts
  sts -- "Gets signing keys and client secrets from,<br/>redeems sign-in codes at<br/>[HTTPS]" --> vault
  api -- "Gets its own identity token from<br/>[HTTPS]" --> vault
  sts -- "Signs tokens with<br/>[Vault API, HTTPS]" --> transit
  sts -- "Reads and writes records in<br/>[Vault API, HTTPS]" --> kv
  nomad -- "Starts, writes a Vault token file for<br/>[Nomad job, secrets/vault_token]" --> sts
  nomad -- "Logs the token service in at<br/>[jwt-nomad, HTTPS]" --> vault

  classDef person fill:#08427b,color:#fff,stroke:#052e56
  classDef container fill:#438dd5,color:#fff,stroke:#2e6295
  classDef external fill:#999,color:#fff,stroke:#6b6b6b
  class person,operator person
  class sts,transit,kv container
  class agent,vault,api,nomad external
  style obo fill:none,stroke:#444,stroke-dasharray:5 5
```

The key is the same as for the context diagram, and the dashed line
encloses the system.

Each piece of Vault does one job:

- **The OIDC provider** signs the person in and issues an ID token whose
  `aud` (audience, who the token is for) is the client the person signed
  in to. Each agent gets its own client, so the ID token says which agent
  the person approved.
- **Identity tokens** prove which agent is calling. Each agent may read
  only its own role, `identity/oidc/token/agent-<name>`, whose template
  writes `{"agent": "<name>"}`.
- **Transit** holds the signing key. The service never sees it.
- **KV v2** holds every record the service must keep, so a restart loses
  only half-finished headless sign-ins, which the service holds in memory.

The service stores no secret in its config or on disk. Nomad's `vault {}`
block logs it in on `jwt-nomad` and writes the token to
`secrets/vault_token`, and the service reads that file before each call
to Vault. It reads each agent's client secret from Vault at start and
keeps it in memory.

### Three kinds of token

| Token | Issued by | `aud` | Lives | Used for |
|---|---|---|---|---|
| ID token | Vault OIDC provider | the agent's client | 10 min | trading once for a grant |
| Grant | this service | `agent:<name>` | 8 h | trading for API tokens |
| API token | this service | the API, such as `mock-api` | 5 min | calling the API |

The ID token and the API token prove different things. The ID token says
that this person just signed in and approved this agent. It names no API
and no scope, and it cannot say that an agent acts for the person, so no
API ever sees it. The API token says that this agent, or this chain of
agents in `act`, acts for this person (`sub`) at one API with these
scopes. The API checks its signature, `aud`, `act.sub` and `scope`.
Vault's ID token is enough to sign in, but closing the gap between the two
is the reason the service exists.

A grant replaces the refresh token Vault does not issue. The ID token
trades for a grant once, and the grant trades for short API tokens as
often as the agent needs, until it expires or someone revokes it. A token
addressed to another agent, `agent:agent-b`, is how one agent hands work
to the next.

### What the tokens look like

All four tokens are JWTs: a header, claims and a signature, each base64url
encoded and joined with dots. These are from one run of `run.sh`, which
writes them in full to `examples.txt`. The ids are throwaway values from
the dev Vault. Each block shows the header, then the claims.

The **ID token**, from Vault's OIDC provider after alice signs in to
hermes's client. Vault signs it with RS256 and its own key.

```jsonc
{ "alg": "RS256", "kid": "ea714a0d-061d-02dd-dd41-f9663a8b00df" }
{
  "iss": "https://127.0.0.1:18443/v1/identity/oidc/provider/lab",
  "sub": "b458bd9c-edb1-7898-f267-476b47e51116", // alice's Vault entity id
  "aud": "NEWzyc9Eofss1HxZyirxYv7BbFfWOlo0",     // hermes's OIDC client id
  "nonce": "n",                       // must match the sign-in that asked
  "groups": ["readers", "people"],    // from the groups scope template
  "iat": 1797247262,
  "exp": 1797247862                   // 10 minutes
}
```

The **actor token**, hermes's own identity token. Vault signs it with the
identity-token key, which lists the service's audience, `obo-sts`.

```jsonc
{ "alg": "RS256", "kid": "a2f15c6a-d6bd-72d4-c3ff-ed275deb0f06" }
{
  "iss": "https://127.0.0.1:18443/v1/identity/oidc",
  "sub": "d9d5ee5b-40bd-2887-318f-29ffcd5c644b", // hermes's Vault entity id
  "aud": "obo-sts",
  "agent": "hermes",                  // written by the role's template
  "iat": 1797247239,
  "exp": 1797247539
}
```

The **grant**, the ID token traded at the service. The service signs it
with the Transit key, ES256.

```jsonc
{ "alg": "ES256", "typ": "JWT", "kid": "obo-v1" }
{
  "iss": "https://127.0.0.1:18444",
  "sub": "b458bd9c-edb1-7898-f267-476b47e51116", // still alice
  "aud": "agent:hermes",              // only hermes can spend it
  "act": { "sub": "hermes" },
  "allow": {                          // what any token below it may reach
    "mock-api": ["read"],
    "agent:agent-b": ["read"]
  },
  "groups": ["readers", "people"],    // copied from the ID token
  "jti": "fba29defd8cdfd0bcd4422bb06fe8e38",
  "giat": 1797247262,                 // when the grant was made
  "iat": 1797247262, "nbf": 1797247262,
  "exp": 1797276062                   // 8 hours
}
```

The **API token** after a hand-over: hermes passed work to agent-b, and
agent-b traded what it got for a token to call `mock-api`.

```jsonc
{ "alg": "ES256", "typ": "JWT", "kid": "obo-v1" }
{
  "iss": "https://127.0.0.1:18444",
  "sub": "b458bd9c-edb1-7898-f267-476b47e51116", // still alice
  "aud": "mock-api",                  // one API
  "scope": "read",
  "act": { "sub": "agent-b", "act": { "sub": "hermes" } }, // newest first
  "groups": ["readers", "people"],
  "jti": "c4624e5925ecfea7684af2a80881d430",
  "anc": [                            // revoking either kills this token
    "fba29defd8cdfd0bcd4422bb06fe8e38", // the grant
    "3812b7a66b1fb886c38b17ac58f49979"  // the hand-over to agent-b
  ],
  "giat": 1797247262,
  "iat": 1797247264, "nbf": 1797247264,
  "exp": 1797247562                   // capped at the hand-over's expiry
}
```

`sub` stays the person all the way down, and `act` grows by one agent at
each hand-over. An agent spending its own grant adds no hop, so hermes's
own API token carries `"act": {"sub": "hermes"}` and `anc` holds only the
grant.

The service answers each trade the way RFC 8693 says:

```json
{
  "access_token": "eyJhbGciO...",
  "issued_token_type": "urn:ietf:params:oauth:token-type:jwt",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "read"
}
```

### Flow 1: an agent with a browser

When the agent can receive the redirect itself, it signs the person in,
redeems the code for an ID token, then trades the ID token. Redeeming the
code needs the agent's client secret, so in this flow the agent holds its
own secret, given to it outside Vault. In the spike, `run.sh` read it with
the root token. Flow 2 exists partly so the agent need not hold it. The
exchange request is RFC 8693's, with one rule of our own: an ID token
trades only for a grant addressed to the calling agent.

```mermaid
sequenceDiagram
  title Dynamic diagram: an agent with a browser
  autonumber
  participant P as Person [Person]
  participant A as hermes [Agent, external]
  participant V as Vault OIDC provider [Software System, external]
  participant S as Token service [Container: Go]
  participant K as Record store [Container: Vault KV]
  participant T as Signing key [Container: Vault Transit]
  participant X as mock API [Software System, external]
  P->>V: Signs in to hermes's client [HTTPS]
  P->>A: Comes back with the code [HTTPS redirect]
  A->>V: Redeems the code with its client secret for an ID token [HTTPS]
  A->>V: Gets its own identity token, the actor token [HTTPS]
  A->>S: Trades the ID token for a grant, audience agent:hermes [RFC 8693]
  S->>K: Checks the agent is not off or withdrawn, marks the ID token used, records consent [HTTPS]
  S->>T: Signs the 8-hour grant [HTTPS]
  A->>S: Trades the grant for a 5-minute API token, audience mock-api [RFC 8693]
  S->>K: Checks revocations and consent along the chain [HTTPS]
  S->>T: Signs the API token [HTTPS]
  A->>X: Calls with the API token [HTTPS]
  X->>S: Gets public keys to check the signature [JWKS, HTTPS]
```

The numbers give the order of the steps. Brackets after a name give its
C4 type, and brackets after a step give the protocol or endpoint.

The exchange request, as `run.sh` sends it:

```bash
curl https://sts/token \
  -d grant_type=urn:ietf:params:oauth:grant-type:token-exchange \
  --data-urlencode subject_token="$ID_TOKEN" \
  -d subject_token_type=urn:ietf:params:oauth:token-type:jwt \
  --data-urlencode actor_token="$HERMES_ACTOR_TOKEN" \
  --data-urlencode audience=agent:hermes
```

### Flow 2: a headless agent

Hermes runs on radxa with no browser. The service runs a device flow
shaped like RFC 8628 in front of Vault's sign-in, so the person approves
on a phone or laptop and the agent polls. The agent never holds the
client secret or the person's ID token.

The service's leg of the sign-in uses PKCE and a nonce. With PKCE the
service sends a hash of a one-time secret when the sign-in starts and must
show the secret itself to redeem the code, so a stolen code is useless. The
nonce is a random value the ID token must repeat, which ties the ID token
to this sign-in.

```mermaid
sequenceDiagram
  title Dynamic diagram: a headless agent
  autonumber
  participant A as hermes [Agent, external]
  participant P as Person [Person]
  participant S as Token service [Container: Go]
  participant V as Vault OIDC provider [Software System, external]
  participant K as Record store [Container: Vault KV]
  participant T as Signing key [Container: Vault Transit]
  A->>S: Starts a device sign-in with its actor token [POST /device/authorize]
  A->>P: Shows the link and the user code
  A->>S: Polls every 2 s with the device code and its actor token, told to wait [POST /token]
  P->>S: Opens the consent page and approves [GET, POST /consent]
  P->>V: Signs in, sent there with PKCE and a nonce [HTTPS]
  P->>S: Comes back with the code [GET /callback]
  S->>V: Redeems the code with the client secret and PKCE verifier [HTTPS]
  S->>K: Checks the agent is not off or withdrawn, marks the ID token used, records consent [HTTPS]
  S->>T: Signs the grant [HTTPS]
  A->>S: Polls again and collects the grant [POST /token]
```

The numbers and brackets mean the same as in Flow 1.

Three things keep someone else from finishing this flow. The second
guards against cross-site request forgery (CSRF): another site making the
person's browser press the button.

- The poll needs the device code and the same agent's actor token.
- The approval POST must carry the token the consent page stored on that
  login, both as a cookie and as a form value. Another site can fetch the
  page itself, but that stores a new token and gives it no cookie in the
  person's browser. `SameSite=Strict` stops the browser sending the real
  cookie on a cross-site POST, and the `__Host-` prefix stops a sibling
  service on the same domain from planting one.
- Only members of the `people` group may sign in to an agent's client, so
  an agent's own Vault login cannot pose as a person.

```go
// device.go, consentShow: store a fresh token on this login and send it
// twice, as a cookie and in the form.
token := randomString(16)
s.devices.mu.Lock()
d.csrf = token
s.devices.mu.Unlock()
http.SetCookie(w, &http.Cookie{
    Name: "__Host-obo_consent", // browser rejects it unless this host set it
    Value: token, Path: "/", Secure: true, HttpOnly: true,
    SameSite: http.SameSiteStrictMode, // not sent on a cross-site POST
    MaxAge: int(deviceTTL.Seconds()),
})

// consentStart: cookie, form and stored token must all match, and an
// empty stored token means the page was never opened.
c, err := r.Cookie(csrfCookie)
s.devices.mu.Lock()
stored := d.csrf
s.devices.mu.Unlock()
if err != nil || stored == "" || !equal(c.Value, stored) || !equal(r.PostForm.Get("csrf"), stored) {
    http.Error(w, "open the approval page first", http.StatusForbidden)
    return
}
```

### Signing with Transit

The service builds the JWT header and claims, and asks Transit for the
signature. `marshaling_algorithm=jws` makes Transit return the raw
signature form JWS uses, so the result verifies in any JWT library.

```go
// keys.go
input := b64(header) + "." + b64(claims)
err = k.vault.do("POST", "transit/sign/obo", map[string]any{
    "input":                base64.StdEncoding.EncodeToString([]byte(input)),
    "key_version":          version, // the header already names this kid
    "hash_algorithm":       "sha2-256",
    "marshaling_algorithm": "jws",   // raw r||s, base64url, as ES256 needs
}, &out)
// Transit answers "vault:v<N>:<signature>": strip the prefix for the
// version pinned above.
sig, ok := strings.CutPrefix(out.Data.Signature, fmt.Sprintf("vault:v%d:", version))
if !ok {
    return "", fmt.Errorf("unexpected signature %q", out.Data.Signature)
}
return input + "." + sig, nil
```

Transit's answer, cut short. The part after `vault:v1:` becomes the JWT's
third part as it stands:

```json
{ "signature": "vault:v1:tTE-eZhb...", "key_version": 1 }
```

`/.well-known/jwks.json` serves every key version Transit still holds, so
a token signed before a rotation verifies until it expires. An API looks
up the key by the token's `kid`:

```json
{
  "keys": [{
    "kid": "obo-v1", "kty": "EC", "crv": "P-256", "alg": "ES256", "use": "sig",
    "x": "w4a86hbT10C-k94ArYDHYYcZ9DrR44-crSBogGcu_LM",
    "y": "NFX5z-EHnpp5Rf1xJbHvNgm1CjexTV2oaPHkL0s_9gQ"
  }]
}
```

### How one hop narrows the next

A grant carries `allow`, a map from each API to the scopes the agent may
still get there. Each hop keeps only what both the token and the current
agent allow, so a later agent never reaches an API or a scope an earlier
one could not.

```go
// exchange.go
mine, ok := ag.Audiences[aud]   // what this agent may ask for at aud
if !ok { return nil, bad("invalid_target", "%s may not call %s", name, aud) }
held, ok := sc.Allow[aud]       // what the token it holds still reaches
if !ok { return nil, bad("invalid_target", "the subject token does not reach %s", aud) }
both := intersect(mine, held)

// Spending your own grant adds no hop. Spending a token another agent
// passed you does: act nests, newest first.
chain := sc.Act
if chain != nil && chain.Sub == name {
    chain = chain.Act
}
act := &actor{Sub: name, Act: chain}
```

### One-time ID tokens

The service records each traded ID token in KV, keyed by a hash of its
signed part. Two things refuse a second trade: the service's policy grants
`create` but not `update` on `used/*`, and the write sends `cas=0`, which
fails if the path already exists.

```go
// store.go: hash header.payload, not the whole string. base64url can
// spell one signature several ways, and each spelling would hash anew.
signed := rawIDToken[:strings.LastIndex(rawIDToken, ".")]
sum := sha256.Sum256([]byte(signed))
err = s.vault.do("POST", "obo/data/used/"+hex.EncodeToString(sum[:]),
    map[string]any{"options": map[string]int{"cas": 0}, ...}, nil)
```

### Consent and revocation

The service keeps these records in the `obo` KV mount:

| Path | Written by | Means |
|---|---|---|
| `used/<hash>` | service | this ID token was traded |
| `granted/<person>/<agent>` | service | the person approved the agent |
| `revoked/consent/<person>/<agent>` | the person | consent withdrawn |
| `revoked/agent/<agent>` | an operator | agent turned off until the record is deleted |
| `revoked/jti/<jti>` | service, on `/revoke` | that token and every token below it |

Every time the service reads from a record is the time Vault stamped on
it (`metadata.created_time`), never a value the writer put in it. A person
whose laptop clock runs slow cannot make a withdrawal miss a recent grant.

A person withdraws consent with their own Vault token. ACL templating keeps
each person to their own entity id:

```hcl
path "obo/data/revoked/consent/{{identity.entity.id}}/*" {
  capabilities = ["create", "update"]
}
```

```bash
# Any field will do: the service reads only when Vault stored the record.
vault kv put -mount=obo "revoked/consent/$MY_ENTITY_ID/hermes" reason=done
```

Every agent in a chain needs the person's consent of its own. Hermes
cannot pass work to agent-b until the person has approved agent-b too. A
withdrawal kills a token when it came after the grant the token descends
from, or after the agent's latest consent:

```go
// store.go, for each agent in the token's act chain:
if withdrawn >= min(grantIat, grantedAt) {
    return "consent for " + a + " withdrawn", nil
}
```

So signing in to hermes again does not undo a withdrawal for agent-b, and
approving hermes again does not revive grants from before the withdrawal.
The service checks the agent making the call as well as the chain in the
token it brings, so an agent cannot trade a token handed to it before it
was turned off or withdrawn.

The service checks all of this on every exchange. An API that verifies
tokens only by signature keeps accepting a revoked token until it expires,
at most 5 minutes. An API that must know at once calls `/introspect`
(RFC 7662) with its own identity token, and learns about a token only if
the token was issued to it.

### Vault policies

```hcl
# The token-exchange service: sign, read its key, keep its records.
path "transit/sign/obo"             { capabilities = ["update"] }
path "transit/keys/obo"             { capabilities = ["read"] }
path "obo/data/used/*"              { capabilities = ["create", "read"] }
path "obo/data/granted/*"           { capabilities = ["create", "update", "read"] }
path "obo/data/revoked/*"           { capabilities = ["read"] }
path "obo/data/revoked/jti/*"       { capabilities = ["create", "update", "read"] }
path "identity/oidc/client/hermes"  { capabilities = ["read"] }

# Each agent: mint its own actor token, nothing else.
path "identity/oidc/token/agent-hermes" { capabilities = ["read"] }
```

The service cannot mint identity tokens, write a consent withdrawal or
turn an agent off. An agent cannot sign with Transit or read its client
secret.

### What stood in for the cluster

- Vault and Nomad ran as dev agents. The service ran as a Nomad
  `raw_exec` job and logged in on a `jwt-nomad` mount set up like the
  cluster's (`machine_roles.tf`), with a 15-second token period instead of
  1800 so the run could watch Nomad renew it.
- `cmd/tlsfront` ended TLS in place of HAProxy, with a test CA. Every
  issuer, the Vault sign-in page, the service's own Vault address and the
  mock API were `https://`.
- No browser ran. Each "browser" step called Vault's API with the person's
  Vault token, which we expect is the call Vault's UI makes after sign-in.
- Agents and services logged in to Vault with AppRole in place of
  `jwt-nomad`.

## Results

All 93 checks passed (`results.txt`). By area:

- **Vault login through Nomad** (N1 to N3): the service's token came from
  `auth/jwt-nomad/login` with the policies `default` and `obo-sts` only.
  Nomad renewed it past its period.
- **TLS** (T1, T2): the service and the mock API refuse to start with an
  `http://` issuer.
- **One-time ID tokens** (D1 to D8): an ID token trades only for a grant,
  only by its own agent, and only once. Of five racing trades of one ID
  token, exactly one won. A respelled signature was still refused as used.
- **Grants and hops** (S1 to S14): spending a grant adds no hop, handing
  over nests `act`, and a later token never outlives the one it came from.
  Agent-b could not reach an API hermes could not, could not widen scope,
  and could not take a hand-over before the person approved it.
- **Headless agents** (H1 to H16): the device flow worked end to end with
  PKCE. Each device code, user code and callback worked once. The approval
  POST failed without the page's cookie and with another login's cookie,
  the page refused framing, and an agent's own Vault login got no sign-in
  code.
- **Revocation** (R1 to R21): revoking a token, a hand-over or a grant,
  withdrawing consent and turning an agent off took effect at the next
  exchange or live check. The run also checked introspection for revoked
  tokens, grants and hand-overs and for withdrawn consent, but not for a
  turned-off agent.
- **Vault policies** (P1 to P5): Vault itself, not the service, refused an
  agent minting another agent's token, signing or reading its client
  secret, and the service minting identity tokens or turning an agent off.
- **Key rotation** (K1 to K3): new tokens carried `kid obo-v2`, and the API
  still accepted `obo-v1` tokens.
- **`may_act`** (M1 to M3): a Vault scope template can read the person but
  cannot name the client (`no value could be found for one of the template
  directives`). Vault cannot write an ID token's `may_act` per agent, so
  the check that `aud` is the agent's own client does that job.

Three rounds of adversarial review found these holes, each now fixed and
covered by a check:

- One ID token could be traded 16 times, by respelling the last character
  of its signature (D8).
- Withdrawing consent for agent-b came undone when the person next signed
  in to hermes, and agent-b never needed consent of its own (S3a, R18b).
- An agent handed a token could reach an API the agent before it could not
  (S6b).
- The consent page could be skipped by a page on another site that posts
  the form (H13, H13a, H14).
- A turned-off or withdrawn agent could still trade a token handed to it
  earlier (R11c, R18c).
- Withdrawal times came from the person's clock (R13).

What the spike does not show:

- Vault's UI in a real browser, including whether it asks the person
  before redirecting.
- HAProxy itself, more than one copy of the service, or load. Pending
  headless sign-ins are held in one copy's memory, so more than one copy needs
  sticky routing or a shared store for them.
- Clean-up: nothing deletes old `used/` and `revoked/jti/` records.
- Instant revocation at an API that does not call `/introspect`. Such an
  API accepts a revoked token until it expires, at most 5 minutes.
- Consent that expires. A `granted/` record lasts until the person
  withdraws it, so one approval of agent-b a year ago still lets any agent
  hand that person's work to agent-b.
- Scopes that mean one thing per API. The scopes chosen when handing work
  to another agent filter scope names at every later API, so APIs that
  share a scope name share that filter.
- Who is in the `people` group. Membership is set by hand, and the guard
  against an agent signing in as a person depends on it.
- The cookie guard on a shared host name. Browsers scope cookies to the
  host name, not the port, so the service needs a host name of its own.
  In the spike, Vault, the service and the mock API all shared `127.0.0.1`.
- Records that never expire. A withdrawal or a turned-off agent lasts
  until someone deletes the record, so the `obo` mount must never set
  `delete_version_after`, which would delete them on a timer and quietly
  lift the revocation.
- Clocks that disagree. A grant's time comes from the service's clock, and
  a withdrawal's from Vault's, so both hosts need NTP.
- An ID token whose trade fails after the service marks it used is spent
  anyway, and the person signs in again.
- The service trusts any identity-token role whose key lists its audience
  in `allowed_client_ids`. Only Vault's configuration keeps that list
  short.

## Conclusion

Build it. Community Vault can carry real RFC 8693 tokens for agents,
with Vault holding the key, the sign-in and every record. The service
decides which agent may reach what, and every API still checks `sub` and
`act` itself.

The build replaces step 2 of the
[proposal](../../proposals/agents-acting-on-behalf-of-a-person-through-vault.md)
and changes step 3. There is no `jwt-obo` mount. Each agent's
identity-token role names only the agent, and this service, not Vault,
writes `sub` and `act`. The build needs a decision record, a Transit key,
a KV mount, an identity-token key for the service's audience, one
identity-token role and read policy per agent, a `people` assignment on
agent clients, one `jwt-nomad` role, and a route through HAProxy on a host
name of its own. Test Vault's UI leg in a browser before the first agent
uses it.
