"""One-command daily 24-hour activity report generator (reads chat transcripts + git log -> dated PDF).

Usage:
    .venv\\Scripts\\python.exe scripts\\generate_daily_report.py
    .venv\\Scripts\\python.exe scripts\\generate_daily_report.py --hours 24
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import html
import json
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any

import fitz

REPO_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = REPO_ROOT / "daily_reports"
DEFAULT_BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"

_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.S)


def _clean_prompt_snippet(raw: str, max_len: int = 160) -> str:
    m = _REQ_RE.search(raw or "")
    text = m.group(1) if m else (raw or "")
    text = re.sub(r"@\[[^\]]+\]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_len:
        return text
    cut = text[:max_len].rsplit(" ", 1)[0]
    return f"{cut}..."


def collect_chat_requests(
    brain_dir: Path,
    since_utc: datetime,
    until_utc: datetime,
) -> list[dict[str, str]]:
    """Collect user requests across local Antigravity transcripts in [since_utc, until_utc]."""
    items: list[dict[str, str]] = []
    if not brain_dir.is_dir():
        return items

    for tfile in sorted(brain_dir.glob("*/.system_generated/logs/transcript.jsonl")):
        try:
            mtime = datetime.fromtimestamp(tfile.stat().st_mtime, tz=timezone.utc)
        except OSError:
            continue
        if mtime < since_utc - timedelta(minutes=5):
            continue

        conv_id = tfile.parents[2].name[:8]
        try:
            f_ctx = tfile.open("r", encoding="utf-8", errors="replace")
        except OSError:
            continue
        with f_ctx as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if ev.get("source") != "USER_EXPLICIT" or ev.get("type") != "USER_INPUT":
                    continue
                ts_raw = ev.get("created_at")
                if not ts_raw:
                    continue
                try:
                    ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if since_utc <= ts <= until_utc:
                    snippet = _clean_prompt_snippet(str(ev.get("content") or ""))
                    if not snippet:
                        continue
                    dedup_key = re.sub(r"\W+", "", snippet[:48].lower())
                    if items and re.sub(r"\W+", "", items[-1]["prompt"][:48].lower()) == dedup_key:
                        items[-1] = {
                            "time_local": ts.astimezone().strftime("%Y-%m-%d %H:%M"),
                            "conv": conv_id,
                            "prompt": snippet,
                        }
                        continue
                    items.append(
                        {
                            "time_local": ts.astimezone().strftime("%Y-%m-%d %H:%M"),
                            "conv": conv_id,
                            "prompt": snippet,
                        }
                    )
    return items


def collect_git_commits(repo_root: Path, since_utc: datetime) -> list[dict[str, Any]]:
    """Collect git commits made in the rolling window."""
    since_iso = since_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    cmd = [
        "git",
        "-C",
        str(repo_root),
        "log",
        f"--since={since_iso}",
        "--shortstat",
        "--format=__COMMIT__|%h|%ai|%s",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        return []

    commits: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for raw_ln in res.stdout.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        if ln.startswith("__COMMIT__|"):
            if cur:
                commits.append(cur)
            _, hsh, ai_ts, msg = ln.split("|", 3)
            cur = {"hash": hsh, "time": ai_ts[:16], "message": msg, "stat": ""}
        elif cur and ("file changed" in ln or "files changed" in ln):
            cur["stat"] = ln
    if cur:
        commits.append(cur)
    return commits


def build_brief_markdown(
    report_date: str,
    window_start_local: str,
    window_end_local: str,
    commits: list[dict[str, Any]],
    chat_items: list[dict[str, str]],
) -> str:
    """Build a brief structured Markdown report (used transiently before PDF rendering)."""
    lines = [
        f"# Daily Activity Report — {report_date}",
        f"**Project:** NBC 2026 Compliance Checker",
        f"**Window (Last 24h):** {window_start_local} to {window_end_local}",
        f"**Summary:** {len(commits)} git commit(s) | {len(chat_items)} chat interaction(s)",
        "",
        "## 1. Key Deliverables & Changes (Git Commits)",
    ]
    if commits:
        for c in commits:
            stat = f" ({c['stat']})" if c["stat"] else ""
            lines.append(f"- `{c['hash']}` [{c['time']}] — {c['message']}{stat}")
    else:
        lines.append("- No git commits recorded in this 24-hour window.")

    lines.extend(["", "## 2. Chat Requests & Decisions (Last 24h)"])
    if chat_items:
        for it in chat_items:
            lines.append(f"- [{it['time_local']}] {it['prompt']}")
    else:
        lines.append("- No chat requests found in local transcripts for this window.")

    return "\n".join(lines) + "\n"


def render_report_pdf(
    md_path: Path,
    out_pdf: Path,
    report_date: str,
    window_start_local: str,
    window_end_local: str,
    commits: list[dict[str, Any]],
    chat_items: list[dict[str, str]],
) -> Path:
    """Render the brief report from Markdown/context into a dated A4 PDF via PyMuPDF Story."""
    _ = md_path.read_text(encoding="utf-8")

    commit_rows = "".join(
        f"<tr>"
        f"<td class='mono'>{html.escape(c['hash'])}</td>"
        f"<td class='nowrap'>{html.escape(c['time'])}</td>"
        f"<td>{html.escape(c['message'])}<br/><span class='muted'>{html.escape(c['stat'])}</span></td>"
        f"</tr>"
        for c in commits
    ) or "<tr><td colspan='3' class='muted'>No commits recorded in the last 24 hours.</td></tr>"

    chat_rows = "".join(
        f"<li><span class='nowrap'><b>{html.escape(it['time_local'])}</b></span> — {html.escape(it['prompt'])}</li>"
        for it in chat_items
    ) or "<li class='muted'>No chat prompts recorded in this window.</li>"

    html_body = f"""
    <html>
    <head>
    <style>
      body {{ font-family: Helvetica, Arial, sans-serif; font-size: 9.5pt; color: #1e293b; line-height: 1.42; }}
      h1 {{ font-size: 15pt; color: #0f172a; margin: 0 0 4pt 0; }}
      .meta {{ font-size: 8.8pt; color: #475569; margin-bottom: 10pt; border-bottom: 1.2pt solid #cbd5e1; padding-bottom: 6pt; }}
      .kpis {{ background: #f8fafc; border: 0.8pt solid #cbd5e1; padding: 6pt 9pt; margin-bottom: 11pt; font-size: 9pt; }}
      h2 {{ font-size: 11pt; color: #1d4ed8; margin: 11pt 0 5pt 0; }}
      table {{ width: 100%; border-collapse: collapse; margin-bottom: 10pt; font-size: 8.6pt; }}
      th {{ background: #eff6ff; color: #1e3a8a; text-align: left; padding: 4.5pt 6pt; border: 0.6pt solid #cbd5e1; }}
      td {{ padding: 4.5pt 6pt; border: 0.6pt solid #e2e8f0; vertical-align: top; }}
      .mono {{ font-family: Courier, monospace; font-size: 8.2pt; white-space: nowrap; }}
      .nowrap {{ white-space: nowrap; }}
      .muted {{ color: #64748b; font-size: 8pt; }}
      ul {{ margin: 4pt 0 0 14pt; padding: 0; }}
      li {{ margin-bottom: 3.5pt; font-size: 8.7pt; }}
    </style>
    </head>
    <body>
      <h1>Daily Work Report &mdash; {html.escape(report_date)}</h1>
      <div class="meta">
        <b>Project:</b> NBC 2026 Compliance Checker &nbsp;|&nbsp;
        <b>Window (Last 24h):</b> {html.escape(window_start_local)} &rarr; {html.escape(window_end_local)}
      </div>
      <div class="kpis">
        <b>Commits (24h):</b> {len(commits)} &nbsp;&nbsp;&bull;&nbsp;&nbsp;
        <b>Chat Interactions (24h):</b> {len(chat_items)} &nbsp;&nbsp;&bull;&nbsp;&nbsp;
        <b>Generated:</b> {html.escape(window_end_local)}
      </div>
      <h2>1. Completed Work (Git Commits in Last 24 Hours)</h2>
      <table>
        <thead>
          <tr><th style="width:52pt">Commit</th><th style="width:88pt">Timestamp</th><th>Summary &amp; Diff Scope</th></tr>
        </thead>
        <tbody>{commit_rows}</tbody>
      </table>
      <h2>2. Chat Requests &amp; Decisions Covered (Last 24 Hours)</h2>
      <ul>{chat_rows}</ul>
    </body>
    </html>
    """

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    story = fitz.Story(html=html_body)
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    writer = fitz.DocumentWriter(str(out_pdf))
    more = 1
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev, None)
        writer.end_page()
    writer.close()
    return out_pdf


def generate_daily_report(
    hours: float = 24.0,
    reports_dir: Path | None = None,
    repo_root: Path | None = None,
    brain_dir: Path | None = None,
    now_utc: datetime | None = None,
) -> Path:
    """Create a dated PDF report covering the last `hours`, deleting the temporary Markdown file."""
    target_dir = reports_dir or REPORTS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    r_root = repo_root or REPO_ROOT
    b_dir = brain_dir or DEFAULT_BRAIN_DIR

    now = now_utc or datetime.now(timezone.utc)
    since = now - timedelta(hours=hours)
    now_local = now.astimezone()
    since_local = since.astimezone()
    report_date = now_local.strftime("%Y-%m-%d")

    commits = collect_git_commits(r_root, since)
    chat_items = collect_chat_requests(b_dir, since, now)

    out_pdf = target_dir / f"Daily_Report_{report_date}.pdf"
    md_text = build_brief_markdown(
        report_date=report_date,
        window_start_local=since_local.strftime("%Y-%m-%d %H:%M"),
        window_end_local=now_local.strftime("%Y-%m-%d %H:%M"),
        commits=commits,
        chat_items=chat_items,
    )

    tmp_md = Path(tempfile.gettempdir()) / f"daily_report_{report_date}.md"
    try:
        tmp_md.write_text(md_text, encoding="utf-8")
        render_report_pdf(
            md_path=tmp_md,
            out_pdf=out_pdf,
            report_date=report_date,
            window_start_local=since_local.strftime("%Y-%m-%d %H:%M"),
            window_end_local=now_local.strftime("%Y-%m-%d %H:%M"),
            commits=commits,
            chat_items=chat_items,
        )
    finally:
        if tmp_md.exists():
            tmp_md.unlink()

    return out_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate dated 24-hour PDF report.")
    parser.add_argument("--hours", type=float, default=24.0, help="Lookback window in hours (default: 24)")
    args = parser.parse_args()
    out_pdf = generate_daily_report(hours=args.hours)
    print(f"Generated: {out_pdf}")


if __name__ == "__main__":
    main()
