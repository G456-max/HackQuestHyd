"""Incident simulation, listing, detail, and verified resolution routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.incident import IncidentRecord
from app.schemas.incident_schema import (
    IncidentInvestigationResponse,
    IncidentOut,
    IncidentResolveRequest,
    IncidentSimulateRequest,
)
from app.services.incident_service import (
    resolve_incident_and_retain,
    simulate_and_investigate_incident,
)

router = APIRouter(tags=["incidents"])


@router.post("/api/incidents/simulate", response_model=IncidentInvestigationResponse)
async def simulate_incident_endpoint(
    payload: IncidentSimulateRequest,
    db: Session = Depends(get_db),
):
    return await simulate_and_investigate_incident(db, payload)


@router.get("/api/incidents", response_model=list[IncidentOut])
def list_incidents(db: Session = Depends(get_db)):
    return (
        db.query(IncidentRecord)
        .order_by(IncidentRecord.created_at.desc(), IncidentRecord.id.desc())
        .all()
    )


@router.get("/api/incidents/{incident_id}", response_model=IncidentOut)
def get_incident_detail(incident_id: str, db: Session = Depends(get_db)):
    record = db.query(IncidentRecord).filter_by(incident_id=incident_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    return record


@router.post("/api/incidents/{incident_id}/resolve")
async def resolve_incident_endpoint(
    incident_id: str,
    payload: IncidentResolveRequest,
    db: Session = Depends(get_db),
):
    result = await resolve_incident_and_retain(db, incident_id, payload)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    return result
