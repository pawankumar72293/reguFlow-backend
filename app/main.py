import utils.net
import utils.clients
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import get_db, session_local

from app.api.v1.auth import router as auth_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.regulatory import router as regulatory_router
from app.api.v1.documents import router as documents_router
from app.api.v1.document_chunks import router as chunks_router
from app.api.v1.embeddings import router as embeddings_router
from app.api.v1.search import router as search_router
from app.api.v1.rag import router as rag_router
from app.api.v1.obligations import router as obligations_router
from app.api.v1.policies import router as policies_router
from app.api.v1.policy_mappings import router as policy_mappings_router
from app.api.v1.controls import router as controls_router
from app.api.v1.control_tests import router as control_tests_router
from app.api.v1.evidence import router as evidence_router
from app.api.v1.gaps import router as gaps_router
from app.api.v1.business_impacts import router as business_impacts_router
from app.api.v1.corrective_actions import router as corrective_actions_router
from app.api.v1.approvals import router as approvals_router
from app.api.v1.regulatory_sources import router as regulatory_sources_router
from app.api.v1.regulatory_documents import router as regulatory_documents_router
from app.api.v1.document_versions import router as document_versions_router
from app.api.v1 import change_detection
from app.api.v1 import obligation_extraction
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.audit_logs import router as audit_logs_router
from app.api.v1.reports import router as reports_router


def _run_scheduled_monitoring_tick():
    from app.services.regulatory_monitoring_service import RegulatoryMonitoringService

    db = session_local()
    try:
        RegulatoryMonitoringService(db).run_due_checks()
    finally:
        db.close()


async def _regulatory_monitor_loop(stop_event: asyncio.Event):
    interval = max(30, int(settings.MONITOR_TICK_SECONDS or 300))
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
            break
        except asyncio.TimeoutError:
            try:
                await asyncio.to_thread(_run_scheduled_monitoring_tick)
            except Exception:
                # Keep background monitor alive if an external source or DB check fails.
                pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop_event = asyncio.Event()
    monitor_task = None
    if settings.ENABLE_REGULATORY_SCHEDULER:
        monitor_task = asyncio.create_task(_regulatory_monitor_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        if monitor_task is not None:
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="ReguFlow API",
    description="AI-powered Regulatory Compliance Platform",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    auth_router,
    prefix="/api/v1"
)

app.include_router(
    organizations_router,
    prefix="/api/v1"
)

app.include_router(
    regulatory_router,
    prefix="/api/v1",
)

app.include_router(
    documents_router,
    prefix="/api/v1",
)

app.include_router(
    chunks_router,
    prefix="/api/v1",
)

app.include_router(
    embeddings_router,
    prefix="/api/v1",
)

app.include_router(
    search_router,
    prefix="/api/v1",
)

app.include_router(
    rag_router,
    prefix="/api/v1",
)

app.include_router(
    obligations_router,
    prefix="/api/v1",
)

app.include_router(
    policies_router,
    prefix="/api/v1",
)

app.include_router(
    policy_mappings_router,
    prefix="/api/v1",
)

app.include_router(
    controls_router,
    prefix="/api/v1"
)

app.include_router(
    control_tests_router,
    prefix="/api/v1"
)

app.include_router(
    evidence_router,
    prefix="/api/v1"
)

app.include_router(
    gaps_router,
    prefix="/api/v1"
)

app.include_router(
    business_impacts_router,
    prefix="/api/v1"
)

app.include_router(
    corrective_actions_router,
    prefix="/api/v1"
)

app.include_router(
    approvals_router,
    prefix="/api/v1"
)

app.include_router(
    regulatory_sources_router,
    prefix="/api/v1"
)

app.include_router(
    regulatory_documents_router,
    prefix="/api/v1"
)

app.include_router(
    document_versions_router,
    prefix="/api/v1"
)

app.include_router(
    change_detection.router,
    prefix="/api/v1"
)

app.include_router(
    obligation_extraction.router,
    prefix="/api/v1"
)

app.include_router(
    dashboard_router,
    prefix="/api/v1"
)
app.include_router(
    notifications_router,
    prefix="/api/v1"
)
app.include_router(
    audit_logs_router,
    prefix="/api/v1"
)
app.include_router(
    reports_router,
    prefix="/api/v1"
)

@app.get("/")
def home():
    return {
        "message": "Welcome to ReguFlow API",
        "status": "success"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }

@app.get("/health/db")
def health_check_db(db: Session = Depends(get_db)):
   
    db.execute(text("SELECT 1"))
    return {
        "status": "healthy",
        "database": "connected"
    }
