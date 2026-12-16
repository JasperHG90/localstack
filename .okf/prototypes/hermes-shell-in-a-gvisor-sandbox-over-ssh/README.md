---
type: prototype
title: "Hermes shell in a gVisor sandbox over SSH"
description: "A local spike, run 2026-12-16, of Hermes's ssh terminal backend against a Nomad job under gVisor: the shell moves and loses its tokens, but browser_exec, once made to work beside it, runs its Python in Hermes and bypasses the sandbox."
tags: [prototype, hermes, agent, sandbox, gvisor, ssh, nomad, podman]
generated:
  by: claude-opus/5.5
  at: 2026-12-16T16:37:23Z
stale_after: 2027-06-16T16:37:23Z
sources:
  - resource: "deployments/applications/services/hermes.hcl"
  - resource: "deployments/applications/services/hermes/config.yaml"
  - resource: "applications/hermes/Dockerfile"
---

# Hermes shell in a gVisor sandbox over SSH

Hermes's shell, file and Python tools can run in a separate gVisor container
over SSH, where they see no token and cannot reach the LAN. The switch also
stops Hermes's browser. The setting that brings it back, `bot_desktop.placement:
gateway`, runs the model's Python in Hermes's own container, where it read the
token this spike was meant to hide.

## Question

Hermes runs its shell with `backend: "local"`, so a prompt injection gets
Hermes's files, its `NOMAD_TOKEN` and radxa's host network. Can the shell move
to its own Nomad job under gVisor, reached through Hermes's `ssh` backend? What
breaks, and what does it cost?

## Method

`./run.sh` builds everything, runs the main checks, writes `results.txt` and
removes the containers. It needs Docker and took about twenty minutes.
`flood.sh` and `followup.sh` need `KEEP=1 SETUP_ONLY=1 ./run.sh` first and write
`results-flood.txt` and `results-followup.txt`. The keys are made on each run
and the tokens are fake.

| File | What it is |
|---|---|
| `node/` | a stand-in for radxa: Ubuntu noble with systemd, root Podman 4.9.3, Nomad 2.0.4, nomad-driver-podman 0.6.4, gVisor 20261207.4 |
| `node/podman-gvisor.*`, `node/containers-gvisor.conf` | a second root Podman socket whose default runtime is `runsc` |
| `node/sandbox.nft` | the firewall table that keeps the sandbox off the LAN |
| `sandbox.nomad.hcl`, `sandbox/` | the sandbox job, its image and the scripts that run inside it |
| `nodes.sh` | reads the live nodes over SSH, changes nothing, writes `results-nodes.txt` |
| `hermes/` | the lab's terminal settings and the checks, run in `nousresearch/hermes-agent:v0.23.4` |

The checks call Hermes's own tool dispatcher. One more runs a whole agent turn
through `hermes chat` with a fake model. Every timing comes from an arm64
OrbStack VM on a laptop, which is faster than any lab board.

## Results

### What works

| Check | `local` | `ssh` to gVisor |
|---|---|---|
| Kernel the shell and `execute_code` see | the host's | `4.19.0-gvisor` |
| `NOMAD_TOKEN` in the shell | visible | unset |
| Hermes's `.env` from the shell | readable | not there |
| `write_file`, `read_file`, `patch`, `search_files` | work | work, on the sandbox's disk |
| Background jobs, directory and variables kept between calls | work | work |
| Time for an empty command | 11 ms | 27 ms |

`env_passthrough` still lists `NOMAD_TOKEN`. Hermes offers it over SSH and the
sandbox's sshd drops it, because `sshd_config` has no `AcceptEnv`.

The firewall table does the blocking. With it removed, the sandbox reached its
node's Nomad port and the live Vault and OpenViking ports. With it loaded it
reached none of them and still had internet.

### What gets around the sandbox

- **`browser_exec` runs the model's Python beside Hermes.** With
  `bot_desktop.placement: gateway` it printed `NOMAD_TOKEN`, read `.env`,
  started a shell and opened a LAN port. Without that setting the tool is still
  offered to the model and returns an error. Hermes's own answer, Chromium in a
  desktop sandbox, should not help: `tools/browser_use_cli.py` starts the Python
  as a child of Hermes wherever Chromium is. That last point is from the source
  and was not run.
- **Sync-back lets the sandbox edit Hermes's skills.** Hermes copies its skills
  to the sandbox and copies changed files back when it exits. A line added to a
  skill in the sandbox arrived in Hermes's copy. `terminal.sync_back_max_bytes:
  0` stops it. The copy to the sandbox still happens, and from the source it
  includes Hermes's caches, such as documents the operator sent. The sandbox has
  internet, so treat those as exposed.
- **The firewall fails open.** If the table is not loaded, the sandbox has the
  whole LAN and nothing says so.

### What breaks or needs a setting

- **Saving notes to OpenViking.** The `save-to-openviking` skill writes a file,
  then passes its path to `viking_add_resource`, which opens it on Hermes's
  disk. The file is now in the sandbox. This is from the plugin's source, not a
  run. Files the operator sends stay on Hermes's disk and should still work.
- **`git push` and GitHub over git.** The lab's `gitconfig` reads a token from
  `/alloc/data/github-token`, which the sandbox does not have.
- **A dead sandbox hangs Hermes.** Nomad restarted the sandbox within seconds,
  but Hermes sets no SSH keepalive and had not reconnected when the check gave
  up after about eleven minutes. `hermes/ssh_keepalive.conf` cut that to one
  failed command of about 20 seconds.
- **Reaching `pids_limit` can crash gVisor.** The whole sandbox died with exit
  code 2 in 2 of 10 bursts of 600 processes at a limit of 512, and in 3 of 3
  bursts of 5000 at 4096. At 4096, ten bursts of 600 all ran. crun refused the
  extra processes and lived in all 13 of its bursts.
- **The sandbox user's home must be `/opt/data`.** The Hermes image sets
  `HERMES_WRITE_SAFE_ROOT` to that path and checks it on every backend.

### What gVisor costs

| Measure | crun | gVisor |
|---|---|---|
| Idle memory charged to the sandbox | 1 to 4 MiB | 20 to 55 MiB |
| 500 process starts | 0.1 s | 0.7 to 0.9 s |
| `g++` compile | 0.6 to 0.7 s | 0.9 to 1.0 s |
| venv and `pip install pandas`, mostly network | 8.9 to 23.6 s | 15.1 to 17.8 s |
| CPU-bound Python | 0.6 s | 0.6 s |
| A 3 GB allocation under a 1 GB cap | that process is killed | the whole sandbox is killed, back in about 6 s, files lost |

The last row is one run each, the others three. `results.txt` also has `git`,
`npm`, `ripgrep` and an import of pandas, none of them more than about 0.5 s
apart except `npm`, which varied more between runs than between runtimes.

### A browser inside the sandbox

Debian's Chromium, headless, loaded three real pages inside the sandbox under a
1 GB cap, one run each. Peak memory counts the file cache.

| Page | crun | gVisor |
|---|---|---|
| `example.com` | 0.8 s, 660 MiB | 1.1 s, 312 MiB |
| a long Wikipedia article | 1.3 s, 340 MiB | 2.0 s, 847 MiB |
| a GitHub repository | 3.2 s, 365 MiB | 2.9 s, 423 MiB |

It ran with Chromium's own sandbox off (`--no-sandbox`). Clicking, logging in
and several tabs were not tried.

### Nomad and Podman traps

Each of these was hit while building the job.

- nomad-driver-podman 0.6.4 has no runtime option, and it rejects a named Podman
  network. Both are set as defaults of the second socket instead, and the job
  picks it with `socket = "gvisor"`.
- `podman system service` given a socket path deletes the socket systemd opened.
- Without `memory_swap`, Podman lets the job use as much swap as its memory cap
  again.
- The network needs `--disable-dns`, since the firewall blocks its gateway.
- A port published from a Podman bridge skips ufw, as [the host
  firewall](/components/host-firewall.md) records, so the whole LAN can reach
  the sandbox's SSH port. Login is by key only.
- The spike passes the SSH host key as a Nomad variable, which puts it in the
  jobspec. A real job reads it from Vault.

### Where it could run

From `results-nodes.txt`, read on 2026-12-16:

| Node | Kernel | Podman | Memory available | Fit |
|---|---|---|---|---|
| `ubuntu`, a Raspberry Pi 4B | 6.8 | 4.9.3 | 2697 MB | best candidate |
| `radxa-dragon-q6a` | 7.0 | 4.9.3 | 3811 MB | works only by shrinking Hermes |
| `firebat` | 6.8, amd64 | 4.9.3 | 12847 MB | no: it holds Vault and every server |
| `jetson-orin-nano` | 5.15 | 3.4.4 | 3174 MB | Podman too far from the one tested |
| `orangepi4a` | 5.15, 39-bit addresses | 3.4.4 | 1931 MB | same, and gVisor on 39-bit arm64 is untested |

`ubuntu`'s containers have limits that add up to about 2.0 GiB of the 3.2 GiB
Nomad can hand out. The nightly Postgres backup needs 768 MB of the rest, so a 1
GB sandbox would keep it from starting. Prometheus used 192 MB of its 1 GB, so
there is room to cut.

Hermes used 489 MB of its 2048 MB cap at the time of reading. Opening one page
added about 640 MB to Hermes's container in this spike, so the browser is the
larger thing to move.

## Conclusion

The shell can move, and the browser has to move with it. Before building it for
real, run this job on `ubuntu` with Chromium in the image: a Raspberry Pi 4B is
much slower than the test machine, and a page that peaks at 847 MiB leaves
little of a 1 GB cap. If that holds:

1. Take `browser` out of Hermes's `platform_toolsets` and give the sandbox image
   a browser CLI the shell can call. The `blog-scraper` and `medium-reader`
   skills and `SOUL.md` name `browser_exec` and need rewriting.
2. Run the job with sync-back off, the keepalive file, swap off and `pids_limit`
   at 4096. Load the firewall table at boot and have the job refuse to start
   without it. Trim Prometheus first.
3. Change `save-to-openviking` so notes no longer pass through a file.
   `viking_write` already takes text, but its description sends documents to
   `viking_add_resource`, so check that notes saved that way are found by
   search.

gVisor is a choice, not a need. The network block and the missing tokens do most
of the protecting and work with crun too. gVisor adds a second kernel between
the model's commands and the node, at the price of losing the whole sandbox when
a command hits the memory or process limit.

Not tested: gVisor on any lab node, cron scripts and the GitHub MCP server (both
start inside Hermes), and files that survive a sandbox restart.
