# Hermes

Hermes is the lab's chat agent. It runs natively on the MacBook, and
`bootstrap/roles/macos_hermes` builds it there.

| Path | What it is |
|---|---|
| `openviking_tools/` | the memory-provider wrapper the role copies into Hermes |
| `register-cron.sh` | registers Hermes cron jobs through the chat API; run by hand once the gateway is healthy |
| `Dockerfile`, `justfile` | the last image radxa ran, `0.23.4-3`, kept for going back |

How it is built and why is in
[the component page](../../.okf/components/hermes.md). The tests are in `cli/tests/`
(`test_hermes_*.py`).

## Where it runs

| Part | Defined in |
|---|---|
| Job | `deployments/applications/services/hermes.hcl`, `nomad_job.hermes` in `deployments/applications/services.tf` |
| Persona, skills and OpenViking auth proxy | `SOUL.md`, `skills/` and `ov_auth_proxy.py` in `deployments/applications/services/hermes/`, read by Terraform at apply time |
