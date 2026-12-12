#!/usr/bin/env bash
# R1: does OpenObserve on 5080 answer the edge's request shape (Host openobserve.lab)
# the way a browser needs, from firebat, the node HAProxy runs on?
set -euo pipefail
KEY=/home/vscode/workspace/.ssh/id_rsa
ssh -i "$KEY" -o BatchMode=yes firebat@192.168.2.30 bash -s <<'REMOTE'
set -euo pipefail
H='Host: openobserve.lab.orangecluster.nl'
echo "== GET / on 5080"
curl -s -o /dev/null -D - -H "$H" http://192.168.2.29:5080/ | grep -i '^\(HTTP\|location\)'
curl -s -o /dev/null -D - -H "$H" http://192.168.2.29:5080/ | grep -iq '^location: /web/'

echo "== GET /web/ on 5080 (follow)"
code=$(curl -sL -o /tmp/oo_web.html -w '%{http_code}' -H "$H" http://192.168.2.29:5080/web/)
echo "$code"; grep -o '<title>[^<]*</title>' /tmp/oo_web.html
grep -qi 'openobserve' /tmp/oo_web.html
echo "== GET /config/dex_login on 5080"
body=$(curl -s -H "$H" http://192.168.2.29:5080/config/dex_login)
echo "$body" | sed -E 's/(state|nonce|code_challenge)=[^&"]*/\1=X/g'
echo "$body" | grep -q 'https://dex.lab.orangecluster.nl/dex/auth'
echo "$body" | grep -q 'redirect_uri=https%3A%2F%2Fopenobserve.lab.orangecluster.nl%2Fconfig%2Fredirect\|redirect_uri=https://openobserve.lab.orangecluster.nl/config/redirect'
url=$(echo "$body" | grep -o 'https://dex[^"]*' | head -1 | sed 's/ /%20/g')
echo "== Dex /dex/auth"
loc=$(curl -s -o /dev/null -w '%{redirect_url}' "$url")
echo "$loc" | sed -E 's/\?.*//'
loc2=$(curl -s -o /dev/null -w '%{redirect_url}' "$(case $loc in http*) echo "$loc";; *) echo "https://dex.lab.orangecluster.nl$loc";; esac)")
echo "$loc2" | sed -E 's/\?.*//'
echo "$loc2" | grep -q '^https://vault.lab.orangecluster.nl/ui/vault/identity/oidc/provider/lab/authorize'
echo "== the proxy on 4183 for contrast"
curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' -H "$H" http://192.168.2.29:4183/ | sed -E 's/\?.*//'
echo OK
REMOTE
