---
name: daily-report
description: >-
  Generate a brief, executive dated PDF work report covering the rolling last 24 hours
  of chat activity and repository changes into daily_reports/Daily_Report_YYYY-MM-DD.pdf,
  using temporary Markdown only and deleting the .md file afterward. Trigger when the user
  says "make my daily report", "daily report", or "/daily-report".
---

# Daily 24-Hour Work Report (Agent Workflow)

When asked to create the daily report:

1. **Determine the 24-hour window:** Read current local date/time (`YYYY-MM-DD`) and check git commits over the last 24 hours (`git log --since="24 hours ago" --stat`) plus your conversation history / `transcript.jsonl` events from the last 24 hours.
2. **Synthesize cleanly (do NOT dump raw noisy chat messages):**
   Follow the format in `docs/DAILY_REPORT_TEMPLATE.md` concisely (aim for 1–2 crisp A4 pages):
   - Header (`Date`, `Project`, `24h Window`, `Commits & Test Status`)
   - Objective of the Period
   - Work Completed (grouped cleanly by theme/milestone)
   - Drawings / Samples Tested (table with findings/observations)
   - Documents & Rules Updated
   - Issues Faced & Fixes Applied
   - Verification & Git Status
   - Open Questions for Seniors & Next Plan
3. **Render to dated PDF and delete temporary Markdown:**
   - Write a temporary `.md` file in `scratch/` (or temp dir) if drafting via Markdown, convert it into `daily_reports/Daily_Report_YYYY-MM-DD.pdf` (using PyMuPDF `fitz.Story` cleanly with styled HTML/A4 margins), and immediately delete the temporary `.md` file so only `.pdf` reports live inside `daily_reports/`.
4. **Report back concisely** with a clickable link to the generated PDF.
