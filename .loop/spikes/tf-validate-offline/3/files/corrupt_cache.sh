#!/usr/bin/env bash
# A cache entry whose bytes differ from the lock (a half-written fill from a
# concurrent run): does the networked init with TF_PLUGIN_CACHE_DIR heal it,
# and does the offline -plugin-dir init then pass?
set -euo pipefail
mkdir -p "$HOME/.cache"; W=$(mktemp -d -p "$HOME/.cache"); trap 'rm -rf "$W"' EXIT
mkdir -p "$W/root" "$W/cache"
cat > "$W/root/main.tf" <<'TF'
terraform {
  required_providers {
    null = { source = "hashicorp/null", version = "3.2.4" }
  }
}
TF
TF_PLUGIN_CACHE_DIR=$W/cache terraform -chdir="$W/root" init -backend=false -input=false -no-color >/dev/null
rm -rf "$W/root/.terraform"
bin=$(find "$W/cache" -type f -name 'terraform-provider-null*')
head -c 1000 "$bin" > "$bin.part"; mv "$bin.part" "$bin"; chmod +x "$bin"
if HTTPS_PROXY=http://127.0.0.1:9 terraform -chdir="$W/root" init -backend=false -input=false -no-color -plugin-dir="$W/cache" >/dev/null 2>&1; then
  echo "offline init accepted a truncated cache entry"; exit 1; fi
echo "offline init refused the truncated entry"
rm -rf "$W/root/.terraform"
TF_PLUGIN_CACHE_DIR=$W/cache terraform -chdir="$W/root" init -backend=false -input=false -no-color 2>&1 | tail -3
rm -rf "$W/root/.terraform"
HTTPS_PROXY=http://127.0.0.1:9 terraform -chdir="$W/root" init -backend=false -input=false -no-color -plugin-dir="$W/cache" >/dev/null
echo "after the networked init, offline init passes"
