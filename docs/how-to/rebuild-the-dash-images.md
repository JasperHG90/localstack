---
description: Build, push and deploy new dash-backend and dash-frontend images.
stale_after: 2027-01-19
sources:
  - resource: applications/dash/justfile
  - resource: deployments/applications/services.tf
---

# How to rebuild and deploy the dash images

## Introduction

This builds new `dash-backend` and `dash-frontend` images, pushes them, and
deploys them. Each image builds from its own single-directory context
(`applications/dash/backend/` and
`applications/dash/frontend/`), and neither depends
on `cli/`.

## Prerequisites

- Push access to `ghcr.io/jasperhg90`. The recipes log in with
  `GITHUB_USER` and `GITHUB_WRITE_PAT` from your environment.
- Docker, which the recipes use to build `linux/arm64` images.
- A Terraform setup that can run `just apply` in `deployments/applications/`.

## Directions

### Step 1: Bump the image tags

Both tags are read out of `deployments/applications/services.tf`, so bump
them there before rebuilding. They are `dash_backend_version` and
`dash_frontend_version`.

### Step 2: Rebuild the backend image

```
cd applications/dash
just rebuild-backend
```

`rebuild-backend` builds and pushes
`ghcr.io/jasperhg90/dash-backend:<dash_backend_version>`.

### Step 3: Rebuild the frontend image

```
just rebuild-frontend
```

`rebuild-frontend` builds and pushes
`ghcr.io/jasperhg90/dash-frontend:<dash_frontend_version>`.

### Step 4: Deploy the new images

```
cd ../../deployments/applications
just apply
```

`just apply` deploys the new images.

## Additional resources

- [dash](../reference/dash.md)
- [How to add, remove, or reorder a dash tile](change-a-dash-tile.md)
