#!/bin/bash
# One harmless SendMessage per agent, same headers and body. Prints state and reply size only.
set -euo pipefail
T=$(VAULT_TOKEN=$(localstack token vault) vault read -address=https://vault.lab.orangecluster.nl -field=token identity/oidc/token/agentgateway-operator)
one() {
  curl -s -m 240 -H "Authorization: Bearer $T" -H 'A2A-Version: 1.0' -H 'Content-Type: application/json' \
   https://agentgateway.lab.orangecluster.nl/a2a/$1 \
   -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"SendMessage\",\"params\":{\"message\":{\"messageId\":\"$(cat /proc/sys/kernel/random/uuid)\",\"contextId\":\"ctx-spike-$RANDOM$RANDOM\",\"role\":\"ROLE_USER\",\"parts\":[{\"text\":\"Connectivity test. Reply with the word ok. Use no tools and start no work.\"}]}}}" \
   | jq -ce --arg a "$1" '{agent:$a, error:.error, state:.result.task.status.state, context:(.result.task.contextId!=null), chars:([.result.task.artifacts[]?.parts[]?.text]|join("")|length)}'
}
one hermes & one cluster-maintainer & one cluster-diagnostician & wait
