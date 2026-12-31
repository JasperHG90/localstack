#!/bin/bash
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'cat > /tmp/deny-spike.py; cd /opt/nomad/hermes/1.1.2/src; PYTHONPATH=$PWD PYTHONDONTWRITEBYTECODE=1 sh -c "for r in allow deny; do .venv/bin/python /tmp/deny-spike.py \$r 2>&1 | tail -6; done"; rm /tmp/deny-spike.py' < /tmp/claude-1000/s/239563633393/scratchpad/deny-spike.py
