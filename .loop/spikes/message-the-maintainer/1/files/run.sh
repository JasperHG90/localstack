#!/bin/sh
# Which token agentgateway shows the agent, per caller. A header stands in for the Vault token's name.
d=$(cd "$(dirname "$0")" && pwd); n=anycaller-$$
docker run -d --rm --name $n -e T_HERMES=tok-hermes -e T_OPERATOR=tok-operator -e T_AGENT=tok-agent -v "$d/config.yaml:/c.yaml:ro" cr.agentgateway.dev/agentgateway:v1.8.1 -f /c.yaml >/dev/null
trap 'docker stop -t 1 $n >/dev/null' EXIT
docker run --rm --network container:$n -v "$d/peer.py:/p.py:ro" python:3.13-alpine python /p.py
