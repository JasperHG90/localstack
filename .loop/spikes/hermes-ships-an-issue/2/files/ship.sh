set -u
U=https://agentgateway.lab.orangecluster.nl/a2a/hermes
TOKEN=$(VAULT_TOKEN=$(localstack token vault) vault read -address=https://vault.lab.orangecluster.nl -field=token identity/oidc/token/agentgateway-operator) || exit 1
date -u +%T
jq -n --rawfile t "$(dirname "$0")/task.txt" '{jsonrpc:"2.0",id:1,method:"SendMessage",params:{message:{messageId:"ship-spike-1",role:"ROLE_USER",parts:[{text:$t}]}}}' |
  curl -s -m 590 -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d @- $U |
  jq '{error, task: (.result.task | {id, state: .status.state, reply: .artifacts[0].parts[0].text})}'
date -u +%T
git -C /home/vscode/workspace ls-remote origin refs/heads/hermes/ship-spike
