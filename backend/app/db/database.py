import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from ..config import DB_PATH, ensure_dirs


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS ingest_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    pdf_path TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    page_count INTEGER NOT NULL,
    clause_count INTEGER NOT NULL,
    table_count INTEGER NOT NULL,
    ingested_at TEXT NOT NULL,
    duration_sec REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS sections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    toc_id INTEGER,
    level INTEGER NOT NULL,
    title TEXT NOT NULL,
    volume TEXT,
    part TEXT,
    section TEXT,
    start_page INTEGER NOT NULL,
    end_page INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS pages (
    page_num INTEGER PRIMARY KEY,
    volume TEXT,
    part TEXT,
    section TEXT,
    text TEXT NOT NULL,
    char_count INTEGER NOT NULL,
    has_images INTEGER NOT NULL DEFAULT 0,
    needs_visual_review INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS clauses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clause_no TEXT NOT NULL,
    heading TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    page_num INTEGER NOT NULL,
    volume TEXT NOT NULL DEFAULT '',
    part TEXT NOT NULL DEFAULT '',
    section TEXT NOT NULL DEFAULT '',
    section_path TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_clauses_no ON clauses(clause_no);
CREATE INDEX IF NOT EXISTS idx_clauses_page ON clauses(page_num);
CREATE INDEX IF NOT EXISTS idx_clauses_part ON clauses(part, section);

CREATE VIRTUAL TABLE IF NOT EXISTS clauses_fts USING fts5(
    clause_no,
    heading,
    text,
    section_path,
    content='clauses',
    content_rowid='id'
);

CREATE TABLE IF NOT EXISTS pdf_tables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_num INTEGER NOT NULL,
    table_index INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    part TEXT NOT NULL DEFAULT '',
    section TEXT NOT NULL DEFAULT '',
    rows_json TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    col_count INTEGER NOT NULL,
    needs_visual_review INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_tables_page ON pdf_tables(page_num);

CREATE TABLE IF NOT EXISTS rules (
    rule_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source_json TEXT NOT NULL,
    applies_if_json TEXT NOT NULL DEFAULT '[]',
    target_json TEXT NOT NULL,
    parameter TEXT NOT NULL,
    operator TEXT NOT NULL,
    threshold_json TEXT,
    unit TEXT,
    severity TEXT NOT NULL DEFAULT 'Major',
    check_type TEXT NOT NULL DEFAULT 'numeric',
    needs_human_review INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    approved_by TEXT,
    approved_at TEXT,
    notes TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rule_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    rule_json TEXT NOT NULL,
    changed_by TEXT NOT NULL DEFAULT 'system',
    changed_at TEXT NOT NULL,
    change_note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS mapping_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    file_type TEXT NOT NULL,
    mapping_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS check_runs (
    run_id TEXT PRIMARY KEY,
    project_name TEXT NOT NULL,
    file_name TEXT NOT NULL,
    file_type TEXT NOT NULL,
    project_attrs_json TEXT NOT NULL,
    facts_json TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    report_path TEXT,
    duration_ms REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_title TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_label TEXT NOT NULL,
    status TEXT NOT NULL,
    severity TEXT NOT NULL,
    found_value TEXT,
    found_unit TEXT,
    required_value TEXT,
    required_unit TEXT,
    source_clause TEXT NOT NULL,
    source_page INTEGER,
    source_part TEXT,
    evidence_file TEXT,
    evidence_location TEXT,
    confidence REAL NOT NULL DEFAULT 1.0,
    message TEXT NOT NULL,
    llm_explanation TEXT,
    review_decision TEXT NOT NULL DEFAULT 'PENDING',
    reviewer_note TEXT NOT NULL DEFAULT '',
    reviewed_by TEXT,
    reviewed_at TEXT,
    FOREIGN KEY (run_id) REFERENCES check_runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_findings_run ON findings(run_id);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    ensure_dirs()
    path = db_path or DB_PATH
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
