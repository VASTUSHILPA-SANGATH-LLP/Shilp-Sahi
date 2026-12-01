import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from ..config import DB_PATH, ensure_dirs


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS pdf_tables;

CREATE TABLE IF NOT EXISTS ingest_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    pdf_path TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    page_count INTEGER NOT NULL,
    clause_count INTEGER NOT NULL,
    table_region_count INTEGER NOT NULL DEFAULT 0,
    figure_region_count INTEGER NOT NULL DEFAULT 0,
    clauses_with_visual_count INTEGER NOT NULL DEFAULT 0,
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
    page_width REAL NOT NULL DEFAULT 595.0,
    page_height REAL NOT NULL DEFAULT 842.0,
    volume TEXT,
    part TEXT,
    section TEXT,
    text TEXT NOT NULL,
    char_count INTEGER NOT NULL,
    has_images INTEGER NOT NULL DEFAULT 0,
    has_tables INTEGER NOT NULL DEFAULT 0,
    has_figures INTEGER NOT NULL DEFAULT 0,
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
    section_path TEXT NOT NULL DEFAULT '',
    bbox_json TEXT NOT NULL DEFAULT '[]',
    has_table INTEGER NOT NULL DEFAULT 0,
    has_figure INTEGER NOT NULL DEFAULT 0,
    parse_notes TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_clauses_no ON clauses(clause_no);
CREATE INDEX IF NOT EXISTS idx_clauses_page ON clauses(page_num);
CREATE INDEX IF NOT EXISTS idx_clauses_part ON clauses(part, section);
CREATE INDEX IF NOT EXISTS idx_clauses_visual ON clauses(has_table, has_figure);

CREATE VIRTUAL TABLE IF NOT EXISTS clauses_fts USING fts5(
    clause_no,
    heading,
    text,
    section_path,
    content='clauses',
    content_rowid='id'
);

CREATE TABLE IF NOT EXISTS page_regions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_num INTEGER NOT NULL,
    page_width REAL NOT NULL DEFAULT 595.0,
    page_height REAL NOT NULL DEFAULT 842.0,
    region_type TEXT NOT NULL CHECK (region_type IN ('table', 'figure')),
    bbox_json TEXT NOT NULL,
    caption TEXT NOT NULL DEFAULT '',
    clause_no TEXT NOT NULL DEFAULT '',
    clause_id INTEGER
);

CREATE INDEX IF NOT EXISTS idx_regions_page ON page_regions(page_num);
CREATE INDEX IF NOT EXISTS idx_regions_clause ON page_regions(clause_no);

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

CREATE TABLE IF NOT EXISTS guideline_packs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    code_reference TEXT NOT NULL,
    is_default INTEGER NOT NULL DEFAULT 0,
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS check_findings (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    issue_code TEXT,
    rule_id TEXT NOT NULL,
    pack_name TEXT NOT NULL,
    rule_code TEXT NOT NULL,
    rule_title TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL,
    measured_value REAL,
    required_text TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    page_number INTEGER NOT NULL DEFAULT 1,
    bbox_json TEXT,
    location_label TEXT,
    remediation_note TEXT NOT NULL DEFAULT '',
    reviewer_signoff_note TEXT,
    FOREIGN KEY (run_id) REFERENCES check_runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_check_findings_run ON check_findings(run_id);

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
    """Initialize SQLite schema and recreate ingest tables if upgrading from older column set."""
    with db_session(db_path) as conn:
        meta_cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(ingest_meta)").fetchall()
        }
        clause_cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(clauses)").fetchall()
        }
        if (meta_cols and "table_region_count" not in meta_cols) or (
            clause_cols and "parse_notes" not in clause_cols
        ):
            conn.executescript(
                """
                DROP TABLE IF EXISTS ingest_meta;
                DROP TABLE IF EXISTS pages;
                DROP TABLE IF EXISTS clauses;
                DROP TABLE IF EXISTS clauses_fts;
                DROP TABLE IF EXISTS page_regions;
                DROP TABLE IF EXISTS sections;
                """
            )
        conn.executescript(SCHEMA_SQL)

        # Additive migrations for existing rules and check_runs tables
        rule_cols = {r["name"] for r in conn.execute("PRAGMA table_info(rules)").fetchall()}
        rule_migrations = [
            ("pack_id", "TEXT NOT NULL DEFAULT 'national_nbc_2026'"),
            ("rule_code", "TEXT NOT NULL DEFAULT ''"),
            ("source_type", "TEXT NOT NULL DEFAULT 'nbc_clause'"),
            ("clause_id", "TEXT"),
            ("source_page", "INTEGER"),
            ("occupancy_filter", "TEXT NOT NULL DEFAULT 'ALL'"),
            ("min_height_m", "REAL"),
            ("max_height_m", "REAL"),
            ("threshold_min", "REAL"),
            ("threshold_max", "REAL"),
            ("visual_table_required", "INTEGER NOT NULL DEFAULT 0"),
            ("remediation_note", "TEXT NOT NULL DEFAULT ''"),
        ]
        for col_name, col_def in rule_migrations:
            if col_name not in rule_cols:
                conn.execute(f"ALTER TABLE rules ADD COLUMN {col_name} {col_def}")

        run_cols = {r["name"] for r in conn.execute("PRAGMA table_info(check_runs)").fetchall()}
        run_migrations = [
            ("sheet_title", "TEXT"),
            ("drawing_no", "TEXT"),
            ("selected_packs_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("pdf_filename", "TEXT"),
            ("dwg_filename", "TEXT"),
            ("working_pdf_path", "TEXT NOT NULL DEFAULT ''"),
            ("extracted_params_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("summary_counts_json", "TEXT NOT NULL DEFAULT '{}'"),
        ]
        for col_name, col_def in run_migrations:
            if col_name not in run_cols:
                conn.execute(f"ALTER TABLE check_runs ADD COLUMN {col_name} {col_def}")

        cf_cols = {r["name"] for r in conn.execute("PRAGMA table_info(check_findings)").fetchall()}
        cf_migrations = [
            ("missing_reason", "TEXT"),
            ("clause_id", "TEXT"),
            ("source_page", "INTEGER"),
        ]
        for col_name, col_def in cf_migrations:
            if col_name not in cf_cols:
                conn.execute(f"ALTER TABLE check_findings ADD COLUMN {col_name} {col_def}")

        # Seed default guideline packs idempotently
        default_packs = [
            (
                "national_nbc_2026",
                "National - NBC 2026 (SP 7)",
                "National",
                "SP 7 : 2026",
                1,
                "National Building Code of India 2026 baseline provisions (selected by default).",
            ),
            (
                "state_gujarat_cgdcr",
                "Gujarat - CGDCR",
                "Gujarat",
                "CGDCR 2017 / Amended",
                0,
                "Comprehensive General Development Control Regulations for Gujarat urban authorities.",
            ),
            (
                "state_maharashtra_udcpr",
                "Maharashtra - UDCPR",
                "Maharashtra",
                "UDCPR 2020",
                0,
                "Unified Development Control and Promotion Regulations for Maharashtra.",
            ),
            (
                "state_mp_bvr",
                "Madhya Pradesh - Bhumi Vikas Rules",
                "Madhya Pradesh",
                "MP Bhumi Vikas Rules 2012",
                0,
                "Madhya Pradesh Bhumi Vikas Niyam building height, parapet, and egress standards.",
            ),
            (
                "custom_firm_rules",
                "Custom Firm Rules",
                "Firm",
                "Firm Standard",
                0,
                "Studio-specific QA/QC rules added manually by architects and seniors.",
            ),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO guideline_packs (id, name, jurisdiction, code_reference, is_default, description)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            default_packs,
        )
