"""Hindsight memory recall, on-demand reflect, stats, and seeding routes."""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import (
    DEFAULT_MODEL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GROQ_API_KEY,
    HINDSIGHT_API_KEY,
    HINDSIGHT_BANK_ID,
)
from app.models.database import get_db
from app.models.incident import IncidentRecord
from app.seed.generate_data import seed_hindsight_verified_incidents
from app.services.memory_service import memory_service

router = APIRouter(tags=["memory"])


class ReflectRequest(BaseModel):
    query: str | None = None
    budget: str = "high"


@router.get("/api/memory/recall")
async def recall_memory_endpoint(
    q: str = Query(..., min_length=2),
    service: str | None = Query(default=None),
    budget: str = Query(default="mid"),
):
    return await memory_service.recall_memories(query=q, service=service, budget=budget)


@router.post("/api/memory/reflect")
async def reflect_memory_endpoint(payload: ReflectRequest | None = None):
    req = payload or ReflectRequest()
    return await memory_service.reflect_patterns(query=req.query, budget=req.budget)


@router.post("/api/memory/seed")
async def seed_hindsight_endpoint():
    return await seed_hindsight_verified_incidents()


@router.get("/api/memory/stats")
def memory_stats(db: Session = Depends(get_db)):
    total_incidents = db.query(IncidentRecord).count()
    verified_incidents = db.query(IncidentRecord).filter(IncidentRecord.verified.is_(True)).count()
    retained_count = db.query(IncidentRecord).filter(IncidentRecord.retained_in_memory.is_(True)).count()
    failed_fix_count = db.query(IncidentRecord).filter(IncidentRecord.outcome == "failed_fix").count()

    recent_retained = (
        db.query(IncidentRecord)
        .filter(IncidentRecord.verified.is_(True))
        .order_by(IncidentRecord.resolved_at.desc(), IncidentRecord.id.desc())
        .limit(8)
        .all()
    )

    groq_ok = bool(GROQ_API_KEY and GROQ_API_KEY != "your_groq_api_key")
    gemini_ok = bool(GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key")
    active_provider = "groq" if groq_ok else ("gemini" if gemini_ok else "rule-fallback")

    return {
        "bank_id": HINDSIGHT_BANK_ID,
        "hindsight_configured": bool(HINDSIGHT_API_KEY and HINDSIGHT_API_KEY != "your_hindsight_api_key"),
        "groq_configured": groq_ok,
        "groq_model": DEFAULT_MODEL,
        "gemini_configured": gemini_ok,
        "gemini_model": GEMINI_MODEL,
        "active_llm_provider": active_provider,
        "total_incidents": total_incidents,
        "verified_incidents": verified_incidents,
        "retained_in_hindsight": retained_count,
        "failed_fixes_cataloged": failed_fix_count,
        "recent_lessons": [
            {
                "incident_id": r.incident_id,
                "service": r.service,
                "outcome": r.outcome,
                "resolution": r.resolution,
                "retained_in_memory": r.retained_in_memory,
            }
            for r in recent_retained
        ],
    }
