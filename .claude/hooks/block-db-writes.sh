#!/usr/bin/env bash
# PreToolUse guard: refuse Bash commands that write to the database.
#
# .env points DATABASE_URL at production Render Postgres, so `seed.load` and
# `scrapers.ingest` write to live data from an ordinary dev shell. That has
# happened once already (9 demo listings + 279 fake price-history rows).
# Exit 2 blocks the call and shows this message to Claude.
set -euo pipefail

CMD=$(python3 -c '
import json, sys
try:
    print(json.load(sys.stdin).get("tool_input", {}).get("command", ""))
except Exception:
    print("")
' 2>/dev/null || true)

[ -n "$CMD" ] || exit 0

# Anchored on the module-invocation form rather than the bare module name, so
# that reading, grepping or importing these modules stays allowed and only
# actually running them is refused. A bare-substring match blocked innocent
# commands like `grep -rn "<module>" scrapers/`.
if printf '%s' "$CMD" | grep -qE '(^|[;&|[:space:]])([^[:space:]]*python3?|uv[[:space:]]+run[[:space:]]+python3?)([[:space:]]+-[A-Za-z]+)*[[:space:]]+-m[[:space:]]+(seed\.load|scrapers\.ingest|scripts\.reset_db)'; then
  echo "BLOCKED: '$CMD' writes to the database, and .env points DATABASE_URL at production Render Postgres." >&2
  echo "If you need to verify a scraper, dry-run its fetch_all() and count the rows instead of ingesting." >&2
  echo "If this really is intended, the human must run it themselves." >&2
  exit 2
fi
exit 0
