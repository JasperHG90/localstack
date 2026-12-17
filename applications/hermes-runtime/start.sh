#!/bin/sh
set -e

# Nomad mounts these world-writable. Left so, the model could swap a file in
# /local for a symlink, and the next restart would mount the host path it names
# into the sandbox. Only the top folders: a restart finds them closed already,
# and root here cannot reach below a closed one.
chmod 0700 /alloc /local /secrets

as_agent="setpriv --reuid=10000 --regid=10000 --clear-groups"

# Hermes syncs skills to ~/.hermes. Prompts and scripts name /opt/data/skills.
[ -e /opt/data/skills ] || $as_agent ln -sfn .hermes/skills /opt/data/skills

# Skills and scripts call OpenViking on 127.0.0.1:1934, where Hermes's proxy
# listens. Keep that address working from inside the sandbox.
if [ -n "$OV_PROXY" ]; then
  $as_agent socat TCP-LISTEN:1934,bind=127.0.0.1,fork,reuseaddr "TCP:$OV_PROXY" &
fi
exec /usr/sbin/sshd -D -e
