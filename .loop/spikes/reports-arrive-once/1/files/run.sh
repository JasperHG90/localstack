set -e
H=$(mktemp -d /tmp/claude-1000/s/475945622556/scratchpad/spike-once/homeXXXX); chmod 777 $H
(cd cli && uv run --quiet python /tmp/claude-1000/s/475945622556/scratchpad/spike112/render.py $H/config.yaml >/dev/null)
docker build -q -f /tmp/claude-1000/s/475945622556/scratchpad/spike112/Dockerfile -t hermes112-spike:local /tmp/claude-1000/s/475945622556/scratchpad/hermes112
docker run --rm --network none -v $H:/opt/data -v /tmp/claude-1000/s/475945622556/scratchpad/spike-once/check.py:/check.py:ro -e HERMES_HOME=/opt/data -e WEBHOOK_SECRET=invented-secret-of-the-maintainer-0001 -e DIAGNOSIS_WEBHOOK_SECRET=invented-secret-of-the-diagnostician-2 -e TELEGRAM_BOT_TOKEN=123456789:AAinventedinventedinventedinvented12 -e TELEGRAM_HOME_CHANNEL=42 -e PYTHONPATH=/src hermes112-spike:local .venv/bin/python /check.py
