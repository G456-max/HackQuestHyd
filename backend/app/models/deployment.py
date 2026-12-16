"""SQLAlchemy model for simulated deployment records and risk assessments."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String, Text

from app.models.database import Base


class DeploymentRecord(Base):
    """Operational record for a simulated deployment and its risk assessment."""

    __tablename__ = "deployments"

    id = Column(Integer, primary_key=True, index=True)
    deployment_id = Column(String(64), unique=True, index=True, nullable=False)
    service = Column(String(64), index=True, nullable=False)
    version = Column(String(64), nullable=False)
    changes = Column(JSON, nullable=False, default=list)
    summary = Column(Text, nullable=False, default="")
    risk_level = Column(String(32), nullable=False, default="LOW")
    risk_score = Column(Integer, nullable=False, default=25)
    evidence_quality = Column(String(32), nullable=False, default="Insufficient")
    outcome = Column(String(32), nullable=False, default="pending")  # pending | clean | incident_triggered | rolled_back
    linked_incident_id = Column(String(64), nullable=True)
    historical_evidence = Column(JSON, nullable=False, default=list)
    recommendations = Column(JSON, nullable=False, default=list)
    memory_enabled = Column(Boolean, nullable=False, default=True)
    is_simulated = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
