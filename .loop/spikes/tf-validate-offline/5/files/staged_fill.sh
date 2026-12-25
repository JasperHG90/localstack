#!/usr/bin/env bash
# Fill a private staging cache with a networked init, then rename each
# complete provider directory into the shared -plugin-dir. Does a lock-less
# root then init offline from the shared dir, and does an init that fails
# mid-fill leave nothing in the shared dir?
set -euo pipefail
mkdir -p "$HOME/.cache"; W=$(mktemp -d -p "$HOME/.cache"); trap 'rm -rf "$W"' EXIT
base=$W/base; plugins=$base/plugins; mkdir -p "$plugins" "$W/root"
cat > "$W/root/main.tf" <<'TF'
terraform {
  required_providers {
    null = { source = "hashicorp/null", version = "~> 3.2" }
  }
}
TF
fill() {
  local stage; stage=$(mktemp -d "$base/fill.XXXXXX")
  if ! TF_PLUGIN_CACHE_DIR=$stage terraform -chdir="$W/root" init -backend=false -input=false -no-color >/dev/null 2>&1; then
    rm -rf "$stage"; return 1; fi
  for p in "$stage"/*/*/*/*/*/; do
    rel=${p#"$stage"/}; rel=${rel%/}
    mkdir -p "$plugins/$(dirname "$rel")"
    mv -T "$p" "$plugins/$rel" 2>/dev/null || true
  done
  rm -rf "$stage" "$W/root/.terraform"
}
# A fill that fails (registry unreachable) leaves the shared dir empty.
HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 fill && { echo "fill passed offline?"; exit 1; }
echo "failed fill: shared entries: $(find "$plugins" -type f | wc -l), staging dirs left: $(ls -d "$base"/fill.* 2>/dev/null | wc -l)"
fill
find "$plugins" -mindepth 5 -maxdepth 5 | sed "s#$W/##"
rm -f "$W/root/.terraform.lock.hcl"
HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 \
  terraform -chdir="$W/root" init -backend=false -input=false -no-color -plugin-dir="$plugins" >/dev/null
echo "lock-less offline init from the shared dir passed"
# A second fill of the same version keeps the existing entry and leaves no staging dir.
fill; echo "second fill: staging dirs left: $(ls -d "$base"/fill.* 2>/dev/null | wc -l)"
