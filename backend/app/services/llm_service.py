"""Async LLM reasoning service (Groq + Google Gemini free-tier support) with retries and Pydantic validation."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal

import httpx
from groq import AsyncGroq
from pydantic import BaseModel, Field, ValidationError

from app.core.config import (
    DEFAULT_MODEL,
    FAST_MODEL,
    GEMINI_API_KEY,
    GEMINI_BASE_URL,
    GEMINI_MODEL,
    GROQ_API_KEY,
    GROQ_REASONING_EFFORT,
)
from app.core.prompts import DEPLOYMENT_SYSTEM_PROMPT, INCIDENT_SYSTEM_PROMPT

logger = logging.getLogger(__name__)

MAX_LLM_RETRIES = 2
LLM_TIMEOUT_SECONDS = 30.0


class WhatIfSchema(BaseModel):
    if_similar_deployed_before: str = ""
    if_warnings_ignored: str = ""
    what_prevented_failure: str = ""
    without_memory_blindspot: str = ""


class DeploymentLLMOutput(BaseModel):
    summary: str = Field(..., min_length=1)
    recommendations: list[str] = Field(default_factory=list)
    what_if_comparison: WhatIfSchema = Field(default_factory=WhatIfSchema)
    learned_lesson: str = ""


class RankedActionSchema(BaseModel):
    action: str = Field(..., min_length=1)
    status: Literal["verified_fix", "avoid_failed_fix", "hypothesis_step"] = "hypothesis_step"
    evidence_ref: str = ""
    rationale: str = ""


class IncidentLLMOutput(BaseModel):
    summary: str = Field(..., min_length=1)
    possible_root_causes: list[str] = Field(default_factory=list)
    ranked_actions: list[RankedActionSchema] = Field(default_factory=list)
    failed_fix_warnings: list[str] = Field(default_factory=list)


def _is_groq_configured() -> bool:
    return bool(GROQ_API_KEY and GROQ_API_KEY != "your_groq_api_key")


def _is_gemini_configured() -> bool:
    return bool(GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key")


def _strip_code_fences(raw: str) -> str:
    """Remove optional markdown code fences around JSON responses."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


async def _call_groq_validated(
    system_prompt: str,
    user_payload: dict[str, Any],
    schema_cls: type[BaseModel],
    model: str = DEFAULT_MODEL,
) -> BaseModel | None:
    """Invoke Groq with bounded retries, tool-call guard, and Pydantic validation."""
    if not _is_groq_configured():
        return None

    client = AsyncGroq(api_key=GROQ_API_KEY, timeout=LLM_TIMEOUT_SECONDS)
    try:
        for attempt in range(1, MAX_LLM_RETRIES + 1):
            try:
                completion = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
                    ],
                    reasoning_effort=GROQ_REASONING_EFFORT,
                    temperature=0.2,
                    max_completion_tokens=1200,
                    response_format={"type": "json_object"},
                )
                message = completion.choices[0].message
                if getattr(message, "tool_calls", None):
                    logger.warning("Groq returned unexpected tool_calls on attempt %d", attempt)
                    continue

                raw = message.content
                if not raw:
                    logger.warning("Groq returned empty content on attempt %d", attempt)
                    continue

                parsed = json.loads(_strip_code_fences(raw))
                return schema_cls.model_validate(parsed)
            except (json.JSONDecodeError, ValidationError) as exc:
                logger.warning("Groq JSON/schema validation failed on attempt %d: %s", attempt, exc)
            except Exception as exc:
                logger.warning("Groq API call failed on attempt %d: %s", attempt, exc)
        return None
    finally:
        await client.close()


async def _call_gemini_validated(
    system_prompt: str,
    user_payload: dict[str, Any],
    schema_cls: type[BaseModel],
) -> BaseModel | None:
    """Invoke Google Gemini OpenAI-compatible chat endpoint with bounded retries and Pydantic validation."""
    if not _is_gemini_configured():
        return None

    url = f"{GEMINI_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {GEMINI_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": GEMINI_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ],
        "temperature": 0.2,
        "max_tokens": 1200,
        "response_format": {"type": "json_object"},
    }

    async with httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS) as client:
        for attempt in range(1, MAX_LLM_RETRIES + 1):
            try:
                resp = await client.post(url, headers=headers, json=body)
                resp.raise_for_status()
                data = resp.json()
                message = (data.get("choices") or [{}])[0].get("message") or {}
                if message.get("tool_calls"):
                    logger.warning("Gemini returned unexpected tool_calls on attempt %d", attempt)
                    continue

                raw = message.get("content")
                if not raw:
                    logger.warning("Gemini returned empty content on attempt %d", attempt)
                    continue

                parsed = json.loads(_strip_code_fences(raw))
                return schema_cls.model_validate(parsed)
            except (json.JSONDecodeError, ValidationError) as exc:
                logger.warning("Gemini JSON/schema validation failed on attempt %d: %s", attempt, exc)
            except Exception as exc:
                logger.warning("Gemini API call failed on attempt %d: %s", attempt, exc)
    return None


async def _call_llm_validated(
    system_prompt: str,
    user_payload: dict[str, Any],
    schema_cls: type[BaseModel],
) -> tuple[BaseModel | None, str]:
    """Try Groq primary, then Groq fast fallback, then Gemini, returning (model, provider_label)."""
    groq_res = await _call_groq_validated(system_prompt, user_payload, schema_cls, model=DEFAULT_MODEL)
    if groq_res is not None:
        return groq_res, "groq"

    if FAST_MODEL and FAST_MODEL != DEFAULT_MODEL:
        groq_fast_res = await _call_groq_validated(system_prompt, user_payload, schema_cls, model=FAST_MODEL)
        if groq_fast_res is not None:
            return groq_fast_res, "groq-fast"

    gemini_res = await _call_gemini_validated(system_prompt, user_payload, schema_cls)
    if gemini_res is not None:
        return gemini_res, "gemini"

    return None, "rule-fallback"


async def explain_deployment_risk(
    service: str,
    version: str,
    changes: list[str],
    risk_result: dict[str, Any],
    recalled_memories: list[dict[str, Any]],
    memory_enabled: bool,
    memory_available: bool,
) -> dict[str, Any]:
    """Generate grounded deployment risk explanation and What-If analysis."""
    payload = {
        "service": service,
        "version": version,
        "changes": changes,
        "memory_enabled": memory_enabled,
        "memory_available": memory_available,
        "deterministic_risk_score": risk_result["risk_score"],
        "deterministic_risk_level": risk_result["risk_level"],
        "evidence_quality": risk_result["evidence_quality"],
        "historical_evidence": risk_result["historical_evidence"],
        "failed_fix_warnings": risk_result["failed_fix_warnings"],
        "recalled_memories": [m.get("text", "") for m in recalled_memories[:6]],
    }

    validated, provider = await _call_llm_validated(DEPLOYMENT_SYSTEM_PROMPT, payload, DeploymentLLMOutput)
    if isinstance(validated, DeploymentLLMOutput):
        return {
            "summary": validated.summary,
            "recommendations": validated.recommendations,
            "what_if_comparison": validated.what_if_comparison.model_dump(),
            "learned_lesson": validated.learned_lesson,
            "reasoning_source": provider,
        }

    # Deterministic grounded fallback when no LLM key is configured or calls fail
    evidence = risk_result["historical_evidence"]
    failed_warnings = risk_result["failed_fix_warnings"]

    if not memory_enabled:
        return {
            "summary": (
                f"Memory is OFF for {service} ({version}). Without organizational history, "
                "assessment relies strictly on generic pre-deployment best practices."
            ),
            "recommendations": [
                f"Review configuration changes for {service}: {', '.join(changes) or 'general release'}",
                "Run staging integration and smoke tests before production rollout",
                "Monitor service latency and error rates after deployment",
            ],
            "what_if_comparison": {
                "if_similar_deployed_before": "Unknown — organizational memory retrieval is disabled.",
                "if_warnings_ignored": "Cannot warn about past deployment failures while Memory is OFF.",
                "what_prevented_failure": "No historical verified fixes surfaced without Hindsight.",
                "without_memory_blindspot": "Generic baseline misses service-specific past config outages.",
            },
            "learned_lesson": "",
            "reasoning_source": "rule-fallback",
        }

    if not memory_available:
        return {
            "summary": (
                f"Hindsight memory is currently unreachable for {service} ({version}). "
                "Showing baseline risk with no fabricated historical matches."
            ),
            "recommendations": [
                "Verify HINDSIGHT_API_KEY configuration in backend/.env to enable live memory recall",
                "Run staging validation and canary checks before approving deployment",
                "Require manual peer review for configuration changes",
            ],
            "what_if_comparison": {
                "if_similar_deployed_before": "Hindsight unavailable — historical lookup skipped.",
                "if_warnings_ignored": "Historical warning lookup unavailable.",
                "what_prevented_failure": "Verify past runbooks manually while memory service is offline.",
                "without_memory_blindspot": "Degraded mode cannot cross-reference prior incidents.",
            },
            "learned_lesson": "",
            "reasoning_source": "rule-fallback",
        }

    if not evidence:
        return {
            "summary": (
                f"No matching historical incidents were found in Hindsight for {service} ({version}). "
                "Insufficient historical evidence to elevate risk beyond baseline."
            ),
            "recommendations": [
                "Treat as novel change: run full integration and regression tests in staging",
                "Roll out via canary or gradual traffic shift with alerting enabled",
                "Confirm and record post-deployment outcome to expand organizational memory",
            ],
            "what_if_comparison": {
                "if_similar_deployed_before": "No matching prior deployment failures retrieved from Hindsight.",
                "if_warnings_ignored": "No historical failure precedent found for these exact changes.",
                "what_prevented_failure": "Standard staging verification and canary monitoring.",
                "without_memory_blindspot": "Memory confirmed absence of known prior incidents for this pattern.",
            },
            "learned_lesson": "No prior matching failure found; record outcome after release.",
            "reasoning_source": "rule-fallback",
        }

    matched_ids = ", ".join(item["incident_id"] for item in evidence)
    replay_lesson = risk_result["memory_replay"].get("learned_lesson") or "Apply verified configuration safeguard."
    recs = [
        f"Apply verified safeguard from {evidence[0]['incident_id']}: {replay_lesson}",
        f"Validate {service} configuration changes in staging under realistic load",
        "Require human approval sign-off and monitor P99 latency / error rate post-release",
    ]
    if failed_warnings:
        recs.append(f"Avoid previously failed remediation: {failed_warnings[0]}")

    return {
        "summary": (
            f"Elevated risk detected for {service} ({version}): Hindsight recalled {len(evidence)} "
            f"verified historical match(es) ({matched_ids}) involving similar configuration changes."
        ),
        "recommendations": recs,
        "what_if_comparison": {
            "if_similar_deployed_before": f"Previously triggered {matched_ids} on {service}.",
            "if_warnings_ignored": "Historical outages required emergency rollback or configuration hotfixes.",
            "what_prevented_failure": replay_lesson,
            "without_memory_blindspot": "With Memory OFF, generic advice misses these exact past failure modes.",
        },
        "learned_lesson": replay_lesson,
        "reasoning_source": "rule-fallback",
    }


async def explain_incident_investigation(
    service: str,
    severity: str,
    symptom: str,
    deployment: str | None,
    recalled_memories: list[dict[str, Any]],
    sqlite_incidents: list[dict[str, Any]],
    memory_enabled: bool,
    memory_available: bool,
) -> dict[str, Any]:
    """Generate grounded incident root-cause hypotheses and ranked investigation actions."""
    inc_by_id = {inc["incident_id"]: inc for inc in sqlite_incidents}
    matched_records: list[dict[str, Any]] = []
    failed_fix_warnings: list[str] = []

    if memory_enabled and recalled_memories:
        for mem in recalled_memories:
            meta = mem.get("metadata") or {}
            text = mem.get("text", "")
            inc_id = str(meta.get("incident_id") or mem.get("document_id") or "")
            if not inc_id:
                match = re.search(r"\bINC-[A-Z0-9-]+\b", text)
                if match:
                    inc_id = match.group(0)
            inc = inc_by_id.get(inc_id)
            if inc and not inc.get("verified", True):
                continue
            matched_records.append(
                {
                    "incident_id": inc_id or "MEM-RECORD",
                    "text": text,
                    "resolution": inc.get("resolution", "") if inc else "",
                    "outcome": inc.get("outcome", meta.get("outcome", "")) if inc else meta.get("outcome", ""),
                    "failed_attempts": inc.get("failed_attempts", []) if inc else [],
                }
            )
            if inc:
                for attempt in inc.get("failed_attempts") or []:
                    if attempt not in failed_fix_warnings:
                        failed_fix_warnings.append(attempt)

    payload = {
        "service": service,
        "severity": severity,
        "symptom": symptom,
        "deployment": deployment,
        "memory_enabled": memory_enabled,
        "memory_available": memory_available,
        "matched_historical_incidents": matched_records[:6],
        "failed_fix_warnings": failed_fix_warnings,
    }

    validated, provider = await _call_llm_validated(INCIDENT_SYSTEM_PROMPT, payload, IncidentLLMOutput)
    if isinstance(validated, IncidentLLMOutput):
        return {
            "summary": validated.summary,
            "possible_root_causes": validated.possible_root_causes,
            "ranked_actions": [act.model_dump() for act in validated.ranked_actions],
            "failed_fix_warnings": validated.failed_fix_warnings or failed_fix_warnings,
            "evidence_quality": "Strong" if len(matched_records) >= 2 else ("Moderate" if matched_records else "Insufficient"),
            "reasoning_source": provider,
        }

    # Grounded deterministic fallback when no LLM key is configured or calls fail
    if not memory_enabled or not memory_available or not matched_records:
        reason = (
            "Memory is OFF — showing generic baseline diagnostics."
            if not memory_enabled
            else ("Hindsight is unreachable — showing baseline diagnostics." if not memory_available else "No matching historical incidents retrieved from Hindsight.")
        )
        return {
            "summary": f"{reason} Investigate {service} logs, recent deployment diffs ({deployment or 'N/A'}), and dependency health.",
            "possible_root_causes": [
                f"Recent configuration or code regression in {deployment or service} (hypothesis)",
                f"Downstream resource saturation or timeout in {service} (hypothesis)",
            ],
            "ranked_actions": [
                {
                    "action": f"Inspect recent logs, metrics, and config diff for {deployment or service}",
                    "status": "hypothesis_step",
                    "evidence_ref": "Baseline SRE protocol",
                    "rationale": "No verified historical match available.",
                },
                {
                    "action": "Verify dependency connectivity (DB, cache, message broker) before rollback decision",
                    "status": "hypothesis_step",
                    "evidence_ref": "Baseline SRE protocol",
                    "rationale": "Isolates infra saturation from application regressions.",
                },
            ],
            "failed_fix_warnings": [],
            "evidence_quality": "Insufficient",
            "reasoning_source": "rule-fallback",
        }

    ranked_actions = []
    root_causes = []
    for rec in matched_records[:3]:
        inc_id = rec["incident_id"]
        if rec.get("resolution") and rec.get("outcome") == "success":
            ranked_actions.append(
                {
                    "action": rec["resolution"],
                    "status": "verified_fix",
                    "evidence_ref": inc_id,
                    "rationale": f"Verified fix from {inc_id} for {service}.",
                }
            )
        if rec.get("text"):
            for line in rec["text"].splitlines():
                if line.startswith("Root Cause:"):
                    rc = line.replace("Root Cause:", "").strip()
                    if rc and rc not in root_causes:
                        root_causes.append(f"{rc} (seen in {inc_id})")

    for warn in failed_fix_warnings[:2]:
        ranked_actions.append(
            {
                "action": f"DO NOT REPEAT: {warn}",
                "status": "avoid_failed_fix",
                "evidence_ref": matched_records[0]["incident_id"],
                "rationale": "Previously attempted fix failed or worsened the outage.",
            }
        )

    if not root_causes:
        root_causes = [f"Pattern matching historical incident {matched_records[0]['incident_id']}"]

    return {
        "summary": (
            f"Hindsight recalled {len(matched_records)} verified historical incident(s) matching {service} symptoms. "
            "Verified fixes are ranked above hypotheses, and previously failed fixes are flagged."
        ),
        "possible_root_causes": root_causes,
        "ranked_actions": ranked_actions,
        "failed_fix_warnings": failed_fix_warnings,
        "evidence_quality": "Strong" if len(matched_records) >= 2 else "Moderate",
        "reasoning_source": "rule-fallback",
    }
