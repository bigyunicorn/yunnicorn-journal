#!/usr/bin/env python3
"""
Yunnicorn Journal — Daily Pipeline
Reads a day's transcript(s), runs a 3-stage Claude analysis,
sends a styled email, and saves a markdown analysis file.

Usage:
  python3 journal_pipeline.py 2026-04-01          # base date (recommended)
  python3 journal_pipeline.py /path/to/file.txt   # explicit file (legacy)

Multiple recordings for the same date (e.g. 2026-04-01.txt, 2026-04-01-2.txt)
are automatically merged into one transcript before analysis.
"""

import os
import sys
import json
import re
import smtplib
import logging
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import anthropic

# ---------------------------------------------------------------------------
# Config — all overridable via environment variables
# ---------------------------------------------------------------------------

JOURNAL_BASE = Path(os.environ.get("JOURNAL_BASE", os.path.expanduser("~/Journal")))
STATE_DIR    = JOURNAL_BASE / ".state"
ANALYSIS_DIR = JOURNAL_BASE / "analysis"

ANTHROPIC_API_KEY  = os.environ.get("ANTHROPIC_API_KEY", "")
JOURNAL_EMAIL      = os.environ.get("JOURNAL_EMAIL", "")
JOURNAL_FROM_EMAIL = os.environ.get("JOURNAL_FROM_EMAIL", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")
MODEL              = os.environ.get("JOURNAL_MODEL", "claude-sonnet-4-5")

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [pipeline] %(levelname)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Prompts
# 3-stage structure loosely mirrors narrative therapy:
#   Stage 1 → surface facts
#   Stage 2 → story / subtext
#   Stage 3 → one small forward move
# ---------------------------------------------------------------------------

STAGE1_SYSTEM = "You are a warm, honest reflective guide."

STAGE1_USER = """A person has shared a raw voice-to-text journal transcript. Read it as a thoughtful observer.

Respond with exactly three observations — no headers, no bullet points, flowing prose:
1. The main themes in this transcript
2. The emotions most present
3. What this person seems to want or fear

Grounded and specific. 2–3 sentences each. No psychobabble.

Transcript:
{transcript}"""

STAGE2_SYSTEM = "You are a careful writer studying a character in a story."

STAGE2_USER = """Read this journal transcript as if you're a careful writer studying a character in a story.

Respond with four observations — no headers, flowing prose:
1. Who is this person today?
2. What seems to matter most to them right now?
3. What feelings keep appearing between the lines?
4. If this were a scene in a story, what would its atmosphere be?

Be specific to this person. No generic observations.

Transcript:
{transcript}"""

STAGE3_SYSTEM = "You are a reflective guide helping someone find one small, real move for tomorrow."

STAGE3_USER = """This is the most important stage. Help this person identify one small, real move for tomorrow.

Format:
- 2–3 sentences of honest observation about what this person is navigating
- ONE closing line: "Tomorrow, the story leans slightly toward ___."

Make the closing line memorable — something they'll actually carry into their day.

Transcript:
{transcript}

Stage 1 observations:
{stage1}

Stage 2 observations:
{stage2}"""


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------

def load_state(date_str: str) -> dict:
    path = STATE_DIR / f"{date_str}.json"
    if path.exists():
        try:
            return json.loads(path.read_text())
        except Exception:
            return {}
    return {}


def save_state(date_str: str, state: dict):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    (STATE_DIR / f"{date_str}.json").write_text(json.dumps(state, indent=2))


# ---------------------------------------------------------------------------
# Claude
# ---------------------------------------------------------------------------

def call_claude(system: str, user: str) -> str:
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    message = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return message.content[0].text.strip()


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------

def extract_closing_line(stage3_text: str) -> str:
    """Extract the 'Tomorrow, the story leans...' line from Stage 3."""
    for line in stage3_text.split("\n"):
        if "Tomorrow" in line and "story" in line:
            return line.strip()
    lines = [l.strip() for l in stage3_text.split("\n") if l.strip()]
    return lines[-1] if lines else stage3_text


def send_gmail(date_str: str, stage1: str, stage2: str, stage3: str):
    subject = f"Your journal reflection — {date_str}"

    def paragraphs(text, exclude_keyword=None):
        return "".join(
            f"<p>{line}</p>"
            for line in text.split("\n")
            if line.strip() and (exclude_keyword is None or exclude_keyword not in line)
        )

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {{ font-family: Georgia, serif; max-width: 640px; margin: 40px auto; color: #2c2c2c; line-height: 1.7; }}
  h1 {{ font-size: 18px; color: #555; font-weight: normal; border-bottom: 1px solid #e0e0e0; padding-bottom: 10px; }}
  h2 {{ font-size: 14px; color: #888; text-transform: uppercase; letter-spacing: 0.1em; margin-top: 36px; margin-bottom: 4px; }}
  .questions {{ font-size: 12px; color: #aaa; font-style: italic; margin-bottom: 12px; }}
  p {{ margin: 0 0 16px 0; }}
  .closing {{ font-style: italic; font-size: 17px; color: #1a1a1a; border-left: 3px solid #c0a080; padding-left: 16px; margin-top: 24px; }}
  .footer {{ margin-top: 48px; font-size: 12px; color: #aaa; }}
</style>
</head>
<body>
  <h1>Journal Reflection — {date_str}</h1>

  <h2>Stage 1 — Surface Reading</h2>
  <div class="questions">What are the main themes? What emotions are most present? What does this person seem to want or fear?</div>
  {paragraphs(stage1)}

  <h2>Stage 2 — Beneath the Lines</h2>
  <div class="questions">Who is this person today? What seems to matter most right now? What feelings keep appearing between the lines? If this were a scene in a story, what would its atmosphere be?</div>
  {paragraphs(stage2)}

  <h2>Stage 3 — One Degree Tomorrow</h2>
  <div class="questions">What is one small, real move for tomorrow?</div>
  {paragraphs(stage3, exclude_keyword="Tomorrow")}
  <div class="closing">{extract_closing_line(stage3)}</div>

  <div class="footer">Generated by Yunnicorn Journal.</div>
</body>
</html>"""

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


# ---------------------------------------------------------------------------
# Analysis file
# ---------------------------------------------------------------------------

def save_analysis(date_str: str, stage1: str, stage2: str, stage3: str):
    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    path = ANALYSIS_DIR / f"{date_str}-analysis.md"
    path.write_text(f"""# Journal Analysis — {date_str}

## Stage 1 — Surface Reading
*What are the main themes? What emotions are most present? What does this person seem to want or fear?*

{stage1}

## Stage 2 — Beneath the Lines
*Who is this person today? What seems to matter most? What feelings keep appearing between the lines? If this were a scene in a story, what would its atmosphere be?*

{stage2}

## Stage 3 — One Degree Tomorrow
*What is one small, real move for tomorrow?*

{stage3}
""")
    log.info(f"Analysis saved: {path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) < 2:
        print("Usage: journal_pipeline.py <YYYY-MM-DD>  (or a file path)")
        sys.exit(1)

    arg = sys.argv[1]

    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", arg):
        # Recommended: base date — find and merge all matching files
        date_str    = arg
        entries_dir = JOURNAL_BASE / "entries"
        entry_files = sorted(entries_dir.glob(f"{date_str}*.txt")) + \
                      sorted(entries_dir.glob(f"{date_str}*.md"))
        if not entry_files:
            log.error(f"No entry files found for date: {date_str}")
            sys.exit(1)
        parts = [f.read_text().strip() for f in entry_files if f.read_text().strip()]
        transcript = "\n\n".join(parts)
        if len(entry_files) > 1:
            log.info(f"Merged {len(entry_files)} entries for {date_str}: {[f.name for f in entry_files]}")

    else:
        # Legacy: explicit file path
        transcript_path = Path(arg)
        if not transcript_path.exists():
            log.error(f"File not found: {transcript_path}")
            sys.exit(1)
        m = re.search(r"(\d{4}-\d{2}-\d{2})", transcript_path.stem)
        if not m:
            log.error(f"Filename must contain YYYY-MM-DD: {transcript_path.name}")
            sys.exit(1)
        date_str   = m.group(1)
        transcript = transcript_path.read_text().strip()

    log.info(f"Processing: {date_str}")

    if not transcript:
        log.error("Transcript is empty.")
        sys.exit(1)

    state = load_state(date_str)

    # Stage 1
    if "stage1" not in state:
        log.info("Running Stage 1...")
        state["stage1"] = call_claude(STAGE1_SYSTEM, STAGE1_USER.format(transcript=transcript))
        save_state(date_str, state)
        log.info("Stage 1 complete.")
    else:
        log.info("Stage 1 (cached).")

    # Stage 2
    if "stage2" not in state:
        log.info("Running Stage 2...")
        state["stage2"] = call_claude(STAGE2_SYSTEM, STAGE2_USER.format(transcript=transcript))
        save_state(date_str, state)
        log.info("Stage 2 complete.")
    else:
        log.info("Stage 2 (cached).")

    # Stage 3
    if "stage3" not in state:
        log.info("Running Stage 3...")
        state["stage3"] = call_claude(
            STAGE3_SYSTEM,
            STAGE3_USER.format(transcript=transcript, stage1=state["stage1"], stage2=state["stage2"])
        )
        save_state(date_str, state)
        log.info("Stage 3 complete.")
    else:
        log.info("Stage 3 (cached).")

    stage1, stage2, stage3 = state["stage1"], state["stage2"], state["stage3"]

    if state.get("delivered"):
        log.info("Already delivered today — skipping email.")
    else:
        if JOURNAL_EMAIL and JOURNAL_FROM_EMAIL and GMAIL_APP_PASSWORD:
            send_gmail(date_str, stage1, stage2, stage3)
        else:
            log.warning("Email env vars not set — skipping email. Set JOURNAL_EMAIL, JOURNAL_FROM_EMAIL, GMAIL_APP_PASSWORD.")

        save_analysis(date_str, stage1, stage2, stage3)
        state["delivered"] = True
        save_state(date_str, state)

    log.info(f"Pipeline complete for {date_str}.")


if __name__ == "__main__":
    main()
