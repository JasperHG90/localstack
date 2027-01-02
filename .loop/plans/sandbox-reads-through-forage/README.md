---
type: plan
title: 'Plan: sandbox-reads-through-forage'
description: Scripts in Hermes's sandbox, the blog scraper first, read web pages through forage.
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T18:10:31+00:00'
slug: sandbox-reads-through-forage
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# sandbox-reads-through-forage

Relayed from: none

## Intent

On 2027-01-02 the operator asked that the blog scraper reads pages through forage, as Hermes's own `web_extract` does
since that day. The scraper is a set of Python scripts that Hermes runs in its sandbox, the job `hermes-runtime`. Forage
answers on the Mac's loopback, port 3672, and the sandbox's firewall rules drop that port. So the scripts cannot reach it.

The sandbox gets one more port of the Mac, 3672, in the way it has OpenViking's: a rule in the chain `fence`, and a relay
in `start.sh` from `127.0.0.1:3672` inside the sandbox, which the scripts already try. The sandbox for builds and forage
itself keep their rules. `start.sh` is in the image, so the image gets a new version. Hermes wrote a first patch of this,
without the new version and without the next point.

Forage shows what it read in two ways, which was fine with Hermes as the only caller. `GET /admin/requests` lists the last
pages to every caller without a key. And its cache of 60 seconds is shared, so an answer says whether someone else just
asked for that page. Code in the sandbox can be steered by a page it read, and has the internet, so it could send away
which pages Hermes opened. Both go off in the same change: `FORAGE_REQLOG=0` left the list empty
(spike:sandbox-reads-through-forage/2), and one more `sed` line in the job sets `cache.enabled` to false
(spike:sandbox-reads-through-forage/3). Page addresses stay in the task's log.

One way stays open. Forage's browser is one for all callers and keeps cookies, so a site can show one caller traces of what
the other opened there (spike:sandbox-reads-through-forage/3). Forage is not logged in anywhere. A second forage needs 4 GB
more, which the VM does not have. This is for the operator to accept in the decision record below.

ADR 0091 says that the sandbox of the chats reaches only the internet and the ports 1934 and 1936. A third port changes
that, so the change brings a new record, as a draft that the operator accepts on the pull request. It replaces that one
rule, and names the risks: the shared cookies and a busy forage. ADRs 0066, 0078 and 0091 get a dated line that links to it.

The sandbox can keep forage busy. Hermes's own request then goes to a free service of an outside company, as when forage
is down. That is accepted: the sandbox runs Hermes's work, and the scraper reads few pages.

The scripts are a skill in Hermes's data, not in this repository. They fall back to their own fetch while forage does not
answer. As they are now, they would get worse with the port open: for Uber, OpenAI and Mistral forage uses its browser and
returns the main text only, 0 to 8 links instead of 168 to 272, and no error. With `"engine": "trafilatura"` in the
request it returns the whole page (spike:sandbox-reads-through-forage/1). So the page of Hermes names that field, and the
pull request says that the skill needs it before the rules are loaded.

That the sandbox reaches the port is checked live after the deploy. The Mac's address in the VM, `192.168.5.2`, already
leads to a listener on the Mac's loopback for port 1934, and forage's is one too. Loading the rules into the running VM is
the operator's step, on the page of the node, and comes after the apply that turns the list and the cache off. Until then the
new relay gives up after a few seconds (`connect-timeout`), so that a script does not hang.

## Problems

- P1: Scripts in Hermes's sandbox cannot reach forage, so the blog scraper reads pages with its own plain fetch.
- P2: Forage shows every caller without a key which pages Hermes read, in its list and through its cache, which matters once the sandbox is a caller.

## Goals

- G1: The blog scraper can read pages through forage, and forage does not tell its sandbox which pages Hermes read, apart from the cookies the operator accepts.

## Outcomes

### O1: The sandbox of the chats reaches forage on 127.0.0.1:3672, and no other container does
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `bootstrap/roles/macos_node/templates/sandbox.yaml.j2`, `applications/hermes-runtime/start.sh`, `deployments/applications/services.tf`, `deployments/applications/services/hermes-runtime.hcl`, `.okf/components/hermes.md`, `.okf/nodes/macbook.md`, `.okf/decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md`, `.okf/decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md`, `.okf/decisions/0091-a-terraform-list-says-what-hermes-s-sandboxes-may-push-to.md`, `new:.okf/decisions/0095-scripts-in-hermes-s-sandbox-read-web-pages-through-forage.md`
- checked by: tests of the rules, of the job and of the relay that `start.sh` starts
- seen by: calling code

### O2: Forage keeps no list of the pages it read and no cache of them
- kind: support
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/applications/services/hermes-forage.hcl`, `.okf/components/hermes.md`
- checked by: tests that the job turns the list and the cache off
- seen by: nobody

## Could invalidate this plan

- R1: Forage does not return the whole page of the scraper's listings, so the scraper finds fewer articles through it.
  Settled: it does with `"engine": "trafilatura"` in the request (spike:sandbox-reads-through-forage/1).
- R2: Forage's list of pages cannot be turned off, so the sandbox could read what Hermes opened.
  Settled: `FORAGE_REQLOG=0` turns it off (spike:sandbox-reads-through-forage/2).
- R3: Forage's shared cache cannot be turned off from the job. Settled: one line of `sed` does it
  (spike:sandbox-reads-through-forage/3).
