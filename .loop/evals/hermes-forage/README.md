---
type: eval
title: 'Eval: hermes-forage'
description: 'Definition of done for hermes-forage: 27 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:47:35+00:00'
slug: hermes-forage
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 184d29dda3bc4e0c66aa97f3d64cea307b1d0a2f0b36c0b843193a40b39fe377
  at: '2027-01-01T20:47:35+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Terraform runs forage as a job of its own on the Mac, from the pinned image.
  Fails when: services.tf has no nomad_job resource hermes_forage made from services/hermes-forage.hcl, or the rendered job is not in the node pool macbook, or does not have exactly one task, or that task's driver is not docker, or its image is not exactly ghcr.io/aldemaroc/forage@sha256:fbfa3ef909a02d288ff71f0043075d315502c59b701a26895a2d9e56c7319aa5. The builder writes this test, in the new file cli/tests/test_hermes_forage.py, as for every row that names that file.
- r2: Forage's job gets no token, key or other secret.
  Fails when: In the rendered job hermes-forage, the group or the task has a vault block, the task has an identity with env or file true, a template reads a Vault secret, or a name in its Env contains TOKEN, KEY, SECRET or PASSWORD. The builder writes this test.
- r3: Forage's container has no Linux capability and no way to get one.
  Fails when: In the rendered job hermes-forage, cap_drop is not exactly ["ALL"], cap_add names any capability, security_opt does not hold no-new-privileges, or privileged is true. The builder writes this test.
- r4: Forage's container runs under gVisor.
  Fails when: The runtime setting of forage's container in the rendered job is present and not runsc, or it is absent while default-runtime in the daemon.json that sandbox.yaml.j2 writes is not runsc, or there is no job hermes-forage. The builder writes this test.
- r5: Forage's port is published on the Mac's loopback only.
  Fails when: The group of the rendered job hermes-forage does not have exactly one port, or that port is not static, or its host_network is not loopback, or it does not lead to port 3672 in the container, or the container's ports setting does not name exactly that port. The builder writes this test.
- r6: Forage may use 4 GB of memory and no more.
  Fails when: In the rendered job hermes-forage, memory is not 4096 MB, or memory_max is set to anything but 4096. The builder writes this test.
- r7: hermes-runtime gives up 4 GB and keeps 8.
  Fails when: In the rendered job hermes-runtime, the memory of the task sshd is not 8192 MB, or memory_max is set to anything but 8192. The builder writes this test, and changes test_the_sandbox_is_sized_for_builds in test_hermes_on_macbook.py, which expects 12288.
- r8: The memory caps of the three containers in the VM leave it at least 2 GB.
  Fails when: The caps (memory_max, or memory without one) of the tasks in the rendered jobs hermes-runtime, hermes-ship-runtime and hermes-forage add up to more than the memory in sandbox.yaml.j2 minus 2 GiB, or one of the three jobs is not counted. The builder writes this test, and adds forage to the sum in test_the_runtime_keeps_its_limits_under_docker.
- r9: Forage is alone on a Docker network of its own, which a new VM makes with the bridge forage0 after its firewall rules are loaded.
  Fails when: network_mode of forage's container is missing, is host, bridge or default, or is also the network_mode of hermes-runtime or hermes-ship-runtime. Or sandbox.yaml.j2 does not have exactly one 'docker network create' that gives that network the bridge name forage0, or that command comes before 'systemctl enable --now sandbox-egress.service'. The builder writes this test.
- r10: The firewall lets forage reach the internet and nothing private, Hermes's proxies among it.
  Fails when: In the rules that sandbox.yaml.j2 writes, the chain forward does not have exactly one rule for forage0, a jump to a chain that no other bridge jumps to, or that chain is not exactly three rules in this order: 'ct state established,related accept', a drop of exactly the ranges 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 100.64.0.0/10 and 169.254.0.0/16, and 'meta nfproto ipv6 drop'. Any accept for 192.168.5.2 fails. It also fails when docker0 no longer jumps to fence or ship0 no longer jumps to ship_fence. The builder writes this test, and changes test_containers_reach_only_the_two_proxies_of_the_private_ranges in test_macbook_node.py, which allows two jumps.
- r11: The firewall drops every new connection from forage to the VM itself.
  Fails when: In the rules that sandbox.yaml.j2 writes, no rule of the chain input drops ct state new for forage0, or a rule before it accepts traffic from forage0, or docker0 or ship0 lost the same drop. The builder writes this test, and changes the tests in test_macbook_node.py and test_hermes_github_ship.py if they no longer match that chain.
- r12: The firewall lets the VM pass the Mac's connections on to forage.
  Fails when: In the rules that sandbox.yaml.j2 writes, the chain output has no rule that accepts traffic to forage0 before its 'jump fence', or no longer accepts lo, docker0 and ship0 there. The builder writes this test.
- r13: Forage's container writes its own name server before it starts forage.
  Fails when: The command and args of the rendered job, run with /etc/resolv.conf and /etc/forage/config.yaml moved to a temporary folder and a stand-in for the program python -m app.main, do not start that stand-in, or at that moment resolv.conf has no 'nameserver' line or has one with a private or loopback address. It also fails when the job's network has a dns block, because Nomad would mount a file that the VM cannot see. The builder writes this test.
- r14: Forage starts with one worker and every other setting of the image's own configuration.
  Fails when: The command and args of the rendered job, run as in r13 over a made-up config.yaml with server.workers: 2, other server settings, and the sections extract.domain_overrides and browser, start the program with a configuration (the file that FORAGE_CONFIG names, or /etc/forage/config.yaml) whose server.workers is not 1, or that differs from the made-up one in any other value. The builder writes this test.
- r15: Each deploy replaces Hermes's plugins/web-forage with forage's plugin, with only the availability check changed.
  Fails when: After the setup.sh of hermes.hcl runs in sh, with /opt/data moved to a temporary folder, a stand-in curl that gives only a small made-up archive of forage and fails for every other address, and the script's SHA-256 set to that archive's, plugins/web-forage does not hold exactly the files of the archive's folder plugins/web/forage, or a file other than provider.py has other bytes, or provider.py differs in any line but the one 'return bool(_forage_url())' of is_available. A file that only an earlier copy had, or one from elsewhere in the archive, counts as a failure. The builder writes this test.
- r16: The installed plugin never offers itself to Hermes, so no search goes to forage.
  Fails when: The provider.py that setup.sh installs from the made-up archive, loaded in Python with stand-ins for Hermes's modules and httpx, has a provider whose is_available() returns anything but False, with FORAGE_URL set or without it, or whose name is not forage, or whose supports_extract() is not True. The made-up provider.py has the is_available of the pinned commit, which returns bool(_forage_url()). The builder writes this test.
- r17: Hermes's settings send pages to forage and leave searches to the free services in turns.
  Fails when: After setup.sh runs with a good archive, web.extract_backend in the config.yaml in the data folder is not forage, or web has backend, search_backend or provider_tier, or web.keyless_rescue is there and not true. The builder writes this test.
- r18: The setup script downloads forage's plugin at the pinned commit and accepts only the pinned archive.
  Fails when: The addresses with aldemaroc/forage that the setup script gives the stand-in curl are not exactly https://github.com/aldemaroc/forage/archive/52a543779b259bfc77f2a94cacd0128a7f0d12aa.tar.gz, once, or the SHA-256 that the script checks for that archive is not e373194ad1a65ab1814c1e2667f86c474ebcd20b15f6f64ac4a5f07a04a5c83a. Other archives and their SHA-256 values in hermes.hcl do not count. The builder writes this test, and changes test_the_plugins_come_from_the_pinned_commit, which allows no other SHA-256 in the file.
- r19: The setup script finishes and warns when forage's plugin cannot be fetched, checked or changed, so Hermes still starts.
  Fails when: For any of six cases, setup.sh exits nonzero, does not print 'hermes: config sync complete', or prints no line with 'WARN' that names forage. The cases are: curl exits 22 for forage, curl gives a readable archive with another SHA-256, and curl gives an archive with the right SHA-256 whose is_available has another body than 'return bool(_forage_url())'; each with and without a copy from an earlier deploy. The builder writes this test.
- r20: When the new plugin cannot be fetched, checked or changed, the copy of the last deploy stays and is still used.
  Fails when: For any of the three problems of r19, with a copy from an earlier deploy, a file in plugins/web-forage is missing, added or has other bytes after setup.sh ran, or web.extract_backend in the config.yaml in the data folder is not forage, or the script never asked curl for forage's archive. The builder writes this test.
- r21: When the first deploy cannot install the plugin, web_extract stays on the free services it uses today.
  Fails when: For any of the three problems of r19, without an earlier copy, plugins/web-forage exists after setup.sh ran, or the config.yaml in the data folder names a service in web.extract_backend or web.backend, or is not valid YAML with the settings terminal and plugins still in it, or the script never asked curl for forage's archive. The builder writes this test.
- r22: Hermes loads forage's plugin.
  Fails when: After setup.sh runs with a good archive, plugins.enabled in the config.yaml in the data folder does not hold web-forage, or plugins.disabled does. The builder writes this test, and lets the exact list in test_inbox_and_market_desk_are_on hold the name.
- r23: The plugin's extra tool forage_full_extract is off on every platform.
  Fails when: agent.disabled_toolsets in the config.yaml that the deploy writes does not hold forage, the toolset of that tool, or no longer holds browser, a2a and computer_use. The builder writes this test.
- r24: The gateway and the dashboard of Hermes both look for forage where its job listens.
  Fails when: For the task hermes or the task dashboard of the rendered job hermes, the address is not http on 127.0.0.1 or localhost with the static port of the job hermes-forage. The address is FORAGE_URL in the task's Env, or else in the .env that the config step writes, or else the plugin's default http://localhost:3672. The builder writes this test.
- r25: The steps for the running VM load the firewall rules before they make forage's network.
  Fails when: No single list item or section of .okf/nodes/macbook.md has a 'docker network create' command with com.docker.network.bridge.name=forage0 and the network that the job hermes-forage uses, or 'nft -f /etc/nftables.d/sandbox-egress.nft' does not come before it in that same item or section, or a command there is 'limactl delete' or restarts sandbox-egress.service. The builder writes this test.
- r26 (judgment): The page of the node tells the operator the whole change to the running VM, without a rebuild.
  Fails when: .okf/nodes/macbook.md does not say that the new rules must be written into the VM's file before they are loaded, or does not say to do these steps before the job hermes-forage is deployed, or does not say that with the network and the old rules forage reaches Hermes's proxies, or tells the reader to rebuild or delete the VM for this change.
- r27 (judgment): The component page of Hermes says how it reads pages and searches now, and what each container may use.
  Fails when: .okf/components/hermes.md does not say that pages go to forage on the Mac and searches to the free services as before, or does not say that the deploy changes is_available() in the plugin and why, or does not say that a free outside service gets the address of a page when forage cannot read it, or still gives hermes-runtime 12 GB, or does not give it 8 GB and forage 4.
