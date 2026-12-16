"""Pydantic schemas for incident simulation, investigation, and resolution."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class IncidentSimulateRequest(BaseModel):
    service: str = Field(..., examples=["payment-service"])
    severity: str = Field(default="high", examples=["high"])
    symptom: str = Field(..., examples=["Payment API P99 latency spiked to 4.1s with Redis pool timeout"])
    deployment: str | None = Field(default="payment-v2.4", examples=["payment-v2.4"])
    memory_enabled: bool = True


class IncidentResolveRequest(BaseModel):
    root_cause: str = Field(..., min_length=3)
    resolution: str = Field(..., min_length=3)
    outcome: str = Field(default="success", pattern="^(success|failed_fix|unverified)$")
    verification: str = Field(..., min_length=3)
    verified: bool = True
    failed_attempts: list[str] = Field(default_factory=list)


class RankedAction(BaseModel):
    action: str
    status: str  # verified_fix | avoid_failed_fix | hypothesis_step
    evidence_ref: str = ""
    rationale: str = ""


class IncidentInvestigationResponse(BaseModel):
    incident_id: str
    service: str
    severity: str
    status: str
    symptom: str
    deployment: str | None
    memory_enabled: bool
    memory_available: bool
    summary: str
    possible_root_causes: list[str]
    ranked_actions: list[RankedAction]
    failed_fix_warnings: list[str]
    evidence_quality: str
    requires_human_approval: bool = True
    memories_retrieved: list[dict[str, Any]] = Field(default_factory=list)
    memories_used_count: int = 0
    reasoning_source: str = "groq"
    is_simulated: bool = True


class IncidentOut(BaseModel):
    incident_id: str
    service: str
    severity: str
    status: str
    symptom: str
    root_cause: str
    deployment: str | None
    resolution: str
    failed_attempts: list[str]
    outcome: str
    verification: str
    verified: bool
    retained_in_memory: bool
    investigation_notes: dict[str, Any]
    is_simulated: bool
    created_at: datetime
    resolved_at: datetime | None

    model_config = {"from_attributes": True}
