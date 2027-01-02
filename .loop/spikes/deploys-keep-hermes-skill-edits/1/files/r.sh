# Runs Hermes 1.1.2's own sync and curation check on a throwaway home; the live one is not touched.
cd /opt/nomad/hermes/1.1.2/src || exit 1
H=$(mktemp -d); mkdir -p $H/skills/devops/post-mortem $H/skills/devops/demo-clash
printf -- '---\nname: post-mortem\ndescription: x\n---\nours\n' > $H/skills/devops/post-mortem/SKILL.md
HERMES_HOME=$H .venv/bin/python tools/skills_sync.py 2>&1 | tail -2
HERMES_HOME=$H .venv/bin/python tools/skills_sync.py 2>&1 | tail -1
echo "after two syncs: $(tail -1 $H/skills/devops/post-mortem/SKILL.md)"
HERMES_HOME=$H .venv/bin/python - <<'P'
from tools import skill_usage as u
print("curator manages post-mortem:", u.is_curator_managed("post-mortem"), "| in its list:", "post-mortem" in u.list_agent_created_skill_names())
P
case "$H" in /var/folders/*|/tmp/*) rm -r "$H";; esac
