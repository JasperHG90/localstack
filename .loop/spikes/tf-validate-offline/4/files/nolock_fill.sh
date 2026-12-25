#!/usr/bin/env bash
# A fresh worktree has no lock file (deployments/.gitignore drops it). Does a
# networked init with TF_PLUGIN_CACHE_DIR and no lock file still fill the
# cache, so the next lock-less init works with the network cut?
set -euo pipefail
mkdir -p "$HOME/.cache"; W=$(mktemp -d -p "$HOME/.cache"); trap 'rm -rf "$W"' EXIT
mkdir -p "$W/root" "$W/cache"
cat > "$W/root/main.tf" <<'TF'
terraform {
  required_providers {
    null = { source = "hashicorp/null", version = "~> 3.2" }
  }
}
TF
TF_PLUGIN_CACHE_DIR=$W/cache terraform -chdir="$W/root" init -backend=false -input=false -no-color >/dev/null
find "$W/cache" -mindepth 4 -maxdepth 4 | sed "s#$W/##"
rm -rf "$W/root/.terraform" "$W/root/.terraform.lock.hcl"
HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 \
  terraform -chdir="$W/root" init -backend=false -input=false -no-color -plugin-dir="$W/cache" >/dev/null
echo "lock-less offline init passed; it wrote:"
grep -A1 '^provider' "$W/root/.terraform.lock.hcl"
