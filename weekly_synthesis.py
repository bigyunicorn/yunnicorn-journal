#!/usr/bin/env python3
"""
Yunnicorn Journal — Weekly Synthesis
Collects all daily analysis files from the current ISO week,
calls Claude for a 5-section synthesis, sends a styled email,
and saves weekly/YYYY-WXX-synthesis.md.

Designed to run Saturday morning via launchd (see launchd/weekly.plist.template).
Can also be triggered manually: python3 weekly_synthesis.py
"""

import os
import sys
import smtplib
import logging
from datetime import date, timedelta
from pathlib import Path
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import anthropic

# ---------------------------------------------------------------------------
# Config — all overridable via environment variables
# ---------------------------------------------------------------------------

JOURNAL_BASE = Path(os.environ.get("JOURNAL_BASE", os.path.expanduser("~/Journal")))
ANALYSIS_DIR = JOURNAL_BASE / "analysis"
WEEKLY_DIR   = ANALYSIS_DIR / "weekly"

ANTHROPIC_API_KEY  = os.environ.get("ANTHROPIC_API_KEY", "")
JOURNAL_EMAIL      = os.environ.get("JOURNAL_EMAIL", "")
JOURNAL_FROM_EMAIL = os.environ.get("JOURNAL_FROM_EMAIL", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")
MODEL              = os.environ.get("JOURNAL_WEEKLY_MODEL", "claude-opus-4-6")

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [weekly] %(levelname)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

SYNTHESIS_SYSTEM = "You are a thoughtful reflective guide synthesizing a week of journal entries."

SYNTHESIS_USER = """Here are all journal entries from this week, each with its date and analysis.

{entries}

Write a weekly synthesis with exactly these 5 sections (use these exact headers):

## What kept returning
Recurring themes and tensions across the week.

## What seems to help
Patterns of ease, clarity, or forward movement.

## What goes unnamed
What is consistently present but skirted around or left unspoken.

## A strength worth noting
Something they would likely skip past or dismiss.

## This week in one line
A single memorable sentence capturing the week's undercurrent.

Be specific to this person's actual week. No generic observations."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_current_week_range() -> tuple[date, date]:
    """Return (Monday, Saturday) of the current ISO week."""
    today  = date.today()
    monday = today - timedelta(days=today.weekday())
    saturday = monday + timedelta(days=5)
    return monday, saturday


def collect_week_entries(monday: date, saturday: date) -> list[tuple[str, str]]:
    """Return list of (date_str, content) for analysis files in this week."""
    entries = []
    current = monday
    while current <= saturday:
        date_str = current.strftime("%Y-%m-%d")
        path = ANALYSIS_DIR / f"{date_str}-analysis.md"
        if path.exists():
            entries.append((date_str, path.read_text().strip()))
            log.info(f"Found entry: {date_str}")
        current += timedelta(days=1)
    return entries


def call_claude(system: str, user: str) -> str:
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    message = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return message.content[0].text.strip()


def extract_one_liner(synthesis: str) -> str:
    """Extract the 'This week in one line' section content."""
    lines = synthesis.split("\n")
    in_section = False
    for line in lines:
        if "This week in one line" in line:
            in_section = True
            continue
        if in_section:
            stripped = line.strip()
            if stripped.startswith("##"):
                break
            if stripped:
                return stripped
    non_empty = [l.strip() for l in lines if l.strip()]
    return non_empty[-1] if non_empty else synthesis


def synthesis_to_html(synthesis: str, week_label: str) -> str:
    lines = synthesis.split("\n")
    html_parts = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("## "):
            html_parts.append(f"<h2>{stripped[3:]}</h2>")
        else:
            html_parts.append(f"<p>{stripped}</p>")

    body = "\n  ".join(html_parts)
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {{ font-family: Georgia, serif; max-width: 640px; margin: 40px auto; color: #2c2c2c; line-height: 1.7; }}
  h1 {{ font-size: 18px; color: #555; font-weight: normal; border-bottom: 1px solid #e0e0e0; padding-bottom: 10px; }}
  h2 {{ font-size: 14px; color: #888; text-transform: uppercase; letter-spacing: 0.1em; margin-top: 36px; margin-bottom: 8px; }}
  p {{ margin: 0 0 16px 0; }}
  .footer {{ margin-top: 48px; font-size: 12px; color: #aaa; }}
</style>
</head>
<body>
  <h1>Weekly Synthesis — {week_label}</h1>
  {body}
  <div class="footer">Generated by Yunnicorn Journal.</div>
</body>
</html>"""


def send_gmail(week_label: str, synthesis: str):
    subject = f"Your weekly journal synthesis — {week_label}"
    html    = synthesis_to_html(synthesis, week_label)

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = JOURNAL_FROM_EMAIL
    msg["To"]      = JOURNAL_EMAIL
    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.ehlo()
            server.starttls()
            server.login(JOURNAL_FROM_EMAIL, GMAIL_APP_PASSWORD)
            server.sendmail(JOURNAL_FROM_EMAIL, JOURNAL_EMAIL, msg.as_string())
        log.info("Email sent.")
    except Exception as e:
        log.error(f"Email failed: {e}")


def save_synthesis(week_label: str, synthesis: str):
    WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    path = WEEKLY_DIR / f"{week_label}-synthesis.md"
    path.write_text(f"# Weekly Synthesis — {week_label}\n\n{synthesis}\n")
    log.info(f"Synthesis saved: {path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    monday, saturday = get_current_week_range()
    iso_year, iso_week, _ = monday.isocalendar()
    week_label = f"{iso_year}-W{iso_week:02d}"

    log.info(f"Weekly synthesis for {week_label} ({monday} to {saturday})")

    entries = collect_week_entries(monday, saturday)
    if not entries:
        log.info("No journal entries found for this week. Exiting.")
        return

    combined = "\n\n---\n\n".join(
        f"### {date_str}\n\n{content}" for date_str, content in entries
    )

    log.info(f"Synthesizing {len(entries)} entries...")
    synthesis = call_claude(SYNTHESIS_SYSTEM, SYNTHESIS_USER.format(entries=combined))

    if JOURNAL_EMAIL and JOURNAL_FROM_EMAIL and GMAIL_APP_PASSWORD:
        send_gmail(week_label, synthesis)
    else:
        log.warning("Email env vars not set — skipping email.")

    save_synthesis(week_label, synthesis)
    log.info("Weekly synthesis complete.")


if __name__ == "__main__":
    main()
