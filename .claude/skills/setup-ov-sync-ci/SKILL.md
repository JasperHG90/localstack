---
name: setup-ov-sync-ci
description: Add the openviking-sync workflow to one of the operator's GitHub repositories that onboard-repo already connected to the lab, as a pull request in that repository, then start and watch its first run once the operator merges. Use when the operator says "set up openviking sync CI for <repo>", "add the openviking-sync workflow to <repo>", "open the sync PR in <repo>", or asks to finish onboarding a repo after its Vault role exists.
---

# setup-ov-sync-ci

Adds `.github/workflows/openviking-sync.yaml` to `JasperHG90/<repo>` as a
pull request, so every push to its `main` mirrors its docs into OpenViking.
Run it from this repository. It changes nothing here: the lab side belongs to
the `onboard-repo` skill (`.claude/skills/onboard-repo/SKILL.md`), and this
skill only checks it.

Ask the operator for anything below that they have not said:

- **repo**: the repository name, without the owner.
- **folders**: which folders go to OpenViking. Default: `docs` and `.okf`,
  the ones of the two the repo has.

Below, `<key>` is the Vault role key: `<repo>-openviking-sync` in
lowercase, because Vault lowercases policy names. `JasperHG90/Leo` has
`leo-openviking-sync`. Never push to the target
repo's `main` and never merge the pull request: the operator reviews and
merges it, because the merged workflow gets a Vault token.

## 1. Check the lab side

All four checks must pass. If one fails, stop and run `onboard-repo` for
the repo first.

The caller entry, on GitHub's `main` of this repository, with `ov_sync`:

```sh
git fetch origin &&
  git show origin/main:deployments/infrastructure/variables.tf |
  grep -A7 '^    <key> = {'
```

It shows `repository = "JasperHG90/<repo>"`, `environment = "lab"` and
`ov_sync = true`, `ref = "refs/heads/main"` and
`workflow = "openviking-sync.yaml"`. Below, `<workflow>` is that file name.
If `ref` is not `refs/heads/main`, stop and ask the operator: the workflow
below triggers on `main` and its first run starts there.

The prefix the consumer maps, in the same commit:

```sh
git show origin/main:deployments/applications/services.tf |
  grep '"JasperHG90/<repo>/"'
```

The Vault role, live:

```sh
eval "$(uv run localstack env)" &&
  vault read -format=json auth/jwt-github/role/<key> |
  jq -c .data.bound_claims
```

The repo's `lab` Environment:

```sh
gh api repos/JasperHG90/<repo>/environments --jq '[.environments[].name]'
```

## 2. Pick the folders

```sh
gh api repos/JasperHG90/<repo>/contents --jq '[.[] | select(.type == "dir") | .name]'
```

Use `docs` and `.okf`, whichever exist. If neither exists, ask the operator
which folders to sync.

## 3. Open the pull request

Clone into your session scratchpad, never into this repository:

```sh
gh repo clone JasperHG90/<repo> <scratchpad>/<repo> -- --depth 1 &&
  git -C <scratchpad>/<repo> switch -c openviking-sync
```

If the clone already has `.github/workflows/<workflow>`, show the operator
the file and ask before replacing it.

Take the commit to pin from this repository. The caller check in step 1 read
this same `origin/main`, so the pinned commit holds the caller entry:

```sh
git rev-parse origin/main
```

Write `.github/workflows/<workflow>` in the clone, with `<sha>` that full
commit SHA and `<key>` the role key:

```yaml
name: openviking-sync
on:
  push:
    branches: [main]
    paths: ["docs/**", ".okf/**"]
  workflow_dispatch:

permissions:
  id-token: write
  contents: read

concurrency:
  group: openviking-sync
  cancel-in-progress: false

jobs:
  sync:
    runs-on: ubuntu-latest
    environment: lab
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v4
      - uses: JasperHG90/localstack/.github/actions/lab-auth@<sha>
        with:
          vault-role: <key>
      - uses: JasperHG90/localstack/.github/actions/openviking-sync@<sha>
```

When the folders are not exactly `docs` and `.okf`, list them in `paths`
(`"<folder>/**"` each), and give the last step `with: folders:` with one
folder per line. Keep `cancel-in-progress: false`: two runs racing on the
manifest would lose a write. Never add a `pull_request` or
`pull_request_target` trigger: it would run a fork's code with the job's
token. Pin the full SHA, never a branch or tag.

Commit, push the branch and open the pull request:

```sh
cd <scratchpad>/<repo> &&
  git add .github/workflows/<workflow> &&
  git commit -m "ci: sync docs to OpenViking" &&
  git push -u origin openviking-sync &&
  gh pr create --repo JasperHG90/<repo> --base main --head openviking-sync \
    --title "ci: sync docs to OpenViking" \
    --body "Mirrors <folders> into OpenViking on each push to main, through the lab-auth and openviking-sync actions of JasperHG90/localstack pinned at <sha>. Vault role: <key>."
```

Give the operator the pull request's URL and stop until they say it is
merged.

## 4. Start and watch the first run

The merge commit changes only the workflow, which the `paths` filter skips,
so start the first run by hand. Check the merge first:

```sh
gh pr view openviking-sync --repo JasperHG90/<repo> --json state --jq .state
```

It prints `MERGED`. Then:

```sh
gh workflow run <workflow> --repo JasperHG90/<repo> --ref main
```

A 404 right after the merge means GitHub has not registered the workflow
yet. Run the command again a few seconds later. Then find the run. GitHub
can take a few seconds to list it, so run this until it prints an id:

```sh
gh run list --repo JasperHG90/<repo> --workflow <workflow> \
  --event workflow_dispatch --limit 1 --json databaseId --jq '.[0].databaseId'
```

This is the first dispatch of a new workflow, so the newest dispatched run
is yours. Watch it:

```sh
gh run watch <run-id> --repo JasperHG90/<repo> --exit-status
gh run view <run-id> --repo JasperHG90/<repo> --log | grep -E 'to upload|uploaded'
```

The run ends green and the sync step ends with
`N to upload, 0 to delete, 0 failed`. A large first sync that hits the
five-minute timeout keeps what it uploaded: start it again and it continues.

What a failure means:

- `Vault refused role <key>`: the workflow file name or the ref differs from
  the caller entry.
- `Vault refused identity token`: the caller has no `ov_sync = true`, or its
  apply did not run.
- The run is green but nothing reaches OpenViking: the prefix is missing from
  the consumer's map. Run `onboard-repo` again for the prefix.

Delete the clone in the scratchpad once the run is green.

More on the actions: `docs/how-to/sync-repository-folders-to-the-ov-sync-bucket.md`
and `.github/actions/openviking-sync/action.yml`.
