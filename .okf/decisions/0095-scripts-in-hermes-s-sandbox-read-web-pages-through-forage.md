---
type: decision
title: "ADR 0095: Scripts in Hermes's sandbox read web pages through forage"
description: "The sandbox of Hermes's chats reaches one more port of the Mac, forage's, so that its scripts read web pages as Hermes does."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2027-01-02T18:53:59Z
status: draft
sources:
  - resource: "bootstrap/roles/macos_node/templates/sandbox.yaml.j2"
  - resource: "deployments/applications/services/hermes-forage.hcl"
  - resource: "applications/hermes-runtime/start.sh"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md
  - /decisions/0091-a-terraform-list-says-what-hermes-s-sandboxes-may-push-to.md
---

# ADR 0095: Scripts in Hermes's sandbox read web pages through forage

## Context

Hermes reads web pages through forage, a service of our own on the Mac that opens a page in a
browser when it needs one. Its blog scraper is a set of scripts in the sandbox, which reaches only
the internet and two ports of the Mac (ADR 0091). So the scraper fetches pages itself, and has a
workaround for each site that refuses a plain fetch.

Code in the sandbox can be steered by a page it read. Forage showed every caller, without a key,
which pages it had read.

### Who this affects

The operator, and anyone who writes a script or a skill for Hermes that reads web pages.

## Decision

The sandbox of the chats may reach port 3672 on the Mac, forage's, and `start.sh` relays it to
`127.0.0.1:3672` inside. One reader then serves Hermes and its scripts.

Leaving the scripts with their own fetch keeps the fence smaller, but every site that blocks them
needs another workaround. A second forage for the sandbox would share nothing with Hermes's, but
needs 4 GB more memory than the Mac's VM has.

This replaces one rule of ADR 0091. Its other rules stay.

- The sandbox of the chats **MUST** reach only the internet and the ports 1934, 1936 and 3672 on
  the Mac.
- The sandbox for builds and forage's own container **MUST NOT** reach port 3672.
- Forage **MUST** run with its list of requests and its cache off. Both tell a caller what another
  one read.
- Forage **MUST NOT** hold a login or a token.
- A script **SHOULD** fall back to its own fetch when forage does not answer.

## Consequences

### What becomes easier

- The scraper reads pages that need a browser.
- A new script needs no browser of its own.

### What becomes harder

- A script has to ask forage for the whole page, or some lists of links come back nearly empty
  without an error (spike:sandbox-reads-through-forage/1).
- A page that Hermes reads twice within a minute is fetched twice.

### Risks we accept

- **Hermes and the sandbox share one browser, with its cookies**
  (spike:sandbox-reads-through-forage/3). A site can show the sandbox traces of what Hermes opened
  there. Code in the sandbox can also set cookies, or sign the browser in to an account, and so
  change what a site shows Hermes.
- Forage's `/metrics` shows how many pages it read and when, without their addresses.
- Code in the sandbox can keep forage busy. Hermes then reads the page through a free service of an
  outside company, which sees its address.

## Revisit when

- Forage can give each caller a browser session of its own.
- Forage has to sign in somewhere to read a page.
- The Mac's VM gets enough memory for a second forage.
