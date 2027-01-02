---
type: eval
title: 'Eval: sandbox-reads-through-forage'
description: 'Definition of done for sandbox-reads-through-forage: 9 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T18:53:49+00:00'
slug: sandbox-reads-through-forage
signoff:
  signer: human:jasperginn@gmail.com
  hash: 584afb8fd37b0dc9d0ceecf86fc58175f96b9e16ddd58d92143fda6c2d8756bc
  at: '2027-01-02T18:53:48+00:00'
verified:
  by: human:jasperginn@gmail.com
  at: '2027-01-02T18:53:48+00:00'
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The chat sandbox's firewall chain accepts new connections to exactly three ports of the Mac: 1934, 1936 and 3672.
  Fails when: In the rendered sandbox.yaml.j2, the accept rules of chain fence, apart from 'ct state established,related accept', open any address other than 192.168.5.2 or a port set other than {1934, 1936, 3672}, or come after the drop of the private ranges. The builder renames test_containers_reach_only_the_two_proxies_of_the_private_ranges to the name in the command and keeps its other assertions.
- r2: Of the container networks, only the chat sandbox's may reach forage's port on the Mac.
  Fails when: Following each jump of chain forward in the rendered rules, the set of bridges whose chain accepts port 3672 is not exactly {docker0}: docker0 is missing, or ship0 or forage0 is in it. The builder writes this test.
- r3: The job hermes-runtime hands start.sh forage's address on the Mac.
  Fails when: The Env of the rendered hermes-runtime job's sshd task does not hold exactly one variable with the value 192.168.5.2:3672. The builder writes this test.
- r4: With the chat job's environment, start.sh starts a relay from 127.0.0.1:3672 in the sandbox to forage on the Mac, which gives up dialing within 10 seconds.
  Fails when: start.sh, run with stubs and the Env of the rendered hermes-runtime job, does not call socat exactly once with a listener on port 3672, or that call's listener lacks bind=127.0.0.1, or its other address does not dial TCP 192.168.5.2:3672, or that address has no connect-timeout option with a value above 0 and at most 10. The builder writes this test and has the socat stub record the arguments of every call.
- r5: start.sh starts forage's relay only when the job gives the address, so the build sandbox gets none.
  Fails when: start.sh, run with stubs once with the Env of the rendered hermes-runtime job and once with that of hermes-ship-runtime, does not reach sshd in both runs, or socat gets a listener on port 3672 in any run but the first, or in neither. The builder writes this test, and it waits for the background socat calls before it reads them.
- r6: Both sandbox jobs run a new version of the image, because start.sh is in it.
  Fails when: The version that services.tf gives to hermes_runtime or to hermes_ship_runtime is not 0.1.7. The builder writes this test, and updates the two tests in the file that pin 0.1.6.
- r7: Forage keeps no list of the pages it read.
  Fails when: The Env of the rendered hermes-forage job's forage task does not set FORAGE_REQLOG to the string 0. The builder writes this test.
- r8: Forage starts with its shared cache off and the image's other settings kept.
  Fails when: The job's start command runs on a made-up settings file with server.workers: 2, a cache section with enabled: true and nested extract and search sections that each have enabled: true, and later top-level sections with their own enabled: true. The settings that the stubbed python then sees differ from that file in anything other than cache.enabled being false and server.workers being 1. The builder writes this test on the started() helper, and gives MADE_UP a cache section so that the existing tests still start.
- r9: Forage does not start when its settings have no cache line to switch off.
  Fails when: The job's start command exits 0 or starts the stubbed python on a settings file that has the server.workers line but whose cache section has no enabled line of its own, only nested ones, while another top-level section has enabled: false. That other line must not count as the cache's. The test also shows that the same file with enabled: true in the cache section does start. The builder writes this test.
