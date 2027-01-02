set -e
L=/opt/nomad/lima-2.3.2/bin/limactl
M="ssh -i /home/vscode/workspace/.ssh/id_rsa localstack@192.168.2.32"
echo "cache switched off in a copy of the image's settings:"
$M "$L shell sandbox docker exec -i \$($L shell sandbox docker ps -qf name=forage </dev/null) python -" < /tmp/claude-1000/s/423458436875/scratchpad/scrape/spike3a.py
echo "a cookie between two reads in the browser:"
$M /opt/nomad/hermes/1.1.2/src/.venv/bin/python -I - < /tmp/claude-1000/s/423458436875/scratchpad/scrape/spike3b.py
