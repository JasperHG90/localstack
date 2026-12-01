#!/usr/bin/env bash
# Run the ov-sync-consumer tests named in GO_TEST_RUN (names joined by "|")
# and fail unless every one of them ran and passed. `go test -run` alone
# passes when a name matches nothing, which would hide a deleted test.
set -uo pipefail
: "${GO_TEST_RUN:?set GO_TEST_RUN to test names joined by |}"
cd applications/ov-sync-consumer || exit 1
out=$(go test -count=1 -v -run "^(${GO_TEST_RUN})$" ./internal/consumer/ 2>&1)
rc=$?
printf '%s\n' "$out"
[ "$rc" -eq 0 ] || exit 1
IFS='|' read -ra names <<<"$GO_TEST_RUN"
for name in "${names[@]}"; do
    if ! printf '%s\n' "$out" | grep -q "^--- PASS: ${name} "; then
        echo "did not run or did not pass: ${name}" >&2
        exit 1
    fi
done
