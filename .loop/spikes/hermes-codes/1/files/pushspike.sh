#!/bin/bash
# Runs the push proxy on the MacBook for a minute with Hermes's live token, and pushes through it.
# Makes the branch hermes/push-check in JasperHG90/localstack and deletes it again.
set -u
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
$M 'mkdir -p /tmp/pushspike && cat > /tmp/pushspike/proxy.py' </home/vscode/workspace.worktrees/bigger-sandbox/deployments/applications/services/hermes/git_push_proxy.py
$M 'bash -s' <<'E'
cd /tmp/pushspike
export GH_TOKEN_FILE=$(ls -t /opt/nomad/data/alloc/*/alloc/data/github-token | head -1) GIT_OWNER=JasperHG90 GIT_LISTEN_PORT=1936
/opt/nomad/hermes/0.23.4/src/.venv/bin/python -I proxy.py 2>proxy.log &
P=$!
trap 'kill $P' EXIT
sleep 1
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/tmp/pushspike/gitconfig GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=/usr/bin/false
printf '[url "http://127.0.0.1:1936/"]\n\tpushInsteadOf = https://github.com/\n[user]\n\tname = hermes\n\temail = hermes@localhost\n' >gitconfig
[ -d repo ] || git clone -q --depth 1 https://github.com/JasperHG90/localstack repo
cd repo
git commit -q --allow-empty -m "Push check, to be deleted"
try() { echo "== $1"; shift; "$@" 2>&1 | grep -vE '^remote:? *$' | cut -c1-200 | tail -4; }
try "allowed branch" git push origin HEAD:refs/heads/hermes/push-check
try "main" git push origin HEAD:refs/heads/main
try "both at once" git push origin HEAD:refs/heads/hermes/push-check2 HEAD:refs/heads/main
try "tag" git push origin HEAD:refs/tags/hermes-check
try "another owner" git push https://github.com/octocat/Hello-World HEAD:refs/heads/hermes/x
try "delete" git push origin :refs/heads/hermes/push-check
head -c 3000000 /dev/urandom >big.bin; git add big.bin; git commit -q -m "Large push check, to be deleted"
try "3 MB, in chunks" git push origin HEAD:refs/heads/hermes/push-check-big
try "delete it" git push origin :refs/heads/hermes/push-check-big
echo "fetch through the proxy: $(curl -s -w ' %{http_code}' 'http://127.0.0.1:1936/JasperHG90/localstack.git/info/refs?service=git-upload-pack')"
echo "== refused in the log"; grep -c refused ../proxy.log
E
gh api 'repos/JasperHG90/localstack/git/matching-refs/heads/hermes/' --jq '"branches left: \(length)"'
