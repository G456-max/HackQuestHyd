"""Incident simulation, investigation, and verified resolution -> retain workflow."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.deployment import DeploymentRecord
from app.models.incident import IncidentRecord
from app.schemas.incident_schema import IncidentResolveRequest, IncidentSimulateRequest
from app.services.llm_service import explain_incident_investigation
from app.services.memory_service import memory_service


async def simulate_and_investigate_incident(
    db: Session,
    req: IncidentSimulateRequest,
) -> dict[str, Any]:
    """Create a simulated incident, recall history if enabled, and generate ranked investigation."""
    recalled_memories: list[dict[str, Any]] = []
    memory_available = True

    if req.memory_enabled:
        query = (
            f"Find previous incidents related to:\n"
            f"Service: {req.service}\n"
            f"Symptom: {req.symptom}\n"
            f"Deployment: {req.deployment or 'N/A'}\n"
            f"Return root causes, successful fixes, and failed fixes."
        )
        recall_res = await memory_service.recall_memories(
            query=query,
            service=req.service,
            budget="mid",
        )
        memory_available = bool(recall_res.get("memory_available", False))
        recalled_memories = recall_res.get("results") or []

    all_incidents = [
        {
            "incident_id": r.incident_id,
            "service": r.service,
            "resolution": r.resolution,
            "outcome": r.outcome,
            "verified": r.verified,
            "failed_attempts": r.failed_attempts or [],
        }
        for r in db.query(IncidentRecord).all()
    ]

    investigation = await explain_incident_investigation(
        service=req.service,
        severity=req.severity,
        symptom=req.symptom,
        deployment=req.deployment,
        recalled_memories=recalled_memories,
        sqlite_incidents=all_incidents,
        memory_enabled=req.memory_enabled,
        memory_available=memory_available,
    )

    incident_id = f"INC-{uuid.uuid4().hex[:5].upper()}"
    db_incident = IncidentRecord(
        incident_id=incident_id,
        service=req.service,
        severity=req.severity,
        status="investigating",
        symptom=req.symptom,
        deployment=req.deployment,
        outcome="unverified",
        verified=False,
        retained_in_memory=False,
        investigation_notes={
            "memory_enabled": req.memory_enabled,
            "memory_available": memory_available,
            "memories_used_count": len(recalled_memories),
            **investigation,
        },
        is_simulated=True,
    )
    db.add(db_incident)
    if req.deployment:
        matching_deps = (
            db.query(DeploymentRecord)
            .filter(
                DeploymentRecord.service == req.service,
                DeploymentRecord.version == req.deployment,
            )
            .all()
        )
        for dep in matching_deps:
            dep.linked_incident_id = incident_id
            dep.outcome = "incident_triggered"
    db.commit()

    return {
        "incident_id": incident_id,
        "service": req.service,
        "severity": req.severity,
        "status": "investigating",
        "symptom": req.symptom,
        "deployment": req.deployment,
        "memory_enabled": req.memory_enabled,
        "memory_available": memory_available,
        "summary": investigation["summary"],
        "possible_root_causes": investigation["possible_root_causes"],
        "ranked_actions": investigation["ranked_actions"],
        "failed_fix_warnings": investigation["failed_fix_warnings"],
        "evidence_quality": investigation["evidence_quality"],
        "requires_human_approval": True,
        "memories_retrieved": recalled_memories,
        "memories_used_count": len(recalled_memories),
        "reasoning_source": investigation["reasoning_source"],
        "is_simulated": True,
    }


async def resolve_incident_and_retain(
    db: Session,
    incident_id: str,
    req: IncidentResolveRequest,
) -> dict[str, Any] | None:
    """Confirm human-verified resolution in SQLite and retain compressed lesson in Hindsight."""
    record = db.query(IncidentRecord).filter_by(incident_id=incident_id).first()
    if record is None:
        return None

    record.root_cause = req.root_cause
    record.resolution = req.resolution
    record.outcome = req.outcome
    record.verification = req.verification
    record.verified = req.verified
    record.failed_attempts = req.failed_attempts
    record.status = "resolved" if req.verified else "investigating"
    if req.verified:
        record.resolved_at = datetime.now(timezone.utc)

    retain_result = await memory_service.retain_incident(
        {
            "incident_id": record.incident_id,
            "service": record.service,
            "symptom": record.symptom,
            "root_cause": record.root_cause,
            "deployment": record.deployment or "N/A",
            "resolution": record.resolution,
            "outcome": record.outcome,
            "verification": record.verification,
            "verified": record.verified,
        }
    )

    if retain_result.get("ok"):
        record.retained_in_memory = True

    db.commit()
    db.refresh(record)

    return {
        "incident_id": record.incident_id,
        "status": record.status,
        "verified": record.verified,
        "retained_in_memory": record.retained_in_memory,
        "memory_retain_result": retain_result,
    }
