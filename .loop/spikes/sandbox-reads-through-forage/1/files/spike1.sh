set -e
ssh -i /home/vscode/workspace/.ssh/id_rsa localstack@192.168.2.32 /opt/nomad/hermes/1.1.2/src/.venv/bin/python -I - < /tmp/claude-1000/s/423458436875/scratchpad/scrape/spike1.py
