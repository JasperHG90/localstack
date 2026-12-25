#!/usr/bin/env bash
# Fill an empty plugin cache with one networked init per root (lock file from
# the primary checkout), then init both roots again from that cache with the
# network cut, and compare installed versions with the lock file's.
set -euo pipefail
primary=/home/vscode/workspace
mkdir -p "$HOME/.cache"; W=$(mktemp -d -p "$HOME/.cache"); trap 'rm -rf "$W"' EXIT; cache=$W/cache; mkdir -p "$cache"
for r in infrastructure applications; do
  mkdir -p "$W/$r"
  (cd "$primary" && git ls-files "deployments/$r" | grep -v /vars/) | while read -r f; do
    rel=${f#deployments/$r/}; mkdir -p "$W/$r/$(dirname "$rel")"; cp "$primary/$f" "$W/$r/$rel"; done
  cp "$primary/deployments/$r/.terraform.lock.hcl" "$W/$r/"
  TF_PLUGIN_CACHE_DIR=$cache terraform -chdir="$W/$r" init -backend=false -input=false -no-color >/dev/null
  rm -rf "$W/$r/.terraform"
  HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 \
    terraform -chdir="$W/$r" init -backend=false -input=false -no-color -plugin-dir="$cache" >/dev/null
  echo "$r: offline init ok"
  locked=$(awk '/^provider/{p=$2} /^  version/{print p, $3}' "$W/$r/.terraform.lock.hcl" | tr -d '"' | sed 's#registry.terraform.io/##' | sort)
  installed=$(cd "$W/$r/.terraform/providers/registry.terraform.io" && ls -d */*/* | awk -F/ '{print $1"/"$2, $3}' | sort)
  diff <(echo "$locked") <(echo "$installed")
  cmp "$primary/deployments/$r/.terraform.lock.hcl" "$W/$r/.terraform.lock.hcl" && echo "$r: lock file unchanged"
  echo "$installed"
done
