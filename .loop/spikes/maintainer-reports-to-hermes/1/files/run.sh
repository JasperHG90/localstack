#!/bin/sh
# Runs check.py in the lab's Hermes image, offline, with the config beside it.
d=$(cd "$(dirname "$0")" && pwd)
docker run --rm --network none -v "$d/home:/opt/data" -v "$d/check.py:/check.py:ro" -e HERMES_HOME=/opt/data -e WEBHOOK_SECRET=0123456789abcdef0123456789abcdef -e WEBHOOK_ENABLED=true -e TELEGRAM_BOT_TOKEN=1:x -e TELEGRAM_HOME_CHANNEL=42 --entrypoint sh ghcr.io/jasperhg90/hermes:0.23.4-3 -c 'cd /opt/hermes && .venv/bin/python /check.py' 2>&1
