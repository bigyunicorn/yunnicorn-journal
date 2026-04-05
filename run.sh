#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# run.sh — Wrapper used by launchd plists.
# Sources .env from the same directory, then runs the given Python script.
#
# Usage (from launchd ProgramArguments):
#   /path/to/run.sh journal_watcher.py --once
#   /path/to/run.sh weekly_synthesis.py
# ---------------------------------------------------------------------------

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/.env"

if [ -f "$ENV_FILE" ]; then
    # Export all variables defined in .env (skip comments and blank lines)
    set -a
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    set +a
else
    echo "[run.sh] WARNING: .env not found at $ENV_FILE — running without env vars." >&2
fi

PYTHON="$(command -v python3 || true)"
if [ -z "$PYTHON" ]; then
    echo "[run.sh] ERROR: python3 not found in PATH." >&2
    exit 1
fi

exec "$PYTHON" "$SCRIPT_DIR/$@"
