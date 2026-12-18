"""Deterministic, documented rule-based risk scoring and Memory Replay builder."""

from __future__ import annotations

import re
from typing import Any

BASELINE_SCORE = 25
MIN_SCORE = 10
MAX_SCORE = 95

STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "after", "under",
    "service", "deployment", "config", "configuration", "update", "updated", "change", "changed",
}


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9_.-]+", text.lower())
    return {t for t in tokens if len(t) >= 3 and t not in STOPWORDS}


def score_to_level(score: int) -> str:
    """Map deterministic numeric risk score to categorical risk level."""
    if score >= 80:
        return "CRITICAL"
    if score >= 60:
        return "HIGH"
    if score >= 35:
        return "MODERATE"
    return "LOW"


def evaluate_deployment_risk(
    service: str,
    version: str,
    changes: list[str],
    recalled_memories: list[dict[str, Any]],
    sqlite_incidents: list[dict[str, Any]],
    sqlite_deployments: list[dict[str, Any]],
    memory_enabled: bool,
) -> dict[str, Any]:
    """
    Calculate deterministic deployment risk score + evidence + Deployment Memory Replay.

    Scoring Rules:
    - Baseline: 25 (when Memory OFF or no matching verified memories)
    - Each verified matching failure/incident: +25 (capped at +55 total incident contribution)
    - Previously failed fix warning present: +10
    - Verified clean matching deployment: -10
    - Unverified investigations: +0 (excluded from confirmed evidence)
    - Score clamped to [10, 95]
    """
    if not memory_enabled or not recalled_memories:
        return {
            "risk_score": BASELINE_SCORE,
            "risk_level": score_to_level(BASELINE_SCORE),
            "evidence_quality": "Insufficient",
            "historical_evidence": [],
            "failed_fix_warnings": [],
            "memory_replay": {
                "available": False,
                "matched_deployment": None,
                "matched_incident_id": None,
                "previous_timeline": [],
                "current_timeline": [],
                "learned_lesson": "",
            },
        }

    query_tokens = _tokenize(" ".join([service, version, *changes]))
    verified_failures = 0
    clean_matches = 0
    failed_fix_warnings: list[str] = []
    historical_evidence: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    # Index operational SQLite incidents by ID for cross-referencing verification status & failed attempts
    inc_by_id = {inc["incident_id"]: inc for inc in sqlite_incidents}

    for mem in recalled_memories:
        text = mem.get("text", "")
        meta = mem.get("metadata") or {}
        inc_id = str(meta.get("incident_id") or mem.get("document_id") or "")
        if not inc_id:
            match = re.search(r"\bINC-[A-Z0-9-]+\b", text)
            if match:
                inc_id = match.group(0)
        mem_tokens = _tokenize(text)
        overlap = query_tokens & mem_tokens
        same_service = service.lower() in text.lower() or meta.get("service") == service

        # Filter out unrelated memories when token overlap and service match are absent
        if not same_service and len(overlap) < 2:
            continue

        inc_record = inc_by_id.get(inc_id)
        is_verified = True
        outcome = str(meta.get("outcome", "")).lower()
        if not outcome and text:
            outcome_match = re.search(r"Outcome:\s*(success|failed_fix|unverified)", text, re.IGNORECASE)
            if outcome_match:
                outcome = outcome_match.group(1).lower()
        if inc_record is not None:
            is_verified = bool(inc_record.get("verified", True))
            outcome = str(inc_record.get("outcome", outcome)).lower()
            for attempt in inc_record.get("failed_attempts") or []:
                if attempt not in failed_fix_warnings:
                    failed_fix_warnings.append(attempt)

        if "unverified" in outcome or not is_verified:
            # Do not elevate confirmed risk score using unverified hypotheses
            continue

        if inc_id and inc_id in seen_ids:
            continue
        if inc_id:
            seen_ids.add(inc_id)

        reason_terms = sorted(overlap)[:4]
        similarity_reason = (
            f"Shared {', '.join(reason_terms)}"
            if reason_terms
            else f"Service history match ({service})"
        )

        if outcome in {"success", "failed_fix"}:
            verified_failures += 1
            prev_outcome = (
                "Previous failed fix recorded"
                if outcome == "failed_fix"
                else "Caused incident (verified resolution available)"
            )
            historical_evidence.append(
                {
                    "incident_id": inc_id or "MEM-RECORD",
                    "similarity_reason": similarity_reason,
                    "previous_outcome": prev_outcome,
                    "source_text": text,
                    "verified": True,
                }
            )

    # Check matching clean deployments for same service & change overlap
    for dep in sqlite_deployments:
        if dep.get("service") != service:
            continue
        dep_tokens = _tokenize(" ".join(dep.get("changes") or []))
        if dep.get("outcome") == "clean" and len(query_tokens & dep_tokens) >= 2:
            clean_matches += 1

    incident_delta = min(verified_failures * 25, 55)
    failed_fix_delta = 10 if failed_fix_warnings else 0
    clean_delta = min(clean_matches * 10, 15)

    raw_score = BASELINE_SCORE + incident_delta + failed_fix_delta - clean_delta
    risk_score = max(MIN_SCORE, min(MAX_SCORE, raw_score))

    if len(historical_evidence) >= 2:
        evidence_quality = "Strong"
    elif len(historical_evidence) == 1:
        evidence_quality = "Moderate"
    else:
        evidence_quality = "Insufficient"

    replay = build_memory_replay(
        service=service,
        version=version,
        changes=changes,
        historical_evidence=historical_evidence,
        sqlite_incidents=sqlite_incidents,
        sqlite_deployments=sqlite_deployments,
    )

    return {
        "risk_score": risk_score,
        "risk_level": score_to_level(risk_score),
        "evidence_quality": evidence_quality,
        "historical_evidence": historical_evidence,
        "failed_fix_warnings": failed_fix_warnings,
        "memory_replay": replay,
    }


def build_memory_replay(
    service: str,
    version: str,
    changes: list[str],
    historical_evidence: list[dict[str, Any]],
    sqlite_incidents: list[dict[str, Any]],
    sqlite_deployments: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build side-by-side Deployment Memory Replay timelines from matched history."""
    if not historical_evidence:
        return {
            "available": False,
            "matched_deployment": None,
            "matched_incident_id": None,
            "previous_timeline": [],
            "current_timeline": [],
            "learned_lesson": "",
        }

    primary_id = historical_evidence[0]["incident_id"]
    matched_inc = next((i for i in sqlite_incidents if i["incident_id"] == primary_id), None)
    matched_dep_ver = matched_inc.get("deployment") if matched_inc else None
    matched_dep = next(
        (d for d in sqlite_deployments if d.get("linked_incident_id") == primary_id or d.get("version") == matched_dep_ver),
        None,
    )

    prev_changes = ", ".join(matched_dep.get("changes", [])) if matched_dep else (matched_inc.get("root_cause", "") if matched_inc else "Similar configuration change")
    symptom = matched_inc.get("symptom", "Production incident occurred") if matched_inc else "Production outage recorded"
    resolution = matched_inc.get("resolution", "Verified remediation applied") if matched_inc else "Verified fix retained"

    failed_attempts = matched_inc.get("failed_attempts") or [] if matched_inc else []

    previous_timeline = [
        {
            "step": "Configuration Changed",
            "status": "warning",
            "detail": f"{matched_dep_ver or 'Previous release'}: {prev_changes}",
        },
        {
            "step": "Incident Occurred",
            "status": "failed",
            "detail": f"{primary_id}: {symptom}",
        },
        {
            "step": "Investigation Required",
            "status": "warning",
            "detail": matched_inc.get("root_cause", "Root cause identified during incident response") if matched_inc else "Root cause traced to config change",
        },
    ]
    if failed_attempts:
        previous_timeline.append(
            {
                "step": "Failed Fix Attempted",
                "status": "failed",
                "detail": f"Did not resolve: {failed_attempts[0]}",
            }
        )
    previous_timeline.append(
        {
            "step": "Resolution Confirmed",
            "status": "resolved",
            "detail": resolution,
        }
    )

    current_timeline = [
        {
            "step": "Historical Memory Retrieved",
            "status": "memory",
            "detail": f"Hindsight matched {len(historical_evidence)} verified record(s), anchored on {primary_id}.",
        },
        {
            "step": "Risk Explained",
            "status": "warning",
            "detail": f"Proposed {version} ({', '.join(changes) or service}) shares change pattern with {matched_dep_ver or primary_id}.",
        },
        {
            "step": "Precautions Suggested",
            "status": "action",
            "detail": f"Apply verified safeguard before rollout: {resolution}",
        },
        {
            "step": "Engineer Reviews Deployment",
            "status": "approval",
            "detail": "Human approval gate active — verify checks before releasing.",
        },
    ]

    return {
        "available": True,
        "matched_deployment": matched_dep_ver,
        "matched_incident_id": primary_id,
        "previous_timeline": previous_timeline,
        "current_timeline": current_timeline,
        "learned_lesson": resolution,
    }
