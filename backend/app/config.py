from pathlib import Path
import os

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
DATA_DIR = ROOT_DIR / "data"
LOGS_DIR = ROOT_DIR / "logs"
SAMPLES_DIR = ROOT_DIR / "samples"
DOCS_DIR = ROOT_DIR / "docs"
FRONTEND_DIR = ROOT_DIR / "frontend"
FRONTEND_STATIC_DIR = FRONTEND_DIR / "static"

UPLOADS_DIR = DATA_DIR / "uploads"
REPORTS_DIR = DATA_DIR / "reports"
CACHE_DIR = DATA_DIR / "cache" / "pages"
DB_PATH = DATA_DIR / "nbc_checker.db"
TOC_PATH = DATA_DIR / "toc.json"
LOG_PATH = LOGS_DIR / "app.log"

DEFAULT_PDF_CANDIDATES = [
    ROOT_DIR.parent / "sp7_2026_nbc.pdf",
    ROOT_DIR.parent.parent / "sp7_2026_nbc.pdf",
    DATA_DIR / "sp7_2026_nbc.pdf",
]


def ensure_dirs() -> None:
    for d in [DATA_DIR, LOGS_DIR, SAMPLES_DIR, UPLOADS_DIR, REPORTS_DIR, CACHE_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def find_default_pdf() -> str:
    env_path = os.environ.get("NBC_PDF_PATH")
    if env_path and Path(env_path).is_file():
        return str(Path(env_path).resolve())
    for candidate in DEFAULT_PDF_CANDIDATES:
        if candidate.is_file():
            return str(candidate.resolve())
    return str(DEFAULT_PDF_CANDIDATES[0])
