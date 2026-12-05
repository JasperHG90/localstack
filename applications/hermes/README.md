# Hermes image

Hermes is the lab's chat agent. This folder builds its image,
`ghcr.io/jasperhg90/hermes`: the upstream `nousresearch/hermes-agent` base
plus `jq`, faster-whisper for voice notes, the OpenViking memory-provider
plugin and the `openviking_tools` wrapper around it.

| Path | What it is |
|---|---|
| `Dockerfile` | the image |
| `openviking_tools/` | the memory-provider wrapper the Dockerfile copies into the image |
| `register-cron.sh` | registers Hermes cron jobs through the chat API; run by hand once the gateway is healthy |

How it is built and why is in
[the component page](../../.okf/components/hermes.md) and
[ADR 0019](../../.okf/decisions/0019-hermes-openviking-plugin-built-into-the-image.md).

## Work on it

Recipes in this folder's `justfile`:

| Recipe | Does |
|---|---|
| `just show` | print the image tag, without building |
| `just rebuild` | build and push the image |

The tag is `hermes_version` in `nomad_job.hermes`,
`deployments/applications/services.tf`. Bump it there, rebuild, then apply the
applications root. The tests for this image are in `cli/tests/` (`test_hermes_*.py`).

## Where it runs

| Part | Defined in |
|---|---|
| Job | `deployments/applications/services/hermes.hcl`, `nomad_job.hermes` in `deployments/applications/services.tf` |
| Persona, skills and OpenViking auth proxy | `SOUL.md`, `skills/` and `ov_auth_proxy.py` in `deployments/applications/services/hermes/`, read by Terraform at apply time |
