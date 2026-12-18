"""Pydantic schemas for deployment risk analysis, replay, and history."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class DeploymentAnalyzeRequest(BaseModel):
    service: str = Field(..., examples=["payment-service"])
    version: str = Field(..., examples=["payment-v2.4"])
    changes: list[str] = Field(default_factory=list, examples=[["Redis connection pool configuration"]])
    memory_enabled: bool = True
    save_record: bool = True


class HistoricalEvidenceItem(BaseModel):
    incident_id: str
    similarity_reason: str
    previous_outcome: str
    source_text: str = ""
    verified: bool = True


class ReplayTimelineStep(BaseModel):
    step: str
    status: str
    detail: str


class DeploymentMemoryReplay(BaseModel):
    available: bool = False
    matched_deployment: str | None = None
    matched_incident_id: str | None = None
    previous_timeline: list[ReplayTimelineStep] = Field(default_factory=list)
    current_timeline: list[ReplayTimelineStep] = Field(default_factory=list)
    learned_lesson: str = ""


class DeploymentAnalyzeResponse(BaseModel):
    deployment_id: str
    service: str
    version: str
    changes: list[str]
    memory_enabled: bool
    memory_available: bool
    risk_level: str
    risk_score: int
    summary: str
    historical_evidence: list[HistoricalEvidenceItem]
    recommendations: list[str]
    failed_fix_warnings: list[str] = Field(default_factory=list)
    what_if_comparison: dict[str, str] = Field(default_factory=dict)
    memory_replay: DeploymentMemoryReplay = Field(default_factory=DeploymentMemoryReplay)
    evidence_quality: str
    requires_human_approval: bool = True
    memories_retrieved: list[dict[str, Any]] = Field(default_factory=list)
    memories_used_count: int = 0
    reasoning_source: str = "groq"  # groq | groq-fast | gemini | rule-fallback
    is_simulated: bool = True


class DeploymentOutcomeRequest(BaseModel):
    outcome: Literal["clean", "rolled_back", "incident_triggered"]
    linked_incident_id: str | None = None


class DeploymentOut(BaseModel):
    deployment_id: str
    service: str
    version: str
    changes: list[str]
    summary: str
    risk_level: str
    risk_score: int
    evidence_quality: str
    outcome: str
    linked_incident_id: str | None = None
    historical_evidence: list[dict[str, Any]] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    memory_enabled: bool
    is_simulated: bool
    created_at: datetime

    model_config = {"from_attributes": True}
