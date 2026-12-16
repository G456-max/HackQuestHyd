"""Idempotent seed script for SQLite operational records and Hindsight organizational memory."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.models.database import SessionLocal, init_db
from app.models.deployment import DeploymentRecord
from app.models.incident import IncidentRecord
from app.services.memory_service import memory_service

SAMPLE_DATA_DIR = Path(__file__).resolve().parents[3] / "sample_data"


def load_json(filename: str) -> list[dict]:
    path = SAMPLE_DATA_DIR / filename
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def seed_sqlite(incidents: list[dict], deployments: list[dict]) -> dict[str, int]:
    """Seed SQLite idempotently without duplicating existing records."""
    init_db()
    db = SessionLocal()
    inserted_incidents = 0
    inserted_deployments = 0
    try:
        for item in incidents:
            exists = db.query(IncidentRecord).filter_by(incident_id=item["incident_id"]).first()
            if exists:
                continue
            resolved_at = datetime.now(timezone.utc) if item.get("status") == "resolved" else None
            db.add(
                IncidentRecord(
                    incident_id=item["incident_id"],
                    service=item["service"],
                    severity=item.get("severity", "high"),
                    status=item.get("status", "resolved"),
                    symptom=item["symptom"],
                    root_cause=item.get("root_cause", ""),
                    deployment=item.get("deployment"),
                    resolution=item.get("resolution", ""),
                    failed_attempts=item.get("failed_attempts", []),
                    outcome=item.get("outcome", "unverified"),
                    verification=item.get("verification", ""),
                    verified=bool(item.get("verified", False)),
                    retained_in_memory=False,
                    investigation_notes={"seeded": True},
                    is_simulated=True,
                    resolved_at=resolved_at,
                )
            )
            inserted_incidents += 1

        for dep in deployments:
            exists = db.query(DeploymentRecord).filter_by(deployment_id=dep["deployment_id"]).first()
            if exists:
                continue
            db.add(
                DeploymentRecord(
                    deployment_id=dep["deployment_id"],
                    service=dep["service"],
                    version=dep["version"],
                    changes=dep.get("changes", []),
                    summary=dep.get("summary", ""),
                    risk_level=dep.get("risk_level", "LOW"),
                    risk_score=dep.get("risk_score", 25),
                    evidence_quality=dep.get("evidence_quality", "Moderate"),
                    outcome=dep.get("outcome", "clean"),
                    linked_incident_id=dep.get("linked_incident_id"),
                    recommendations=dep.get("recommendations", []),
                    memory_enabled=True,
                    is_simulated=True,
                )
            )
            inserted_deployments += 1

        db.commit()
        return {
            "inserted_incidents": inserted_incidents,
            "inserted_deployments": inserted_deployments,
        }
    finally:
        db.close()


async def seed_hindsight_verified_incidents() -> dict[str, int | bool | str]:
    """Ingest verified historical incidents into Hindsight if API key is configured."""
    bank_res = await memory_service.initialize_bank()
    if not bank_res.get("ok"):
        return {
            "hindsight_seeded": False,
            "retained_count": 0,
            "reason": bank_res.get("error") or "Hindsight unavailable",
        }

    db = SessionLocal()
    retained_count = 0
    try:
        pending = (
            db.query(IncidentRecord)
            .filter(IncidentRecord.verified.is_(True), IncidentRecord.retained_in_memory.is_(False))
            .all()
        )
        for inc in pending:
            payload = {
                "incident_id": inc.incident_id,
                "service": inc.service,
                "symptom": inc.symptom,
                "root_cause": inc.root_cause,
                "deployment": inc.deployment or "N/A",
                "resolution": inc.resolution,
                "outcome": inc.outcome,
                "verification": inc.verification,
                "verified": inc.verified,
            }
            res = await memory_service.retain_incident(payload)
            if res.get("ok"):
                inc.retained_in_memory = True
                retained_count += 1
        db.commit()
        return {
            "hindsight_seeded": True,
            "retained_count": retained_count,
            "reason": "OK",
        }
    finally:
        db.close()


async def seed_all() -> dict:
    incidents = load_json("incidents.json")
    deployments = load_json("deployments.json")
    sqlite_res = seed_sqlite(incidents, deployments)
    hindsight_res = await seed_hindsight_verified_incidents()
    return {**sqlite_res, **hindsight_res}


if __name__ == "__main__":
    async def _run():
        try:
            result = await seed_all()
            print("Seed result:", result)
        finally:
            await memory_service.close()

    asyncio.run(_run())
