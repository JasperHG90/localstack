#!/bin/bash
# Runs inside the sandbox: LAN, node, cloud metadata, then the internet.
for t in "$@"; do timeout 4 bash -c "exec 3<>/dev/tcp/${t%:*}/${t#*:}" 2>/dev/null && echo "OPEN $t" || echo "blocked $t"; done
echo "internet: $(curl -sSo /dev/null -m 10 -w '%{http_code}' https://example.com 2>&1)"
