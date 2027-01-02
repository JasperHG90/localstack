#!/bin/sh
set -e

# Nomad mounts these world-writable. Left so, the model could swap a file in
# /local for a symlink, and the next restart would mount the host path it names
# into the sandbox. Only the top folders: a restart finds them closed already,
# and root here cannot reach below a closed one.
chmod 0700 /alloc /local /secrets

# A container in the MacBook's VM gets no files from Nomad, so the keys come as variables.
mkdir -p /etc/sandbox
(umask 077; printf %s "$HOST_KEY_B64" | base64 -d > /etc/sandbox/host_key)
printf %s "$AUTHORIZED_KEYS_B64" | base64 -d > /etc/sandbox/authorized_keys
unset HOST_KEY_B64 AUTHORIZED_KEYS_B64

as_agent="setpriv --reuid=10000 --regid=10000 --clear-groups"

# Hermes syncs skills to ~/.hermes. Prompts and scripts name /opt/data/skills.
[ -e /opt/data/skills ] || $as_agent ln -sfn .hermes/skills /opt/data/skills

# Skills and scripts call OpenViking on 127.0.0.1:1934, where Hermes's proxy
# listens. Keep that address working from inside the sandbox.
if [ -n "$OV_PROXY" ]; then
  $as_agent socat TCP-LISTEN:1934,bind=127.0.0.1,fork,reuseaddr "TCP:$OV_PROXY" &
fi

# Scripts read web pages through forage on 127.0.0.1:3672. The timeout is for a VM without
# the firewall rule for it: a script then gets an error in seconds instead of hanging.
if [ -n "$FORAGE_PROXY" ]; then
  $as_agent socat TCP-LISTEN:3672,bind=127.0.0.1,fork,reuseaddr "TCP:$FORAGE_PROXY,connect-timeout=5" &
fi

# Clones go to GitHub. Pushes go to the proxy on the Mac, which holds the token.
if [ -n "$GIT_PUSH_PROXY" ]; then
  git config --system "url.http://$GIT_PUSH_PROXY/.pushInsteadOf" https://github.com/
  # GitHub links commits with this address to the App. The number is its bot account's id.
  git config --system user.name "localstack-hermes[bot]"
  git config --system user.email "369121694+localstack-hermes[bot]@users.noreply.github.com"
fi
exec /usr/sbin/sshd -D -e
