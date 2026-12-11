#!/usr/bin/env bash
# Does OpenObserve at commit 511456cd (the live Enterprise build) let a
# provider's auth point at a secret reference or Vault, instead of a literal
# api_key? Reads the open-source tree at that commit, plus the live config keys.
set -euo pipefail
src=$1
cd "$src"
git rev-parse HEAD
echo "== the only auth field the provider save path reads:"
grep -n 'fn has_api_key' -A6 src/core/src/providers.rs
echo "== auth_config is stored encrypted, plaintext JSON at the service layer:"
grep -n 'plaintext\|encrypt' src/infra/src/table/providers.rs | head -6
echo "== owners of llm_secrets (secret_ref) - providers are not one:"
grep -n 'enum SecretOwnerKind' -A6 src/infra/src/secrets.rs
echo "== any vault setting in OpenObserve's config:"
if grep -rni 'vault' src/config/src/config.rs; then echo "found"; else echo "none"; fi
