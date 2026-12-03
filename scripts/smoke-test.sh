#!/bin/bash
# smoke-test.sh [BASE_URL]: exercise every endpoint of a running app and fail on the first error.
# Default BASE_URL: http://localhost:8000. Exit codes: 0 all passed, 1 a check failed.
set -euo pipefail
base="${1:-http://localhost:8000}"

step() { echo "== $*"; }

step "health"
curl -fsS "$base/health"; echo

step "create an item"
id=$(curl -fsS -X POST "$base/items" -H 'Content-Type: application/json' \
  -d '{"name": "smoke-test", "quantity": 1}' | python3 -c 'import json, sys; print(json.load(sys.stdin)["id"])')
echo "item $id"

step "upload a photo"
tmp=$(mktemp)
echo "smoke test photo" > "$tmp"
curl -fsS -F "file=@$tmp;type=text/plain;filename=smoke.txt" "$base/items/$id/photo"; echo

step "download it"
got=$(curl -fsS "$base/items/$id/photo")
rm -f "$tmp"
[ "$got" = "smoke test photo" ] || { echo "photo mismatch: $got" >&2; exit 1; }

echo "all checks passed"
