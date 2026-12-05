# registry-ui

registry-ui shows what the cluster registry holds, at
`https://registry-ui.lab.orangecluster.nl`: one tab for KitOps ModelKits and
one for container images. It sits behind its own oauth2-proxy.

It is two images:

- `frontend/`: static `index.html` served by nginx on port 8002.
- `backend/`: a Python app (`registry_ui`, a uv project) on port 8003. It reads
  the registry and caches manifest digests in SQLite.

How it is built and why is in
[the component page](../../.okf/components/registry-ui.md). Its routes and
settings are in [the registry-ui reference](../../docs/reference/registry-ui.md).

## Work on it

Recipes in this folder's `justfile`:

| Recipe | Does |
|---|---|
| `just show` | print both image tags, without building |
| `just test` | the backend's tests |
| `just rebuild-backend` | build and push the backend image |
| `just rebuild-frontend` | build and push the frontend image |

The tags are `registry_ui_backend_version` and `registry_ui_frontend_version`
in `nomad_job.registry_ui`, `deployments/applications/services.tf`. Bump one
there, then rebuild that image. The steps are in
[How to rebuild and deploy the registry-ui images](../../docs/how-to/rebuild-the-registry-ui-images.md).

## Where it runs

| Part | Defined in |
|---|---|
| Job | `deployments/applications/services/registry-ui.hcl`, `nomad_job.registry_ui` in `deployments/applications/services.tf` |
| Registry credential | `vault_kv_secret_v2.registry_ui_credentials` in `deployments/applications/secrets.tf` |
| SQLite volume | `nomad_dynamic_host_volume.registry_ui_data` in `deployments/infrastructure/services.tf` |
| Login proxy | `nomad_job.oauth2_proxy_registry_ui` in `deployments/infrastructure/services.tf` |
