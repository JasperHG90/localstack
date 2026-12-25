#!/usr/bin/env bash
# Does init -plugin-dir honor the lock file's version and hash, offline?
set -u
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cd "$W"
export HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9
plat=$(terraform version -json | python3 -c 'import json,sys;print(json.load(sys.stdin)["platform"])')
mk() { mkdir -p "cache/registry.terraform.io/example/fake/$1/$plat"; printf '%s' "$2" > "cache/registry.terraform.io/example/fake/$1/$plat/terraform-provider-fake_v$1"; chmod +x cache/registry.terraform.io/example/fake/$1/$plat/*; }
mkdir root; cat > root/main.tf <<'TF'
terraform {
  required_providers {
    fake = { source = "example/fake", version = ">= 1.0.0" }
  }
}
TF
tfi() { terraform -chdir=root init -backend=false -input=false -no-color -plugin-dir="$W/cache"; }
mk 1.0.0 one
tfi >/dev/null && echo "A: init with only 1.0.0: ok"; grep -A1 'example/fake' root/.terraform.lock.hcl
rm -rf root/.terraform; mk 1.1.0 two
tfi >/dev/null && echo "B: lock pins 1.0.0, cache also has 1.1.0: ok"; ls root/.terraform/providers/registry.terraform.io/example/fake/
rm -rf root/.terraform; rm -rf cache/registry.terraform.io/example/fake/1.0.0
tfi >/dev/null 2>&1; echo "C: pinned 1.0.0 absent from cache, exit $?"
rm -rf root/.terraform; mk 1.0.0 tampered
tfi >/dev/null 2>&1; echo "D: pinned 1.0.0 with other bytes, exit $?"
