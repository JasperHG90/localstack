#!/usr/bin/env bash
# Spike: does a bounded sidecar-lock wait patch apply to OpenViking 0.5.6 in
# the derived image, import cleanly, and make both timeout-0 sidecar lock
# sites (abstract_overview.py:581 write, :852 pending snapshot) wait 30 s?
#
# Builds a throwaway local image FROM ghcr.io/jasperhg90/openviking:v0.5.6-1,
# applies keep-paid-results.patch in the venv's site-packages with
# patch --dry-run then patch, and runs check_patch.py with the image's
# python. Pushes nothing and touches no cluster. Exits 0 only when the patch
# applies and both sites wait 30 s.
set -euo pipefail

S=/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2
BASE=${BASE:-ghcr.io/jasperhg90/openviking:v0.5.6-1}
TAG=ov-keep-paid-spike:local
CTX=$(mktemp -d)
trap 'rm -rf "$CTX"; docker rmi -f "$TAG" >/dev/null 2>&1 || true' EXIT

cp "$S/keep-paid-results.patch" "$S/check_patch.py" "$CTX/"
cat >"$CTX/Dockerfile" <<EOF
FROM $BASE
COPY keep-paid-results.patch check_patch.py /tmp/
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends patch >/dev/null \\
 && cd /app/.venv/lib/python3.13/site-packages \\
 && patch -p1 --dry-run < /tmp/keep-paid-results.patch \\
 && patch -p1 < /tmp/keep-paid-results.patch \\
 && apt-get purge -y -qq patch >/dev/null && rm -rf /var/lib/apt/lists/*
EOF

echo "== patch"; cat "$S/keep-paid-results.patch"
echo "== build"
docker build --platform linux/arm64 --progress=plain -t "$TAG" "$CTX"
echo "== check"
docker run --rm --platform linux/arm64 --entrypoint /app/.venv/bin/python "$TAG" \
  -c 'import sys; print(sys.version)'
docker run --rm --platform linux/arm64 --entrypoint /app/.venv/bin/python "$TAG" /tmp/check_patch.py
