#!/bin/bash
for g in gateway-open.yaml gateway.yaml; do echo "######## $g"; GATEWAY=$g bash "$1/run.sh" "$1" 2>&1 | cut -c1-420; done
