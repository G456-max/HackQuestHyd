"""Deployment analysis, history, and Memory ON/OFF comparison routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.deployment import DeploymentRecord
from app.schemas.deployment_schema import (
    DeploymentAnalyzeRequest,
    DeploymentAnalyzeResponse,
    DeploymentOut,
)
from app.services.deployment_service import analyze_deployment, compare_memory_toggle

router = APIRouter(tags=["deployments"])


@router.post("/api/deployments/analyze", response_model=DeploymentAnalyzeResponse)
async def analyze_deployment_endpoint(
    payload: DeploymentAnalyzeRequest,
    db: Session = Depends(get_db),
):
    return await analyze_deployment(db, payload)


@router.get("/api/deployments", response_model=list[DeploymentOut])
def list_deployments(db: Session = Depends(get_db)):
    return (
        db.query(DeploymentRecord)
        .order_by(DeploymentRecord.created_at.desc(), DeploymentRecord.id.desc())
        .all()
    )


@router.post("/api/demo/memory-toggle")
async def memory_toggle_comparison(
    payload: DeploymentAnalyzeRequest,
    db: Session = Depends(get_db),
):
    return await compare_memory_toggle(db, payload)
