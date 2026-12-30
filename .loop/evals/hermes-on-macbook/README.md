---
type: eval
title: 'Eval: hermes-on-macbook'
description: 'Definition of done for hermes-on-macbook: 41 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T16:00:22+00:00'
slug: hermes-on-macbook
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 1746be8bc916de19ebb11343066511c5eb5580b0d098541564f973c183cd47f8
  at: '2026-12-30T16:00:22+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Both Hermes jobs run on the MacBook and nowhere else.
  Fails when: The new test fails: hermes.hcl or hermes-runtime.hcl, rendered with stand-in values and parsed by `nomad job run -output`, has NodePool other than `macbook`, or a job or group constraint on a hostname.
- r2: Neither job waits for a Consul agent, which the Mac does not have.
  Fails when: The new test fails: the parsed hermes or hermes-runtime job has a group or task service whose Provider is not `nomad` (empty means Consul), or has no service at all.
- r3: Hermes runs natively, under the task names and Vault roles it has today.
  Fails when: The new test fails: the parsed job's id is not `hermes`, a task's driver is not `raw_exec`, or one of these tasks is missing or has another Vault role: config, ov-auth-proxy and hermes with `hermes`; llm-token-proxy with `agentgateway-hermes`; github-token-refresher with `hermes-github`.
- r4: Nomad, which is not root on the Mac, can start every task of the hermes job.
  Fails when: The new test fails: a task of the parsed hermes job sets `user`, a template sets `uid` or `gid`, or a task or group mounts a Nomad volume.
- r5: No part of the native job reads a path that existed only in the container.
  Fails when: The new test fails: an absolute path that starts with /secrets, /alloc, /local, /tmp/hermes, /tmp/setup.sh or /opt/hermes is left in a command, argument, env value or template of the rendered hermes job (config.yaml, gitconfig and start scripts included), or github_token_refresher.py has such a path as a default.
- r6: The config step fills Hermes's data folder from the job's own files when it runs as a native process.
  Fails when: The new test fails. It runs the rendered config script with sh, with NOMAD_TASK_DIR and /opt/data pointed at temporary folders and curl replaced by a stub that fails. The script exits nonzero, or the data folder lacks .env, config.yaml, SOUL.md, a SKILL.md of skills-library with its original text, or the plugins model-providers/agentgateway, ask_diagnostician and ask_maintainer.
- r7: Hermes's ssh key setting names the key file of the `hermes` task, not of the `config` task that writes config.yaml.
  Fails when: The new test fails: terminal.ssh_key, after Nomad's rendering in the task that writes config.yaml and Hermes's own ${VAR} expansion with the hermes task's environment, is not the path where the hermes task's runtime_key template lands, or that template's perms are not 0400.
- r8: The GitHub MCP server gets the token that github-token-refresher wrote.
  Fails when: The new test fails. It expands ${VAR} in the rendered mcp_servers.github entry with the hermes task's environment, as Hermes does at load, then runs the command with a stub npx and only PATH, HOME and the entry's own env, because Hermes 0.23.4 passes a server only a short list of its variables, and no NOMAD_* one. The stub does not see the content of the refresher's GH_TOKEN_FILE in GITHUB_PERSONAL_ACCESS_TOKEN.
- r9: git gets the token that github-token-refresher wrote.
  Fails when: The new test fails: `git credential fill` for https://github.com, run with the rendered gitconfig and the git and NOMAD_* variables of the hermes task, does not print username x-access-token and the content of the refresher's GH_TOKEN_FILE as password; or neither the hermes task nor the role points git at that gitconfig.
- r10: Cron jobs keep their times: Hermes works in UTC on a Mac with Dutch time.
  Fails when: The new test fails: `timezone` in the rendered config.yaml is not `UTC`, or a task of the hermes job or its .env sets HERMES_TIMEZONE to another value.
- r11: The native start does what the image's start-up did, in the same order.
  Fails when: The new test fails. It runs the rendered start script with stub programs in temporary folders. skills_sync.py does not run, a bundled skill that it adds and that skills-library also has is still there when the gateway starts, or `hermes gateway run` is not the last thing started.
- r12: The gateway and the dashboard have the environment that the image set.
  Fails when: The new test fails: for the hermes task or the dashboard task, HERMES_HOME, HOME or HERMES_WRITE_SAFE_ROOT is not /opt/data, or HERMES_WEB_DIST or HERMES_TUI_DIR is not a folder that the macos_hermes role builds. Values may come from the task's env or its start script.
- r13: The dashboard is a task of its own on port 9119, with the Vault sign-in it has today.
  Fails when: The new test fails: no task other than `hermes` runs `hermes dashboard` with host 0.0.0.0, port 9119 and --no-open; that task lacks HERMES_DASHBOARD_OIDC_ISSUER, HERMES_DASHBOARD_OIDC_CLIENT_ID or HERMES_DASHBOARD_OIDC_SCOPES `openid email`; or a task still sets HERMES_DASHBOARD.
- r14: Voice notes go through whisper.cpp with the `base` model.
  Fails when: The new test fails: stt.provider in the rendered config.yaml does not name an entry of stt.providers with type `command`, or that command, with any wrapper script it calls, does not run the whisper-cli and the ggml-base.bin that the macos_hermes role installs.
- r16: Only programs on the Mac, and its VM, can use the two proxies that add Hermes's tokens.
  Fails when: The new test fails: ov-auth-proxy or llm-token-proxy, started with the script and the environment of its rendered task, listens on any address other than 127.0.0.1, or on a port other than 1934 and 8093.
- r17: The proxy passes a streamed answer on as it arrives.
  Fails when: The new test fails: an upstream sends one server-sent event and holds the second back until the test has read the first through the proxy, and the first does not arrive within 5 seconds; or the whole body that the client reads differs from what the upstream sent.
- r18: The proxy sends the job's own token and drops every credential the caller sent.
  Fails when: The new test fails: for a request with Authorization, x-api-key and x-goog-api-key, the upstream sees any of the caller's three values, or does not see `Bearer` with the token file's present content, also after the file changed.
- r19: Both proxies reach their service by its edge name over TLS, so radxa's firewall does not open and no token crosses the LAN in the clear.
  Fails when: The new test fails: the upstream in the rendered ov-auth-proxy task is not https://openviking-api.lab.orangecluster.nl, the one in llm-token-proxy is not https://agentgateway.lab.orangecluster.nl, or the proxy script turns certificate checks off.
- r20: The A2A listener and the webhook stay on the Mac's loopback, and radxa's loopback ports 9900 and 8644 lead to them.
  Fails when: The new test fails: A2A_HOST or the webhook's host is not 127.0.0.1, their ports are not 9900 and 8644, or no task in the pool `macbook` runs ssh to 192.168.2.50 with exactly the forwards -R 127.0.0.1:9900:127.0.0.1:9900 and -R 127.0.0.1:8644:127.0.0.1:8644.
- r21: The tunnel's key can open those two listeners on radxa and do nothing else there.
  Fails when: The new test fails: the options of the authorized_keys line that the repository writes for the tunnel's key lack `restrict`, `port-forwarding` or a `command` that gives no shell; its permitlisten values are not exactly 127.0.0.1:9900 and 127.0.0.1:8644; or it has no permitopen, or one other than 127.0.0.1:1 (`none` is not valid there, spike 4).
- r22: The tunnel comes back by itself after a cut connection.
  Fails when: The new test fails: the ssh command lacks ExitOnForwardFailure=yes, or a ServerAliveInterval and ServerAliveCountMax that end a dead connection within 5 minutes; or nothing in the repository sets ClientAliveInterval and ClientAliveCountMax for radxa's sshd so that it frees the ports within 5 minutes.
- r23: A tunnel that keeps failing does not stop Hermes, and is tried again.
  Fails when: The new test fails: there is no tunnel task; it is in one group with the `hermes` task and the restart policy that applies to it does not have mode `delay`; or it is in a group or job of its own that has neither restart mode `delay` nor unlimited rescheduling.
- r24: The tunnel checks that it talks to radxa.
  Fails when: The new test fails: there is no tunnel task, or its ssh command or a config file it names sets StrictHostKeyChecking to `no` or UserKnownHostsFile to /dev/null, as the spike did.
- r25: From the LAN only 192.168.2.30 reaches Hermes's API on 8642 and its dashboard on 9119.
  Fails when: The new test fails. It evaluates the pf rules that the macos_hermes role writes, in order and with `quick`. A new TCP connection to 8642 or 9119 from 192.168.2.30 or over lo0 is not passed, one from 192.168.2.50, another IPv4 address or an IPv6 address is not blocked, or a rule blocks ssh on port 22.
- r26: The pf rules are loaded at every boot, and Apple's own pf.conf stays as it is.
  Fails when: The new test fails: the role writes no plist to /Library/LaunchDaemons that has RunAtLoad true and whose command turns pf on (`pfctl -E`) and loads the rules file into an anchor below com.apple/; or a task of the role writes to /etc/pf.conf.
- r27: `just macbook` installs native Hermes too.
  Fails when: bootstrap/playbooks/configure_macbook.yml does not list the role macos_hermes, or ansible-playbook --syntax-check on it exits nonzero.
- r28: Everything the macos_hermes role downloads is pinned.
  Fails when: The new test fails: a get_url task has no `checksum` that resolves to sha256 and 64 hex digits; a git checkout, by module or in a shell task, is not at a full 40-digit commit; a shell task downloads with curl without checking a pinned SHA-256; or a Python or Node install does not use a lock file or exact versions.
- r29: The Mac gets the same Hermes and the same OpenViking plugins as radxa had.
  Fails when: The new test fails: the role does not install Hermes 0.23.4 and the OpenViking plugin at commit 9f150ece247ad683494ab172d738023bd6dc6170, or does not copy applications/hermes/openviking_tools beside that plugin in plugins/memory.
- r30: Hermes's data is a real folder /opt/data that the Mac's user owns.
  Fails when: The new test fails: the macos_hermes role has no file task with path /opt/data that resolves to state `directory` and owner `ansible_user`.
- r31: Spotlight's indexing stays off on the Mac.
  Fails when: The new test fails: no task of the macos_node role runs `mdutil` with `-i off` for all volumes (`-a`).
- r32: The runtime runs under the docker driver with the limits it has today.
  Fails when: The new test fails: a task of the parsed hermes-runtime job has a driver other than `docker`, or sets a `runtime` other than runsc; or the sshd task lacks cap_drop [ALL], cap_add of exactly SETUID, SETGID, SYS_CHROOT and FOWNER, security_opt no-new-privileges, pids_limit 4096 or memory_max 3072, or is privileged or on the host network.
- r33: The runtime's ssh port is reachable from the Mac only, and Hermes dials it there.
  Fails when: The new test fails: the parsed job's port `ssh` is not static 2222 on host_network `loopback`, or terminal.ssh_host in the rendered config.yaml is not 127.0.0.1 with ssh_port 2222.
- r34: The runtime's files are in a Docker volume and no folder of the VM or the Mac is mounted.
  Fails when: The new test fails: the sshd task does not mount exactly one source, a named Docker volume, at /opt/data; a task mounts a host path; or the group still asks for the host volume hermes_runtime_data.
- r35: The runtime's keys arrive as environment variables and are written to files that sshd accepts.
  Fails when: The new test fails. It makes a key pair, encodes it as the job's template does, and runs start.sh with its absolute paths pointed at a temporary folder and stubs for sshd, setpriv and socat. host_key or authorized_keys differs from the original, `ssh-keygen -y` cannot read host_key, or host_key's mode is not 0600.
- r36: A login in the runtime does not see the keys in its environment.
  Fails when: The new test fails: in the run of start.sh that r35 describes, the environment in which the sshd or socat stub starts holds the host key, plain or encoded, or a variable that carried a key.
- r37: The sandbox reaches OpenViking through Hermes's proxy on the Mac.
  Fails when: The new test fails: OV_PROXY in the rendered hermes-runtime job is not 192.168.5.2:1934.
- r38: The runtime image is built for the Mac's processor, under a new tag, so radxa's image stays for going back.
  Fails when: The rebuild recipe in applications/hermes-runtime/justfile does not build for linux/amd64 alone, or `just show` there prints no tag or still prints 0.1.2, the tag of radxa's arm64 image.
- r39: The edge sends the Hermes dashboard's visitors to the Mac.
  Fails when: The new test fails: the `backend hermesgw` block of haproxy.hcl does not have exactly one server, at port 9119 of the ansible_host in bootstrap/inventory/macbook.ini.
- r40: The dash tile and the edge route table say that Hermes is on the Mac.
  Fails when: The new test fails: the `hermes` tile in tiles.json contains `radxa` or its job's node is not `hermes-macbook`, or the hermes-gateway row in docs/reference/edge-routes.md does not give 192.168.2.32 and 9119.
- r41 (judgment): Hermes's ssh to the runtime still accepts only the runtime's pinned host key and still notices within 15 seconds that the runtime went away.
  Fails when: The host key line or the keepalive settings (ServerAliveInterval 5, ServerAliveCountMax 3) no longer reach a file that macOS's ssh reads when Hermes starts it. Hermes passes StrictHostKeyChecking=accept-new and no file names, and ssh takes the user's home from the account, not from HOME.
- r42 (judgment): The knowledge pages describe Hermes on the Mac.
  Fails when: .okf/components/hermes.md or .okf/nodes/macbook.md still says that Hermes or its runtime runs on radxa, or one of these is not described: the native tasks, the tunnel, the pf rules, the Docker volume that is lost when the VM is rebuilt, and how to go back to radxa.
