#!/usr/bin/env python3
"""
Yunnicorn Journal — Watcher
Scans the entries folder and spawns journal_pipeline.py for any new entry.

Modes:
  --once   Wait SYNC_WAIT seconds, then scan once and exit.
           Used by launchd WatchPaths (fires when iCloud drops a new file).
  --poll   Loop every POLL_INTERVAL seconds (fallback/dev mode).
"""

import os
import sys
import re
import time
import logging
import subprocess
from collections import defaultdict
from pathlib import Path

# ---------------------------------------------------------------------------
# Config — all overridable via environment variables
# ---------------------------------------------------------------------------

JOURNAL_BASE = Path(os.environ.get("JOURNAL_BASE", os.path.expanduser("~/Journal")))
ENTRIES_DIR  = JOURNAL_BASE / "entries"
STATE_DIR    = JOURNAL_BASE / ".state"

SCRIPT_DIR      = Path(__file__).parent.resolve()
PIPELINE_SCRIPT = SCRIPT_DIR / "journal_pipeline.py"

POLL_INTERVAL = int(os.environ.get("JOURNAL_POLL_INTERVAL", "60"))   # seconds
SYNC_WAIT     = int(os.environ.get("JOURNAL_SYNC_WAIT", "180"))      # seconds (iCloud delay)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [watcher] %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# File patterns
# Matches: 2026-04-01.txt, 2026-04-01.md, 2026-04-01-2.txt, etc.
# ---------------------------------------------------------------------------

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}(-\d+)?\.(md|txt)$")
BASE_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------

def is_processed(base_date: str) -> bool:
    """Return True if a state file exists for this base date."""
    return (STATE_DIR / f"{base_date}.json").exists()


def mark_in_flight(base_date: str):
    """Write an empty sentinel state file so duplicate dispatches are skipped."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    path = STATE_DIR / f"{base_date}.json"
    if not path.exists():
        path.write_text("{}")


# ---------------------------------------------------------------------------
# Pipeline dispatch
# ---------------------------------------------------------------------------

def spawn_pipeline(base_date: str):
    log.info(f"Spawning pipeline for: {base_date}")
    env = os.environ.copy()
    proc = subprocess.Popen(
        [sys.executable, str(PIPELINE_SCRIPT), base_date],
        env=env,
        stdout=sys.stdout,
        stderr=sys.stderr,
    )
    log.info(f"Pipeline PID {proc.pid} started for {base_date}")


def scan_and_dispatch() -> bool:
    """
    Scan entries dir, group files by base date (YYYY-MM-DD), and dispatch
    the pipeline for any date that hasn't been processed yet.
    Returns True if anything was dispatched.
    """
    if not ENTRIES_DIR.exists():
        log.warning(f"Entries directory not found: {ENTRIES_DIR}")
        return False

    groups: dict[str, list] = defaultdict(list)
    for entry in sorted(ENTRIES_DIR.glob("*")):
        if not DATE_PATTERN.match(entry.name):
            continue
        m = BASE_DATE_RE.match(entry.stem)
        if not m:
            continue
        groups[m.group(1)].append(entry)

    dispatched = False
    for base_date in sorted(groups):
        if is_processed(base_date):
            continue
        mark_in_flight(base_date)
        spawn_pipeline(base_date)
        dispatched = True

    return dispatched


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--once"

    if mode == "--poll":
        log.info(f"Watcher started in poll mode (every {POLL_INTERVAL}s).")
        log.info(f"Watching: {ENTRIES_DIR}")
        while True:
            try:
                scan_and_dispatch()
            except Exception as e:
                log.error(f"Scan error: {e}")
            time.sleep(POLL_INTERVAL)

    else:  # --once (default, used by launchd WatchPaths)
        log.info(f"Triggered. Waiting {SYNC_WAIT}s for sync before scanning...")
        time.sleep(SYNC_WAIT)
        log.info(f"Scanning: {ENTRIES_DIR}")
        try:
            dispatched = scan_and_dispatch()
            if dispatched:
                log.info("Dispatched new entries. Done.")
            else:
                log.info("No new entries found.")
        except Exception as e:
            log.error(f"Scan error: {e}")


if __name__ == "__main__":
    main()
