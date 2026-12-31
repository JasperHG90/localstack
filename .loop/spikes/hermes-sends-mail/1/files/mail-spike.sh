#!/bin/bash
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'cat > /tmp/mail-spike.py; cd /opt/nomad/hermes/1.1.2/src; PYTHONPATH=$PWD PYTHONDONTWRITEBYTECODE=1 perl -e "alarm 60; exec @ARGV" .venv/bin/python /tmp/mail-spike.py 2>&1 | tail -20; rm /tmp/mail-spike.py' < /tmp/claude-1000/s/239563633393/scratchpad/mail-spike.py
