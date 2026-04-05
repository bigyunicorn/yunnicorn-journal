#!/usr/bin/env bash
# =============================================================================
# Yunnicorn Journal — Setup Script
# Run once to install everything. Safe to re-run.
#
# Usage:
#   bash setup.sh
#
# What this does:
#   1. Checks Python 3 and pip
#   2. Installs the anthropic Python package
#   3. Creates your journal folder structure
#   4. Copies scripts to ~/.journal-automation/ (used by launchd)
#   5. Creates .env from .env.example if it doesn't exist yet
#   6. Generates launchd plists from templates and installs them
#   7. Loads the launchd agents
# =============================================================================

set -euo pipefail

# ---- Colors ----
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

info()    { echo -e "${GREEN}[setup]${NC} $*"; }
warn()    { echo -e "${YELLOW}[setup]${NC} $*"; }
error()   { echo -e "${RED}[setup]${NC} $*"; exit 1; }
prompt()  { echo -e "${YELLOW}[setup]${NC} $*"; }

echo ""
echo "======================================"
echo "  Yunnicorn Journal — Setup"
echo "======================================"
echo ""

# ---- 1. Check Python 3 ----
info "Checking Python 3..."
if ! command -v python3 &>/dev/null; then
    error "python3 not found. Install it from https://python.org or via: brew install python3"
fi
PYTHON="$(command -v python3)"
PYTHON_VERSION="$("$PYTHON" --version 2>&1)"
info "Found: $PYTHON_VERSION at $PYTHON"

# ---- 2. Install anthropic package ----
info "Installing anthropic Python package..."
"$PYTHON" -m pip install --quiet --upgrade anthropic
info "anthropic installed."

# ---- 3. Determine install directory ----
INSTALL_DIR="$HOME/.journal-automation"
info "Install directory: $INSTALL_DIR"
mkdir -p "$INSTALL_DIR"

# ---- 4. Copy scripts ----
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
info "Copying scripts from $SCRIPT_DIR to $INSTALL_DIR..."

cp "$SCRIPT_DIR/journal_watcher.py"  "$INSTALL_DIR/"
cp "$SCRIPT_DIR/journal_pipeline.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/weekly_synthesis.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/run.sh"              "$INSTALL_DIR/"
chmod +x "$INSTALL_DIR/run.sh"

info "Scripts copied."

# ---- 5. Create or check .env ----
ENV_FILE="$INSTALL_DIR/.env"
ENV_EXAMPLE="$SCRIPT_DIR/.env.example"

if [ ! -f "$ENV_FILE" ]; then
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    echo ""
    warn "================================================================"
    warn "  ACTION REQUIRED: Fill in your credentials"
    warn "================================================================"
    warn "  Edit this file before continuing:"
    warn "    $ENV_FILE"
    warn ""
    warn "  You need:"
    warn "    ANTHROPIC_API_KEY  — get from https://console.anthropic.com"
    warn "    JOURNAL_BASE       — path to your journal folder"
    warn "    JOURNAL_EMAIL      — where to receive reflections"
    warn "    JOURNAL_FROM_EMAIL — Gmail address to send from"
    warn "    GMAIL_APP_PASSWORD — see https://myaccount.google.com/apppasswords"
    warn "================================================================"
    echo ""
    prompt "Press Enter after you've saved .env to continue, or Ctrl+C to stop and edit now."
    read -r
else
    info ".env already exists — skipping copy. Edit manually if needed: $ENV_FILE"
fi

# ---- 6. Load .env to determine JOURNAL_BASE ----
set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

# Expand ~ in JOURNAL_BASE
JOURNAL_BASE="${JOURNAL_BASE/#\~/$HOME}"
JOURNAL_ENTRIES_DIR="$JOURNAL_BASE/entries"

# ---- 7. Create journal folder structure ----
info "Creating journal folder structure at: $JOURNAL_BASE"
mkdir -p "$JOURNAL_BASE/entries"
mkdir -p "$JOURNAL_BASE/analysis/weekly"
mkdir -p "$JOURNAL_BASE/.state"
info "Folders created."

# ---- 8. Generate and install launchd plists ----
LAUNCH_AGENTS_DIR="$HOME/Library/LaunchAgents"
mkdir -p "$LAUNCH_AGENTS_DIR"

WATCHER_PLIST="$LAUNCH_AGENTS_DIR/com.yunnicorn.journal.watcher.plist"
WEEKLY_PLIST="$LAUNCH_AGENTS_DIR/com.yunnicorn.journal.weekly.plist"
WATCHER_TEMPLATE="$SCRIPT_DIR/launchd/watcher.plist.template"
WEEKLY_TEMPLATE="$SCRIPT_DIR/launchd/weekly.plist.template"

info "Generating launchd plist: $WATCHER_PLIST"
sed \
    -e "s|__INSTALL_DIR__|$INSTALL_DIR|g" \
    -e "s|__JOURNAL_ENTRIES_DIR__|$JOURNAL_ENTRIES_DIR|g" \
    "$WATCHER_TEMPLATE" > "$WATCHER_PLIST"

info "Generating launchd plist: $WEEKLY_PLIST"
sed \
    -e "s|__INSTALL_DIR__|$INSTALL_DIR|g" \
    "$WEEKLY_TEMPLATE" > "$WEEKLY_PLIST"

# ---- 9. Load launchd agents ----
load_agent() {
    local plist="$1"
    local label="$2"

    # Unload first if already loaded (ignore errors)
    launchctl unload "$plist" 2>/dev/null || true

    launchctl load "$plist"
    if launchctl list | grep -q "$label"; then
        info "Loaded: $label"
    else
        warn "Agent may not have loaded correctly. Check: launchctl list | grep yunnicorn"
    fi
}

info "Loading launchd agents..."
load_agent "$WATCHER_PLIST" "com.yunnicorn.journal.watcher"
load_agent "$WEEKLY_PLIST"  "com.yunnicorn.journal.weekly"

# ---- 10. Quick test ----
echo ""
info "Running a quick sanity check..."
TEST_FILE="$JOURNAL_ENTRIES_DIR/$(date +%Y-%m-%d)-test.txt"
echo "Setup test entry. Hello from Yunnicorn Journal." > "$TEST_FILE"

info "Test entry created: $TEST_FILE"
echo ""
warn "The watcher will detect this file and wait ~3 minutes before processing."
warn "Check the log: tail -f /tmp/journal_watcher.log"
warn ""
warn "If you want to run the pipeline immediately (without waiting):"
warn "  python3 $INSTALL_DIR/journal_pipeline.py $(date +%Y-%m-%d)"
echo ""

# ---- Done ----
echo "======================================"
echo -e "${GREEN}  Setup complete!${NC}"
echo "======================================"
echo ""
echo "Key files:"
echo "  Scripts:    $INSTALL_DIR/"
echo "  Config:     $ENV_FILE"
echo "  Journal:    $JOURNAL_BASE/"
echo ""
echo "Logs:"
echo "  tail -f /tmp/journal_watcher.log"
echo "  tail -f /tmp/journal_weekly.log"
echo ""
echo "Manual run:"
echo "  python3 $INSTALL_DIR/journal_pipeline.py YYYY-MM-DD"
echo "  python3 $INSTALL_DIR/weekly_synthesis.py"
echo ""
