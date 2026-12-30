---
type: eval
title: 'Eval: macbook-node'
description: 'Definition of done for macbook-node: 15 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T13:09:22+00:00'
slug: macbook-node
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-5.6
  hash: d9f43e9deca0b7f21854daf4e02f00686822ee2e3e0cd470b3a9885ccfe0e6e3
  at: '2026-12-30T13:09:22+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: `just macbook` in bootstrap/ runs a playbook, role included, that Ansible can parse.
  Fails when: bootstrap/justfile has no recipe `macbook`, the recipe does not run playbooks/configure_macbook.yml with inventory/macbook.ini, or ansible-playbook --syntax-check on that pair exits nonzero.
- r2: The Mac is in an inventory of its own, so the playbooks for `all` never reach it.
  Fails when: The new test fails: group `macbook` in bootstrap/inventory/macbook.ini does not hold exactly one host, configure_macbook.yml has a play whose hosts is not `macbook`, or that host's name or ansible_host address appears in bootstrap/inventory/cluster.ini.
- r3: The Mac's Nomad client joins the node pool `macbook`, so no job lands there without naming the pool.
  Fails when: The new test fails: nomad.hcl.j2, rendered with the role's defaults, has no `node_pool = "macbook"` in its client block.
- r4: A job on the Mac can bind a port that only programs on the Mac reach.
  Fails when: The new test fails: the client block of the rendered nomad.hcl.j2 has no host_network `loopback` with cidr `127.0.0.1/32`.
- r5: Nomad and the sandbox VM start at login as agents of the logged-in user, not as root daemons, and are started again when they stop.
  Fails when: The new test fails: for Nomad or for the VM, the role does not write a plist to /Library/LaunchAgents, writes anything to /Library/LaunchDaemons, or loads the agent into a domain other than gui/<uid> or without `become: false`; or the rendered plist, parsed with plistlib, lacks RunAtLoad true, KeepAlive true or LimitLoadToSessionType `Aqua`.
- r6: Every archive and VM image the role downloads is checked against a pinned SHA-256.
  Fails when: The new test fails: the role has no get_url task for Nomad or for Lima, a get_url task has no `checksum` that resolves to `sha256:` and 64 hex digits, or an entry of `images` in the rendered sandbox.yaml.j2 has no such `digest`.
- r7: The Mac's Nomad version follows the cluster's version in hashistack_versions.
  Fails when: The new test fails: the version in the Nomad download URL is not hashistack_versions.nomad from group_vars/all.yml without its `-N` suffix, or it does not follow when the test changes that value.
- r8: The sandbox VM mounts nothing of the Mac.
  Fails when: The new test fails: `mounts` in the rendered sandbox.yaml.j2, parsed as YAML, is missing or is not an empty list. A missing key counts as a failure.
- r9: A container that Nomad starts on the Mac can run only under gVisor.
  Fails when: The new test fails: the Docker daemon.json that the rendered sandbox.yaml.j2 writes does not have `default-runtime` equal to `runsc`, or the docker plugin in the rendered nomad.hcl.j2 does not have allow_runtimes equal to exactly ["runsc"].
- r10: A container in the VM reaches no private address except the Mac on TCP port 1934.
  Fails when: The new test fails on the nftables rules in the rendered sandbox.yaml.j2: traffic from docker0 in the forward hook does not go through the filter chain; that chain does not drop 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 100.64.0.0/10, 169.254.0.0/16 and IPv6; an accept other than established/related and 192.168.5.2 tcp dport 1934 stands before those drops; or a new connection from docker0 to the VM itself is not dropped in the input hook.
- r11: Docker in the VM does not start unless the egress rules loaded.
  Fails when: The new test fails: the rendered sandbox.yaml.j2 writes no drop-in for docker.service that has both `Requires=` and `After=` on the unit that loads the egress rules, or that unit's ExecStart does not load the file the rules are written to.
- r12: The role keeps the Mac awake, also with the lid closed.
  Fails when: The new test fails: no task of the role runs `pmset -a` with both `sleep 0` and `disablesleep 1`.
- r13: `localstack status` and `localstack monitor` judge a `system` job by the ready nodes of the job's own pool, and a job in pool `all` by the ready nodes of every pool.
  Fails when: The new test fails. It feeds /v1/nodes and /v1/jobs/statuses payloads through list_nodes, job_statuses and judge_all, which both commands use, with 5 ready nodes in `default` and 1 in `macbook`. Cases: a `default` job with 5 running is not HEALTHY 5/5; a `default` job with 4 running is not DEGRADED 4/5; a `macbook` job with 1 running is not HEALTHY 1/1; an `all` job with 6 running is not HEALTHY 6/6; or an `all` job with 5 running is not DEGRADED 5/6.
- r14: The knowledge bundle and the bootstrap README cover the Mac.
  Fails when: The decision record `*-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md` or .okf/nodes/macbook.md is missing, .okf/nodes/placement.md does not link macbook.md, or bootstrap/README.md does not name `just macbook`. The pre_commit gate runs kmctl check on these pages.
- r15 (judgment): The decision record states why Hermes runs on the Mac as a native process, who can start a job there, and what an escape from gVisor reaches.
  Fails when: The record leaves out one of these: macOS grants access to the Apple apps per program and only in a login session; the node pool stops accidents only, because whoever may submit a job may name the pool, and a raw_exec job reads what the user reads; root in the VM after a gVisor escape can remove the egress rules and reach the LAN and the Mac's loopback ports, but not the native jobs' tokens in Nomad's job folders.
