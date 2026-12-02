from contextlib import asynccontextmanager
import os
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.checklist import router as checklist_router
from .api.checks import router as checks_router
from .api.debug import router as debug_router
from .api.debug_extraction import router as debug_extraction_router
from .api.ingest import router as ingest_router
from .api.reports import router as reports_router
from .api.rules import router as rules_router
from .api.settings import router as settings_router
from .api.source import router as source_router
from .config import DATA_DIR, FRONTEND_DIR, FRONTEND_STATIC_DIR, ensure_dirs, find_default_pdf
from .db.database import init_db, db_session
from .logging_config import logger
from .rules.seed_rules import seed_guideline_packs_and_rules


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_dirs()
    init_db()
    with db_session() as conn:
        seed_guideline_packs_and_rules(conn)
    pid_file = DATA_DIR / "server.pid"
    pid_file.write_text(str(os.getpid()), encoding="utf-8")
    logger.info("NBC Compliance Checker backend started")
    yield
    try:
        if pid_file.exists() and pid_file.read_text(encoding="utf-8").strip() == str(os.getpid()):
            pid_file.unlink()
    except OSError:
        pass
    logger.info("NBC Compliance Checker backend shutting down")


app = FastAPI(
    title="NBC 2026 Compliance Checker",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest_router)
app.include_router(source_router)
app.include_router(checklist_router)
app.include_router(rules_router)
app.include_router(checks_router)
app.include_router(debug_router)
app.include_router(debug_extraction_router)
app.include_router(reports_router)
app.include_router(settings_router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled error on {request.method} {request.url.path}")
    return JSONResponse(
        status_code=500,
        content={"error": "An unexpected internal error occurred. Please check logs/app.log for details."},
    )


@app.get("/api/health")
def health_check():
    with db_session() as conn:
        ingest_row = conn.execute(
            """
            SELECT file_hash, page_count, clause_count, table_region_count,
                   figure_region_count, clauses_with_visual_count, ingested_at, duration_sec
            FROM ingest_meta WHERE id = 1
            """
        ).fetchone()
        rule_count = conn.execute("SELECT COUNT(*) AS cnt FROM rules").fetchone()["cnt"]
        approved_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM rules WHERE status = 'APPROVED'"
        ).fetchone()["cnt"]
    pdf_path = find_default_pdf()
    return {
        "status": "ok",
        "version": "0.1.0",
        "pdf_found": Path(pdf_path).is_file(),
        "pdf_path": pdf_path,
        "ingested": ingest_row is not None,
        "ingest_meta": dict(ingest_row) if ingest_row else None,
        "rules_total": rule_count,
        "rules_approved": approved_count,
    }


if FRONTEND_STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_STATIC_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    return JSONResponse(status_code=404, content={"error": "Frontend index.html not found"})


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"error": "API endpoint not found"})
    candidate = FRONTEND_DIR / full_path
    if full_path and candidate.is_file():
        return FileResponse(str(candidate))
    index_file = FRONTEND_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    return JSONResponse(status_code=404, content={"error": "Frontend not found"})
