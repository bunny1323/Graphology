"""
main.py — FastAPI application entry point for the graphology AI agent.

Exposes endpoints:
  POST /analyze   — accepts a handwriting image, runs the full graphology
                    pipeline, and returns a structured GraphologyReport.
  GET  /history   — returns last 10 analyses for the authenticated user.
  GET  /health    — lightweight liveness check.

Run locally with:
  uvicorn main:app --reload --port 8000
"""

import sys
import os
import asyncio
import json

# Must be the very first thing — adds project root to sys.path before
# any submodule imports so that config, models, rule_engine are all found
# correctly by uvicorn worker processes on Windows
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import logging

from contextlib import asynccontextmanager
from appointments.router import router as appointments_router
from fastapi import FastAPI, File, HTTPException, UploadFile, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from agent.agent import run_graphology_pipeline
from agent.observations import HandwritingObservationReport
from report_pdf import build_report_pdf
from config import close_gemini_client

# --- Auth & Database imports ---
from auth.router import router as auth_router
from auth.dependencies import get_current_user
from sqlalchemy import inspect, text
from database import Base, engine, get_db, User, Analysis

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan — startup / shutdown events
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    table_names = inspector.get_table_names()
    if "analyses" in table_names and "report_json" not in [
        column["name"] for column in inspector.get_columns("analyses")
    ]:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE analyses ADD COLUMN report_json TEXT"))
        logger.info("Added report_json column to analyses table.")
    logger.info("Database tables initialised.")

    print()
    print("=" * 60)
    print("  Graphology AI Agent API is live")
    print("  Endpoints:")
    print("    POST /analyze   — submit a handwriting image")
    print("    GET  /history   — fetch past analyses")
    print("    GET  /health    — liveness check")
    print("=" * 60)
    print()
    logger.info("Graphology API started successfully.")
    try:
        yield
    finally:
        close_gemini_client()
        logger.info("Graphology API shutting down.")

# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Graphology AI Agent",
    description=(
        "Upload a handwriting image and receive a structured, evidence-based "
        "70-feature visual observation report."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS middleware
# ---------------------------------------------------------------------------
cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

# Mount the auth router — exposes /auth/google, /auth/github, /auth/me, etc.
app.include_router(auth_router)
app.include_router(appointments_router)

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health", summary="Liveness check")
async def health() -> dict:
    """Return a simple OK status to confirm the service is running."""
    return {"status": "ok"}


@app.post(
    "/api/analyze",
    response_model=HandwritingObservationReport,
    summary="Analyze handwriting image",
    response_description="Structured visual observations for 70 handwriting features.",
)
async def analyze(
    file: UploadFile = File(..., description="Handwriting image to analyze"),
    current_user: User = Depends(get_current_user),   # 🔒 Protected — requires valid JWT
    db: Session = Depends(get_db),
) -> HandwritingObservationReport:
    """
    Accept a handwriting image and return the complete visual-observation payload.

    Requires authentication — include a valid JWT in the Authorization header:
      Authorization: Bearer <your_token>

    - **file**: JPEG or PNG handwriting image (multipart/form-data, field name `file`).
    """
    logger.info(
        "POST /analyze — user_id=%d, file: '%s' (%s)",
        current_user.id,
        file.filename,
        file.content_type,
    )

    # -- Validate file type --
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. Please upload a JPEG or PNG image.",
        )

    # -- Read uploaded bytes --
    try:
        image_bytes: bytes = await file.read()
        logger.info("File read successfully — %d bytes.", len(image_bytes))
    except Exception as exc:
        logger.error("Failed to read uploaded file: %s", exc)
        raise HTTPException(
            status_code=400,
            detail=f"Could not read the uploaded file: {exc}",
        ) from exc

    # -- Validate file size (max 15MB) --
    max_size = 15 * 1024 * 1024  # 15MB in bytes
    if len(image_bytes) > max_size:
        raise HTTPException(
            status_code=400,
            detail="File too large. Maximum allowed size is 15MB.",
        )

    # -- Run graphology pipeline --
    try:
        logger.info("Handing off to visual-observation pipeline.")
        report: HandwritingObservationReport = await asyncio.wait_for(
            run_graphology_pipeline(image_bytes),
            timeout=540,  # 9 minutes
        )
        logger.info("Pipeline completed — returning 70-feature observation report.")

    except asyncio.TimeoutError:
        logger.error("Pipeline timed out after 540 seconds.")
        raise HTTPException(
            status_code=504,
            detail="The analysis took too long to complete. Please try again.",
        )

    except RuntimeError as exc:
        logger.error("Pipeline RuntimeError: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Unexpected error during pipeline execution: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=(
                "An unexpected error occurred while processing the image. "
                "Please try again or contact support."
            ),
        ) from exc

    # -- Persist analysis to database --
    # Non-fatal — if DB save fails the user still gets their report
    try:
        analysis_record = Analysis(
            user_id=current_user.id,
            personality_traits=None,
            disclaimer=None,
            report_json=report.model_dump_json(),
        )
        db.add(analysis_record)
        db.commit()
        logger.info(
            "Analysis saved to DB — analysis_id=%d user_id=%d.",
            analysis_record.id,
            current_user.id,
        )
    except Exception as exc:
        logger.error("Failed to save analysis to DB: %s", exc)
        db.rollback()

    return report


class ReportPdfRequest(BaseModel):
    report: HandwritingObservationReport
    image_base64: str | None = None


@app.post(
    "/api/report/pdf",
    summary="Download a detailed PDF of a report",
    response_class=Response,
)
async def download_report_pdf(
    body: ReportPdfRequest,
    current_user: User = Depends(get_current_user),   # 🔒 Protected
) -> Response:
    """Render the given report (plus optional handwriting sample) as a detailed PDF."""
    try:
        pdf = await asyncio.to_thread(
            build_report_pdf, body.report, current_user.name or "", body.image_base64
        )
    except Exception as exc:
        logger.exception("PDF generation failed: %s", exc)
        raise HTTPException(status_code=500, detail="Could not generate the PDF report.") from exc
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="Handwriting_Observation_Report.pdf"'},
    )


@app.get(
    "/api/history",
    summary="Get analysis history for the current user",
)
async def get_history(
    current_user: User = Depends(get_current_user),   # 🔒 Protected
    db: Session = Depends(get_db),
) -> list:
    """
    Return the last 10 graphology analyses for the authenticated user,
    ordered by most recent first.

    Requires authentication — include a valid JWT in the Authorization header.
    """
    analyses = (
        db.query(Analysis)
        .filter(Analysis.user_id == current_user.id)
        .order_by(Analysis.created_at.desc())
        .limit(10)
        .all()
    )

    logger.info(
        "GET /history — user_id=%d, returning %d analyses.",
        current_user.id,
        len(analyses),
    )

    return [
        {
            "id": a.id,
            "personality_traits": a.personality_traits,
            "disclaimer": a.disclaimer,
            "created_at": a.created_at.isoformat(),
            # Legacy reports have no observations; current reports use schema 2.0.
            "report": _parse_stored_report(a.report_json),
        }
        for a in analyses
    ]


def _parse_stored_report(raw_json: str | None) -> dict | None:
    """Parse a persisted report_json blob, tolerating legacy rows that have none."""
    if not raw_json:
        return None
    try:
        return json.loads(raw_json)
    except json.JSONDecodeError:
        logger.warning("Could not parse stored report_json — returning None.")
        return None
