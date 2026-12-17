#!/bin/bash
echo "#### main only"; bash "$1/run.sh" "$1" main_only.py 2>&1 | cut -c1-500
echo "#### with guest"; GUEST=guest.yaml bash "$1/run.sh" "$1" with_guest.py 2>&1 | cut -c1-430
echo "#### trap"; GUEST=guest-trap.yaml bash "$1/run.sh" "$1" trap.py 2>&1 | cut -c1-900
