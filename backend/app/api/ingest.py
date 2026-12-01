from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..config import find_default_pdf
from ..db.database import db_session
from ..ingest.service import ingest_manager

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


class IngestRequest(BaseModel):
    force: bool = False
    pdf_path: str | None = None


@router.post("/start")
def start_ingest(req: IngestRequest | None = None):
    payload = req or IngestRequest()
    pdf_path = payload.pdf_path or find_default_pdf()
    try:
        return ingest_manager.start(pdf_path=pdf_path, force=payload.force)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/status")
def get_ingest_status():
    status = ingest_manager.get_status()
    with db_session() as conn:
        meta = conn.execute("SELECT * FROM ingest_meta WHERE id = 1").fetchone()
    status["meta"] = dict(meta) if meta else None
    return status
