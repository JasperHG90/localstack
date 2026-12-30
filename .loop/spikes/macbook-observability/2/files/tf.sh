#!/bin/bash
# tf.sh WORKTREE ROOT plan|apply [resource...]: only these resources of one root.
set -euo pipefail
S=/tmp/claude-1000/s/239563633393/scratchpad; R=$2; M=$3; cd "$1/deployments/$R"; shift 3
set -a; . /home/vscode/workspace/.devcontainer/.env; set +a
eval "$(localstack env)"
export TF_DATA_DIR="$S/tf-$R"
if [ "$M" = plan ]; then
  terraform init -input=false -no-color -backend-config=./vars/backend-config.hcl >"$S/init-$R.log" 2>&1 || { tail "$S/init-$R.log"; exit 1; }
  t=(); for r in "$@"; do t+=("-target=$r"); done
  terraform plan -input=false -no-color -var-file=./vars/prod.tfvars "${t[@]}" -out="$S/$R.tfplan" >"$S/$R.log" 2>&1 || { tail -20 "$S/$R.log"; exit 1; }
  grep -E '^  # |^Plan:|No changes' "$S/$R.log"
else
  terraform apply -input=false -no-color "$S/$R.tfplan" 2>&1 | grep -E 'complete|Error|error'
fi
