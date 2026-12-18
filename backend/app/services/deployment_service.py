"""Deployment intelligence orchestration service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.deployment import DeploymentRecord
from app.models.incident import IncidentRecord
from app.schemas.deployment_schema import DeploymentAnalyzeRequest, DeploymentOutcomeRequest
from app.services.llm_service import explain_deployment_risk
from app.services.memory_service import memory_service
from app.services.risk_service import evaluate_deployment_risk


def _serialize_incidents(db: Session) -> list[dict[str, Any]]:
    rows = db.query(IncidentRecord).all()
    return [
        {
            "incident_id": r.incident_id,
            "service": r.service,
            "symptom": r.symptom,
            "root_cause": r.root_cause,
            "deployment": r.deployment,
            "resolution": r.resolution,
            "failed_attempts": r.failed_attempts or [],
            "outcome": r.outcome,
            "verified": r.verified,
        }
        for r in rows
    ]


def _serialize_deployments(db: Session) -> list[dict[str, Any]]:
    rows = db.query(DeploymentRecord).all()
    return [
        {
            "deployment_id": r.deployment_id,
            "service": r.service,
            "version": r.version,
            "changes": r.changes or [],
            "outcome": r.outcome,
            "linked_incident_id": r.linked_incident_id,
        }
        for r in rows
    ]


async def analyze_deployment(db: Session, req: DeploymentAnalyzeRequest) -> dict[str, Any]:
    """Run full deployment assessment: recall -> rule-based risk score -> Groq explanation."""
    sqlite_incidents = _serialize_incidents(db)
    sqlite_deployments = _serialize_deployments(db)

    recalled_memories: list[dict[str, Any]] = []
    memory_available = True

    if req.memory_enabled:
        query = (
            f"Find previous incidents and deployments related to:\n"
            f"Service: {req.service}\n"
            f"Version: {req.version}\n"
            f"Changes: {', '.join(req.changes)}\n"
            f"Return root causes, successful fixes, and failed fixes."
        )
        recall_res = await memory_service.recall_memories(
            query=query,
            service=req.service,
            budget="mid",
        )
        memory_available = bool(recall_res.get("memory_available", False))
        recalled_memories = recall_res.get("results") or []

    risk_result = evaluate_deployment_risk(
        service=req.service,
        version=req.version,
        changes=req.changes,
        recalled_memories=recalled_memories,
        sqlite_incidents=sqlite_incidents,
        sqlite_deployments=sqlite_deployments,
        memory_enabled=req.memory_enabled,
    )

    explanation = await explain_deployment_risk(
        service=req.service,
        version=req.version,
        changes=req.changes,
        risk_result=risk_result,
        recalled_memories=recalled_memories,
        memory_enabled=req.memory_enabled,
        memory_available=memory_available,
    )

    if explanation.get("learned_lesson") and risk_result["memory_replay"].get("available"):
        risk_result["memory_replay"]["learned_lesson"] = explanation["learned_lesson"]

    deployment_id = f"DEP-{uuid.uuid4().hex[:6].upper()}"

    if req.save_record:
        db_record = DeploymentRecord(
            deployment_id=deployment_id,
            service=req.service,
            version=req.version,
            changes=req.changes,
            summary=explanation["summary"],
            risk_level=risk_result["risk_level"],
            risk_score=risk_result["risk_score"],
            evidence_quality=risk_result["evidence_quality"],
            outcome="pending",
            historical_evidence=risk_result["historical_evidence"],
            recommendations=explanation["recommendations"],
            memory_enabled=req.memory_enabled,
            is_simulated=True,
        )
        db.add(db_record)
        db.commit()

    return {
        "deployment_id": deployment_id,
        "service": req.service,
        "version": req.version,
        "changes": req.changes,
        "memory_enabled": req.memory_enabled,
        "memory_available": memory_available,
        "risk_level": risk_result["risk_level"],
        "risk_score": risk_result["risk_score"],
        "summary": explanation["summary"],
        "historical_evidence": risk_result["historical_evidence"],
        "recommendations": explanation["recommendations"],
        "failed_fix_warnings": risk_result["failed_fix_warnings"],
        "what_if_comparison": explanation["what_if_comparison"],
        "memory_replay": risk_result["memory_replay"],
        "evidence_quality": risk_result["evidence_quality"],
        "requires_human_approval": True,
        "memories_retrieved": recalled_memories,
        "memories_used_count": len(recalled_memories),
        "reasoning_source": explanation["reasoning_source"],
        "is_simulated": True,
    }


async def compare_memory_toggle(db: Session, req: DeploymentAnalyzeRequest) -> dict[str, Any]:
    """Run Memory OFF vs. Memory ON on identical input without polluting deployment history."""
    off_req = DeploymentAnalyzeRequest(
        service=req.service,
        version=req.version,
        changes=req.changes,
        memory_enabled=False,
        save_record=False,
    )
    on_req = DeploymentAnalyzeRequest(
        service=req.service,
        version=req.version,
        changes=req.changes,
        memory_enabled=True,
        save_record=False,
    )
    memory_off = await analyze_deployment(db, off_req)
    memory_on = await analyze_deployment(db, on_req)
    return {
        "input": {
            "service": req.service,
            "version": req.version,
            "changes": req.changes,
        },
        "memory_off": memory_off,
        "memory_on": memory_on,
    }


def update_deployment_outcome(
    db: Session,
    deployment_id: str,
    req: DeploymentOutcomeRequest,
) -> DeploymentRecord | None:
    """Record the human-verified post-deployment outcome (clean, rolled_back, or incident_triggered)."""
    record = db.query(DeploymentRecord).filter_by(deployment_id=deployment_id).first()
    if record is None:
        return None

    record.outcome = req.outcome
    if req.linked_incident_id is not None:
        record.linked_incident_id = req.linked_incident_id
    db.commit()
    db.refresh(record)
    return record
