#!/usr/bin/env bash
# Validate every Terraform root offline (no remote state, no credentials).
# Only initialize a root that has no provider schemas yet; init -backend=false
# pulls providers only. Already-initialized roots validate directly, so we
# never touch the Consul backend.
#
# A fresh root inits with -plugin-dir from a provider directory every checkout
# shares, which never asks the registry and still installs only the versions
# and hashes a lock file pins. Only when that misses does one networked init
# fill the directory, through a private staging directory: whole provider
# directories are renamed in, so a fill cut off or run twice at once never
# leaves a partial entry that a root without a lock file would trust. Entries
# are never replaced, because initialized roots link to them.
set -euo pipefail

roots=(
  deployments/infrastructure
  deployments/applications
)

base=${XDG_CACHE_HOME:-$HOME/.cache}/tf-validate
plugins=$base/plugins
mkdir -p "$plugins"
# Staging left by a run that was killed mid-fill.
find "$base" -maxdepth 1 -name 'fill.*' -mmin +1440 -exec rm -rf {} +

init() {
  terraform -chdir="$1" init -backend=false -input=false -no-color "${@:2}" >/dev/null
}

fill() {
  local stage entry rel
  stage=$(mktemp -d "$base/fill.XXXXXX")
  if ! TF_PLUGIN_CACHE_DIR=$stage init "$1"; then
    rm -rf "$stage"
    return 1
  fi
  for entry in "$stage"/*/*/*/*/*/; do
    [ -d "$entry" ] || continue
    rel=${entry#"$stage"/}
    rel=${rel%/}
    mkdir -p "$plugins/$(dirname "$rel")"
    mv -T "$entry" "$plugins/$rel" 2>/dev/null || true
  done
  rm -rf "$stage" "$1/.terraform"
}

for d in "${roots[@]}"; do
  echo "==> terraform validate ${d}"
  if [ ! -d "${d}/.terraform" ]; then
    if ! init "$d" -plugin-dir="$plugins" 2>/dev/null; then
      rm -rf "${d}/.terraform"
      echo "==> ${d}: init from ${plugins} failed, filling it from the registry"
      # A broken init (a provider download cut off) leaves a partial .terraform
      # that the check above would trust on every later run.
      if ! fill "$d" || ! init "$d" -plugin-dir="$plugins"; then
        rm -rf "${d}/.terraform"
        exit 1
      fi
    fi
  fi
  terraform -chdir="${d}" validate -no-color
done
