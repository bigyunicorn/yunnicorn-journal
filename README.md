# Yunnicorn Journal

I've been journaling for a long time. It's how I make sense of things.

But there's something I kept wondering: when I go back and read what I wrote, I'm still me. I still bring all my own blind spots to it. What would an outside reader see — something that's read everything I've ever said, isn't inside my perspective, and can notice what I keep circling without realising it?

And sometimes, honestly, I just don't have time to write. Sometimes I want to talk.

So I built this. You speak your day. A 3-stage Claude pipeline reads it the way a careful writer reads a character — not to judge, not to fix, just to see. You wake up to a reflection in your inbox.

Built on the [WYED method](https://psyche.co/guides/how-to-write-yourself-every-day). Automated with Claude Code.

---

## The 3-stage pipeline

Directly from the WYED method — surface the facts, read the story, find one small move:

| Stage | What it surfaces |
|---|---|
| **Surface** | Main themes, emotions, what you seem to want or fear |
| **Beneath the lines** | Who are you today? What's the subtext? What's the atmosphere of this scene? |
| **One move** | *"Tomorrow, the story leans slightly toward ___."* |

**Weekly synthesis** runs every Saturday morning — what kept returning across the week, what seems to help, what went unnamed.

### A mirror, not a cheerleader

The AI isn't there to validate. It shows you where you actually are — specifically, without agenda — and asks: *is this what you want?*

---

## How it works

```
📱 iPhone Shortcut → voice recording
  → 📄 Transcript saved to iCloud
  → 👁️  macOS launchd watches your journal folder
  → ⏳  Waits ~3 min for iCloud to sync
  → 🤖  3-stage Claude pipeline
  → 📧  Email in your inbox by morning
```

If you record multiple times in one day, all recordings are automatically merged into one analysis.

---

## Requirements

- macOS (launchd is macOS-only)
- Python 3.9+
- [Anthropic API key](https://console.anthropic.com)
- Gmail + [App Password](https://myaccount.google.com/apppasswords)
- iPhone Shortcuts app
- iCloud Drive, or any local folder you prefer

---

## Setup

```bash
git clone https://github.com/YOUR_USERNAME/yunnicorn-journal.git
cd yunnicorn-journal
bash setup.sh
```

The setup script installs dependencies, creates your folder structure, generates the launchd agents, and walks you through filling in credentials. One run, done.

### Credentials

Setup creates `~/.journal-automation/.env`. Fill in:

```bash
ANTHROPIC_API_KEY=your-key-here
JOURNAL_BASE=~/Journal                  # or your iCloud path (see below)
JOURNAL_EMAIL=you@gmail.com
JOURNAL_FROM_EMAIL=you@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
```

**Using iCloud?** Set `JOURNAL_BASE` to:
```bash
JOURNAL_BASE=/Users/YOUR_USERNAME/Library/Mobile Documents/com~apple~CloudDocs/Journal
```

### iPhone Shortcut

1. Open **Shortcuts** → **+** → new shortcut
2. Add 3 actions:
   - **Dictate Text** → Stop Listening: *After Pause*
   - **Format Date** → format: `yyyy-MM-dd`, variable: Current Date
   - **Save File** → iCloud Drive / Journal / entries / `[Formatted Date].txt` → Ask Where: **OFF**
3. Name it **Journal**. Optional: add to Siri.

---

## Usage

Once set up, just use the Shortcut. Everything else is automatic.

```bash
# Check what's happening
tail -f /tmp/journal_watcher.log
tail -f /tmp/journal_weekly.log

# Run the pipeline manually for a date
python3 ~/.journal-automation/journal_pipeline.py 2026-04-01

# Reprocess a date (clear state first)
rm ~/Journal/.state/2026-04-01.json
python3 ~/.journal-automation/journal_pipeline.py 2026-04-01

# Run weekly synthesis manually
python3 ~/.journal-automation/weekly_synthesis.py
```

---

## Configuration

All options live in `~/.journal-automation/.env`. See `.env.example` for the full list.

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(required)* | Anthropic API key |
| `JOURNAL_BASE` | `~/Journal` | Root folder — entries, analysis, state |
| `JOURNAL_EMAIL` | *(required)* | Where to receive reflections |
| `JOURNAL_FROM_EMAIL` | *(required)* | Gmail to send from |
| `GMAIL_APP_PASSWORD` | *(required)* | Gmail App Password |
| `JOURNAL_MODEL` | `claude-sonnet-4-5` | Model for daily pipeline |
| `JOURNAL_WEEKLY_MODEL` | `claude-opus-4-6` | Model for weekly synthesis |
| `JOURNAL_SYNC_WAIT` | `180` | Seconds to wait after trigger (iCloud delay) |

---

## Folder structure

```
~/Journal/
  entries/          ← Your transcripts (YYYY-MM-DD.txt)
  analysis/         ← Daily reflections in markdown
    weekly/         ← Weekly syntheses in markdown
  .state/           ← Cache — prevents duplicate emails
```

---

## Known limitations

- **macOS only** — launchd doesn't exist on Linux/Windows. Scripts can be run manually or via cron.
- **Gmail only** — edit `send_gmail()` in `journal_pipeline.py` to use another provider.
- **iCloud sync delay** — the 3-minute wait is a workaround. Adjust `JOURNAL_SYNC_WAIT` if needed.
- **No UI** — the interface is your inbox.

---

## Estimated cost

- Daily pipeline (`claude-sonnet-4-5`): ~$0.01–0.03 per entry
- Weekly synthesis (`claude-opus-4-6`): ~$0.05–0.10
- **~$0.50–1.00/month** for consistent daily use

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Watcher not running | `launchctl list \| grep yunnicorn` — if missing, re-run `bash setup.sh` |
| No email received | Check `.env` credentials; check spam folder |
| `ModuleNotFoundError: anthropic` | `pip3 install anthropic` |
| iCloud slow to sync | Normal — increase `JOURNAL_SYNC_WAIT` if needed |
| Want to reprocess a date | Delete `~/Journal/.state/YYYY-MM-DD.json` and rerun |

---

## Background

Since 2019, I've been running a personal reflection system I call Growing Yunnicorn — yearly Vision Docs, semi-annual reviews, reflection frameworks I've refined on myself over time. Yunnicorn Journal is the automation layer for that practice.

Built with Claude Code.

---

## License

MIT
