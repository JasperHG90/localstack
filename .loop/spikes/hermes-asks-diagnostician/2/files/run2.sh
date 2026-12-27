#!/bin/sh
# Loads the plugin folder given as $1 (a Hermes home with config.yaml) in the lab's Hermes image, offline.
here=$(dirname "$0")
for c in check.py check2.py; do
  docker run --rm --network none -v "$1:/opt/data" -v "$here/$c:/check.py:ro" -e HERMES_HOME=/opt/data --entrypoint sh ghcr.io/jasperhg90/hermes:0.23.4-3 -c 'cd /opt/hermes && .venv/bin/python /check.py' 2>&1 | grep -v -i nous | cut -c1-900
done
