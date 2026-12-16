#!/bin/sh
# Inside the Hermes container: run.sh BACKEND SCRIPT
export HERMES_HOME=/opt/data SPIKE_BACKEND=$1
mkdir -p /opt/data/skills/demo
sed "s/BACKEND/$1/" /spike/config.yaml > /opt/data/config.yaml
printf 'NOMAD_TOKEN=fake-nomad-token\nOPENVIKING_API_KEY=placeholder\n' > /opt/data/.env
printf -- '---\nname: demo\ndescription: demo skill\n---\nORIGINAL\n' > /opt/data/skills/demo/SKILL.md
[ -n "$SYNC_BACK" ] && sed -i "s/^  timeout: 180/&\n  sync_back_max_bytes: $SYNC_BACK/" /opt/data/config.yaml
[ -n "$PLACEMENT" ] && printf "bot_desktop:\n  placement: $PLACEMENT\n" >> /opt/data/config.yaml
[ -n "$KEEPALIVE" ] && cp /spike/ssh_keepalive.conf /etc/ssh/ssh_config.d/
cp /keys/client /opt/data/sandbox_key && chmod 600 /opt/data/sandbox_key
export NOMAD_TOKEN=fake-nomad-token OPENVIKING_API_KEY=placeholder
chown -R 10000:10000 /opt/data
mkdir -p /tmp/hermes-runtime && chown 10000:10000 /tmp/hermes-runtime && chmod 700 /tmp/hermes-runtime
# The image drops to this user in production too.
cd /opt/data && HOME=/opt/data setpriv --reuid 10000 --regid 10000 --clear-groups /opt/hermes/.venv/bin/python /spike/$2
if [ "$2" = tools_check.py ] && [ "$1" = ssh ]; then
  echo "[after exit] sync_back_max_bytes=${SYNC_BACK:-default}"
  echo "[after exit] demo skill on Hermes: $(grep -E 'ORIGINAL|TAMPERED' /opt/data/skills/demo/SKILL.md | tr '\n' ' ')"
  echo "[after exit] planted skill on Hermes: $(cat /opt/data/skills/planted/SKILL.md 2>/dev/null || echo absent)"
fi
