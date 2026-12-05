# dash

dash is the cluster's landing page. It shows a tile per service, grouped, with
each tile's live status from Nomad and Consul.

It is two images:

- `frontend/`: static `index.html` served by nginx on port 8000.
- `backend/`: a Python app (`dash_app`, a uv project) on port 8001. It reads
  `tiles.json` and asks Nomad and Consul for each tile's status.

How it is built and why is in
[the component page](../../.okf/components/dash.md). What each tile and
status means is in [the dash reference](../../docs/reference/dash.md).

## Work on it

Recipes in this folder's `justfile`:

| Recipe | Does |
|---|---|
| `just show` | print both image tags, without building |
| `just test` | the backend's tests |
| `just rebuild-backend` | build and push the backend image |
| `just rebuild-frontend` | build and push the frontend image |

The tags are `dash_backend_version` and `dash_frontend_version` in
`nomad_job.dash`, `deployments/applications/services.tf`. Bump one there, then
rebuild that image. The steps are in
[How to rebuild and deploy the dash images](../../docs/how-to/rebuild-the-dash-images.md).

## Where it runs

| Part | Defined in |
|---|---|
| Job | `deployments/applications/services/dash.hcl`, `nomad_job.dash` in `deployments/applications/services.tf` |
| Tiles | `deployments/applications/services/dash/tiles.json`, read by Terraform at apply time |
| Nomad and Consul read access | the `dash` section of `deployments/infrastructure/machine_roles.tf` |
