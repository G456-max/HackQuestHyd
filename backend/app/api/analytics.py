"""Dashboard and real backend-derived analytics routes."""

from collections import Counter
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.deployment import DeploymentRecord
from app.models.incident import IncidentRecord

router = APIRouter(tags=["analytics"])


@router.get("/api/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    incidents = db.query(IncidentRecord).all()
    deployments = db.query(DeploymentRecord).all()

    active_incidents = [i for i in incidents if i.status != "resolved"]
    resolved_incidents = [i for i in incidents if i.status == "resolved"]
    verified_incidents = [i for i in incidents if i.verified]
    retained_incidents = [i for i in incidents if i.retained_in_memory]

    default_services = ["payment-service", "auth-service", "order-service"]
    extra_services = sorted(
        ({i.service for i in incidents if i.service} | {d.service for d in deployments if d.service})
        - set(default_services)
    )
    services = [*default_services, *extra_services]
    service_health = []
    for svc in services:
        svc_inc = [i for i in incidents if i.service == svc]
        svc_open = [i for i in svc_inc if i.status != "resolved"]
        svc_deps = [d for d in deployments if d.service == svc]
        latest_risk = svc_deps[-1].risk_level if svc_deps else "LOW"
        service_health.append(
            {
                "service": svc,
                "total_incidents": len(svc_inc),
                "open_incidents": len(svc_open),
                "deployments_count": len(svc_deps),
                "latest_risk_level": latest_risk,
                "status": "degraded" if svc_open else "healthy",
            }
        )

    severity_counts = Counter(i.severity for i in incidents)
    risk_counts = Counter(d.risk_level for d in deployments)

    return {
        "metrics": {
            "total_incidents": len(incidents),
            "active_incidents": len(active_incidents),
            "resolved_incidents": len(resolved_incidents),
            "verified_lessons": len(verified_incidents),
            "retained_in_hindsight": len(retained_incidents),
            "total_deployments": len(deployments),
            "high_risk_deployments": sum(1 for d in deployments if d.risk_level in {"HIGH", "CRITICAL"}),
        },
        "service_health": service_health,
        "severity_breakdown": [{"name": k, "value": v} for k, v in severity_counts.items()],
        "deployment_risk_breakdown": [{"name": k, "value": v} for k, v in risk_counts.items()],
        "recent_deployments": [
            {
                "deployment_id": d.deployment_id,
                "service": d.service,
                "version": d.version,
                "risk_level": d.risk_level,
                "risk_score": d.risk_score,
                "outcome": d.outcome,
            }
            for d in sorted(deployments, key=lambda x: x.id, reverse=True)[:5]
        ],
        "recent_incidents": [
            {
                "incident_id": i.incident_id,
                "service": i.service,
                "severity": i.severity,
                "status": i.status,
                "symptom": i.symptom,
                "verified": i.verified,
            }
            for i in sorted(incidents, key=lambda x: x.id, reverse=True)[:5]
        ],
    }
