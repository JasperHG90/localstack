#!/bin/bash
# Installs one toy skill package from a local path for each harness, project scope only.
set -euo pipefail
W=$(mktemp -d "$(dirname "$0")/apm-spike.XXXX"); cd "$W"
mkdir -p pkg/.apm/skills/toy claude opencode
printf 'name: toy\nversion: 0.1.0\ndescription: toy\n' > pkg/apm.yml
printf -- '---\nname: toy\ndescription: toy\n---\nx\n' > pkg/.apm/skills/toy/SKILL.md
echo 'print("hi")' > pkg/.apm/skills/toy/toy.py
for t in claude opencode; do
  printf "name: x\nversion: 0.1.0\ndependencies:\n  apm:\n    - ../pkg\ntargets:\n  - $t\n" > $t/apm.yml
  (cd $t; uvx --from apm-cli==0.39.3 apm install >/dev/null 2>&1; uvx --from apm-cli==0.39.3 apm install --frozen >/dev/null 2>&1)
done
ls claude/.claude/skills/toy/{SKILL.md,toy.py} opencode/.agents/skills/toy/{SKILL.md,toy.py}
