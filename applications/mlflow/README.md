# MLflow image files

What each file here is, and the one step this repo cannot do for you.

| File | Role |
|---|---|
| `Dockerfile.mlflow` | The derived image: upstream MLflow plus `mlflow-oidc-auth`, `psycopg2-binary` and `boto3`, with the plugin patched. |
| `oidc-internal-gateway-token.patch` | Lets MLflow's own judge and Detect Issues jobs call `/gateway/` with MLflow's internal token. |
| `requirements.in` | The four top-level pins. Edit this, never `requirements.txt`. |
| `requirements.txt` | The full set, with hashes, compiled from `requirements.in` by `just lock`. |
| `justfile` | Locks, builds, verifies and pushes the image. |

How the service works, and its traps, is in
[the component page](../../.okf/components/mlflow.md).

## You build and push the image

CI does not build this image. Building and pushing it is an operator step,
and it must happen before Terraform deploys a new tag, or the task cannot
pull its image and never starts.

```console
$ just show      # which tags this would act on
$ just lock      # requirements.in to requirements.txt, for Python 3.11 on arm64
$ just build     # upstream image plus the locked set, for arm64
$ just verify    # does MLflow import with the plugin, both drivers and the patch
$ just push      # to ghcr.io, with GITHUB_WRITE_PAT from .devcontainer/.env
$ just release   # build and push
```

Both tags come from `mlflow_base_image` and `mlflow_image` in
`deployments/applications/services.tf`. Change them there, not here.

## Bumping MLflow or the plugin

`just push` pushes the tag `services.tf` names, so set a new tag before you
release, or you overwrite the image that is running:

1. Change `mlflow_base_image` and the matching pin in `requirements.in`.
2. Set a new `mlflow_image` tag, for example `v3.19.0-1`.
3. Run `just lock`, `just release` and `just verify`.
4. Plan and apply the applications root.

The plugin declares which MLflow versions it supports
(`mlflow>=3.16.0,<4` for 11.5.0). `just lock` fails when the two pins
disagree.

A plugin bump can also move the code the patch edits. `just build` then
fails at `patch --dry-run`. Rewrite the patch against the new plugin, or
drop it if the plugin now accepts MLflow's internal gateway token itself.

## Rules for editing this folder

- Install only from `requirements.txt`, with `--require-hashes`.
  `cli/tests/test_mlflow_tracing.py` fails when the Dockerfile drops it.
- Apply the patch in the same `RUN` as the install, dry run first, every
  step joined by `&&`. The same test file checks that too.
- Keep the image arm64. It runs on orangepi4a.
- Never add a start-time `pip install` to the jobspec. A restart would then
  install whatever PyPI serves that day.

## Where it runs

| Part | Defined in |
|---|---|
| Job | `deployments/applications/services/mlflow.hcl`, `nomad_job.mlflow` in `deployments/applications/services.tf` |
| Image tags | `mlflow_base_image` and `mlflow_image` in `nomad_job.mlflow` |
| Internal gateway token | `random_password.mlflow_internal_gateway_token`, `deployments/applications/secrets.tf` |
