#!/usr/bin/env bash
# Which TCP listeners on orangepi4a does ZO_SSRF_ALLOW_LOOPBACK put in reach of
# OpenObserve users who can set an outbound URL (alert destination, remote
# scorer, webhook)? Loopback reaches 127.0.0.1 and 0.0.0.0/* listeners, not
# ones bound to 192.168.2.29 only.
set -euo pipefail
ssh -i "$1" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
  -o LogLevel=ERROR orangepi@192.168.2.29 \
  'sudo -n ss -ltnpH | awk "{print \$4, \$6}" | sed -E "s/users:\(\(\"([^\"]+)\".*/\1/"' |
  sort -u | awk '{ reach = ($1 ~ /^(127\.|0\.0\.0\.0:|\*:|\[::\]:)/) ? "reachable" : "not reachable"; print reach, $0 }'
