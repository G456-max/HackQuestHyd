"""SQLAlchemy model for simulated production incidents and verified resolutions."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String, Text

from app.models.database import Base


class IncidentRecord(Base):
    """Operational record for a simulated production incident."""

    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(String(64), unique=True, index=True, nullable=False)
    service = Column(String(64), index=True, nullable=False)
    severity = Column(String(32), nullable=False, default="high")
    status = Column(String(32), nullable=False, default="investigating")  # investigating | resolved
    symptom = Column(Text, nullable=False)
    root_cause = Column(Text, nullable=False, default="")
    deployment = Column(String(64), nullable=True)
    resolution = Column(Text, nullable=False, default="")
    failed_attempts = Column(JSON, nullable=False, default=list)
    outcome = Column(String(32), nullable=False, default="unverified")  # success | failed_fix | unverified
    verification = Column(Text, nullable=False, default="")
    verified = Column(Boolean, nullable=False, default=False)
    retained_in_memory = Column(Boolean, nullable=False, default=False)
    investigation_notes = Column(JSON, nullable=False, default=dict)
    is_simulated = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    resolved_at = Column(DateTime, nullable=True)
