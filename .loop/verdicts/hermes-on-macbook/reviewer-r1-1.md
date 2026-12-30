---
type: verdict
title: 'Verdict: hermes-on-macbook reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-on-macbook: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T16:43:28+00:00'
slug: hermes-on-macbook
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The port is sound and I found nothing that should stop the switch. There are four findings, none blocking. Two are small defects with plain fixes, and I would put both in before the switch, because they touch the running job. The other two are pages that now say something false.

## Checked

- **Gates.** `gate_stamp hermes-on-macbook` was green on fingerprint 08fe5f37: `pre_commit`, `cli_tests` and every row with a command.
- **Eval rows.** I read every test in `test_hermes_on_macbook.py` against its `fails_when`. They run the rendered scripts, the proxy, git and start.sh, and parse the jobs with Nomad. I found no empty test. r9 passes on Linux and cannot see f2, which needs Apple's git.
- **r41, judged: holds.** On the Mac, `ssh -G` with Hermes's port, user and `accept-new` gave ServerAliveInterval 5, ServerAliveCountMax 3 and `/opt/data/.ssh/runtime_known_hosts`. The config task writes the pinned key to that file, and `accept-new` refuses a changed key.
- **r42, judged: holds, apart from the firewall sentence in f3.** hermes.md and macbook.md describe the native tasks, the tunnel, the pf rules, the Docker volume that goes with the VM, and going back.
- **The image's start-up against the native tasks.** I read upstream's Dockerfile, `stage2-hook.sh`, `main-wrapper.sh` and the dashboard's run script. The migration, `skills_sync.py`, HOME, the two built UIs and the dashboard's arguments are all kept. The old `gateway.pid` in the copied data is only believed while its lock is held.
- **Hermes's environment filtering, read in its source.** config.yaml's `${NOMAD_...}` values are expanded from the process environment before the MCP filter applies. The ssh key path reaches `TERMINAL_SSH_KEY` through the same config load. The ssh control socket uses a short path under `/tmp`. `/restart` sees launchd's `XPC_SERVICE_NAME` if Nomad passes its own environment on, which I took from Nomad's documented behaviour and did not test.
- **Proxy.** I ran the new and the old script against a stub upstream: normal, 4xx, chunked 5xx, 304, HEAD, garbage, a cut chunked body and a cut Content-Length body. Only the last got worse (f1). From the Mac, Hermes's own Python reached both edge names with certificate checks on (403 without a token, and 200).
- **pf.** The loaded rules on the Mac match the template and pf is enabled. The VM's own rules let containers reach only 1934 on the Mac, so the token proxy on 8093 is out of the sandbox's reach. I did not see the rules come back after a reboot.
- **Tunnel.** On radxa the authorized_keys options are as written, and `sshd -T` gives 15 and 3 for hermes-tunnel only. Other users are unchanged.
- **start.sh.** The keys go to root's own files and out of the environment before sshd and socat start.
- **Playbook.** cluster.ini is tracked, so it is always there. Without it, or with firebat down, the run stops at the ghcr.io login for lack of the login, and changes nothing on radxa.
- **Private data.** No ticket id and not the Mac's own hostname in the diff.

## Findings

- **f1.** `_relay` passes on the upstream's Content-Length and then copies until `read1` returns nothing. `http.client` returns nothing, without an error, when the upstream closes early. The handler then waits for the next request on the open connection. In my run the client hung until its 6 second timeout, where the old script gave `RemoteDisconnected` at once. It needs an upstream or HAProxy that goes away in the middle of an answer. Setting `self.close_connection = True` when fewer bytes went out than promised fixes it, and a test with a short body would hold it. Not blocking, because the fix is that small.
- **f2.** `GIT_TRACE` on the Mac shows `git credential-osxkeychain get` running before our helper. It comes from the command line tools' own gitconfig, which `GIT_CONFIG_SYSTEM` does not replace. git also offers a working login to every helper to store, so I expect an expired token to be tried first and one git call to fail each time. I did not run the store step. With an empty `helper =` first, the trace shows only our helper. The effect is small, because the model's git runs in the sandbox.
- **f3.** `sudo ufw status` on radxa still lists 8642 and 9119 from .30 and 1934 from 10.89.50.0/24, and `null_resource.firewall` has no step that removes a rule. Add them to the "Still live until someone deletes them" row, and correct the sentence under "Going back to radxa" in hermes.md. Nothing will listen there after the switch, so it is a wrong page and not an open door.
- **f4.** `ai.drawio` (and its PNG) says "Python agent on radxa" and "sshd in gVisor on radxa". `.okf/components/devcontainer.md` lines 134 to 141 describe the old recipes. `github_token_refresher.py` line 14 names the old image.

## Notes

- The image had `ffmpeg` and the Mac has none. Voice notes do not need it. Spoken replies as Telegram voice messages would, but no toolset in config.yaml turns those on.
- The tunnel tries 10 times in 5 minutes and then waits for the rest of that time, so after a longer outage of radxa it can take a few minutes to come back. hermes.md says every 10 seconds.
