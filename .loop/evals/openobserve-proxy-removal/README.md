---
type: eval
title: 'Eval: openobserve-proxy-removal'
description: 'Definition of done for openobserve-proxy-removal: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T09:56:48+00:00'
slug: openobserve-proxy-removal
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus
  hash: ae0f5f69114a693d96be24ce0cda1a22fdb6cbeff98db23170de993babcf7c7a
  at: '2026-12-12T09:56:48+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the edge sends openobserve.lab.orangecluster.nl straight to OpenObserve at 192.168.2.29:5080
  Fails when: the openobserve.lab route is missing or its backend is any address or port other than 192.168.2.29:5080
- r2: the infrastructure root holds no oauth2-proxy-openobserve: no jobspec file, no nomad_job, no KV write under default/oauth2-proxy-openobserve/, no firewall entry for 4183, and no openobserve.lab redirect URI on the oauth2-proxy Vault client, which keeps the dash and registry-ui redirect URIs
  Fails when: the jobspec file exists, any .tf in deployments/ names oauth2_proxy_openobserve, oauth2-proxy-openobserve or port 4183, the oauth2_proxy client lists https://openobserve.lab.orangecluster.nl/oauth2/callback, or it lost the dash or registry-ui redirect URI
- r3: the dash openobserve tile names only the openobserve job on orangepi4a and its connect text says the UI signs in with SSO through Vault and Dex
  Fails when: the tile lists oauth2-proxy-openobserve or any job besides openobserve, or its auth text still tells the reader to sign in to Vault and then as root
- r4: scripts/check_oauth2_proxy_guard.py checks only the oauth2-proxy jobspecs that still exist, and passes on them and on its self-test
  Fails when: the script still lists the removed jobspec (it then reports not found and exits 1), or its self-test fails
- r5: the docs, the knowledge bundle and the edge diagram describe openobserve.lab as routed straight to 5080 with no proxy, two oauth2-proxy instances rather than three, and native root login kept on with the reason; repo hooks, the CLI suite and kmctl check pass
  Fails when: a page under docs/ or .okf/components, .okf/nodes or .okf/architecture still names port 4183, says 'three oauth2-proxy' or names an openobserve copy of the oauth2-proxy client, the edge.drawio still holds an oauth2_proxy_openobserve cell, just pre_commit fails, the CLI suite fails, or kmctl check fails
- r6 (judgment): after both applies from main: https://openobserve.lab.orangecluster.nl serves OpenObserve's own login page; /config/dex_login through the edge leads to Dex and Dex to Vault's authorize page; rows from the last few minutes land in the nomad stream; Nomad lists no oauth2-proxy-openobserve job; ufw on orangepi4a has no 4183 rule; and vault kv metadata get on both default/oauth2-proxy-openobserve/ paths finds nothing
  Fails when: any of those curl, nomad, ufw or vault checks fails, or a resource in either full plan is left unaccounted for
