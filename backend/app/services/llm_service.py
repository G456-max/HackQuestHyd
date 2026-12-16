"""Async Groq LLM reasoning service for SentinelGuard AI."""

from __future__ import annotations

import json
import logging
from typing import Any

from groq import AsyncGroq

from app.core.config import DEFAULT_MODEL, GROQ_API_KEY, GROQ_REASONING_EFFORT
from app.core.prompts import DEPLOYMENT_SYSTEM_PROMPT, INCIDENT_SYSTEM_PROMPT

logger = logging.getLogger(__name__)


def _is_groq_configured() -> bool:
    return bool(GROQ_API_KEY and GROQ_API_KEY != "your_groq_api_key")


async def _call_groq_json(system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any] | None:
    """Invoke Groq openai/gpt-oss-120b with JSON output, returning None on failure or unconfigured key."""
    if not _is_groq_configured():
        return None

    client = AsyncGroq(api_key=GROQ_API_KEY, timeout=30.0)
    try:
        completion = await client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            reasoning_effort=GROQ_REASONING_EFFORT,
            temperature=0.2,
            max_completion_tokens=1200,
            response_format={"type": "json_object"},
        )
        raw = completion.choices[0].message.content or "{}"
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
        return None
    except Exception as exc:
        logger.warning("Groq completion failed: %s", exc)
        return None
    finally:
        await client.close()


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

    ai_json = await _call_groq_json(DEPLOYMENT_SYSTEM_PROMPT, payload)
    if ai_json:
        return {
            "summary": str(ai_json.get("summary", "")),
            "recommendations": [str(r) for r in (ai_json.get("recommendations") or [])],
            "what_if_comparison": {
                str(k): str(v) for k, v in (ai_json.get("what_if_comparison") or {}).items()
            },
            "learned_lesson": str(ai_json.get("learned_lesson", "")),
            "reasoning_source": "groq",
        }

    # Deterministic grounded fallback when Groq key is unset or unavailable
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
            inc_id = str(meta.get("incident_id") or mem.get("document_id") or "")
            inc = inc_by_id.get(inc_id)
            if inc and not inc.get("verified", True):
                continue
            matched_records.append(
                {
                    "incident_id": inc_id or "MEM-RECORD",
                    "text": mem.get("text", ""),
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

    ai_json = await _call_groq_json(INCIDENT_SYSTEM_PROMPT, payload)
    if ai_json:
        ranked_actions = []
        for act in ai_json.get("ranked_actions") or []:
            if isinstance(act, dict):
                ranked_actions.append(
                    {
                        "action": str(act.get("action", "")),
                        "status": str(act.get("status", "hypothesis_step")),
                        "evidence_ref": str(act.get("evidence_ref", "")),
                        "rationale": str(act.get("rationale", "")),
                    }
                )
        return {
            "summary": str(ai_json.get("summary", "")),
            "possible_root_causes": [str(c) for c in (ai_json.get("possible_root_causes") or [])],
            "ranked_actions": ranked_actions,
            "failed_fix_warnings": [str(w) for w in (ai_json.get("failed_fix_warnings") or failed_fix_warnings)],
            "evidence_quality": "Strong" if len(matched_records) >= 2 else ("Moderate" if matched_records else "Insufficient"),
            "reasoning_source": "groq",
        }

    # Grounded deterministic fallback when Groq is unavailable or unconfigured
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
