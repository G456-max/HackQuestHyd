"""Resilient asynchronous Hindsight Cloud memory wrapper for SentinelGuard AI."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from hindsight_client import Hindsight

from app.core.config import HINDSIGHT_API_KEY, HINDSIGHT_BANK_ID, HINDSIGHT_BASE_URL

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 30.0


def _is_configured() -> bool:
    """Return True if a non-placeholder Hindsight API key is configured."""
    return bool(HINDSIGHT_API_KEY and HINDSIGHT_API_KEY != "your_hindsight_api_key")


def _build_client() -> Hindsight:
    """Create a configured Hindsight SDK client."""
    return Hindsight(
        base_url=HINDSIGHT_BASE_URL,
        api_key=HINDSIGHT_API_KEY,
        timeout=DEFAULT_TIMEOUT_SECONDS,
    )


class MemoryService:
    """Async wrapper around Hindsight with graceful timeout, error, and empty-result handling."""

    def __init__(self, bank_id: str | None = None, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> None:
        self.bank_id = bank_id or HINDSIGHT_BANK_ID
        self.timeout = timeout
        self._client: Hindsight | None = None

    def _get_client(self) -> Hindsight | None:
        if not _is_configured():
            return None
        if self._client is None:
            self._client = _build_client()
        return self._client

    async def close(self) -> None:
        """Close the underlying Hindsight HTTP client if initialized."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def initialize_bank(self) -> dict[str, Any]:
        """Idempotently ensure the SentinelGuard organizational memory bank exists."""
        client = self._get_client()
        if client is None:
            return {
                "ok": False,
                "memory_available": False,
                "error": "HINDSIGHT_API_KEY is missing or still set to placeholder.",
            }

        try:
            response = await asyncio.wait_for(
                client.acreate_bank(
                    bank_id=self.bank_id,
                    name="SentinelGuard Organizational Memory",
                    mission=(
                        "Store verified production incident post-mortems, deployment outcomes, "
                        "successful fixes, and failed fixes to prevent recurring outages."
                    ),
                ),
                timeout=self.timeout,
            )
            return {
                "ok": True,
                "memory_available": True,
                "bank_id": self.bank_id,
                "detail": str(getattr(response, "name", self.bank_id)),
                "error": None,
            }
        except Exception as exc:
            message = str(exc)
            if "already exists" in message.lower() or "409" in message:
                return {
                    "ok": True,
                    "memory_available": True,
                    "bank_id": self.bank_id,
                    "detail": "Bank already exists",
                    "error": None,
                }
            logger.warning("Hindsight initialize_bank failed: %s", exc)
            return {
                "ok": False,
                "memory_available": False,
                "bank_id": self.bank_id,
                "error": message,
            }

    async def retain_incident(self, incident: dict[str, Any]) -> dict[str, Any]:
        """Retain a compressed, verified incident post-mortem lesson in Hindsight."""
        client = self._get_client()
        if client is None:
            return {
                "ok": False,
                "memory_available": False,
                "error": "HINDSIGHT_API_KEY is missing or still set to placeholder.",
            }

        outcome = str(incident.get("outcome", "unverified"))
        verified = bool(incident.get("verified", outcome in {"success", "failed_fix"}))
        if not verified:
            return {
                "ok": False,
                "memory_available": True,
                "skipped": True,
                "error": "Unverified investigations are kept as hypotheses and not retained as verified fixes.",
            }

        incident_id = str(incident["incident_id"])
        service = str(incident["service"])
        memory_content = (
            f"Incident ID: {incident_id}\n"
            f"Service: {service}\n"
            f"Symptom: {incident.get('symptom', '')}\n"
            f"Root Cause: {incident.get('root_cause', '')}\n"
            f"Deployment: {incident.get('deployment', 'N/A')}\n"
            f"Resolution: {incident.get('resolution', '')}\n"
            f"Outcome: {outcome}\n"
            f"Verification: {incident.get('verification', '')}"
        )

        metadata = {
            "incident_id": incident_id,
            "service": service,
            "outcome": outcome,
            "deployment": str(incident.get("deployment", "")),
        }
        tags = [service, f"outcome:{outcome}"]

        try:
            response = await asyncio.wait_for(
                client.aretain(
                    bank_id=self.bank_id,
                    content=memory_content,
                    context="Verified production incident post-mortem",
                    document_id=incident_id,
                    metadata=metadata,
                    tags=tags,
                ),
                timeout=self.timeout,
            )
            return {
                "ok": bool(getattr(response, "success", True)),
                "memory_available": True,
                "bank_id": getattr(response, "bank_id", self.bank_id),
                "items_count": getattr(response, "items_count", 1),
                "operation_id": getattr(response, "operation_id", None),
                "error": None,
            }
        except Exception as exc:
            logger.warning("Hindsight retain_incident failed for %s: %s", incident_id, exc)
            return {
                "ok": False,
                "memory_available": False,
                "error": str(exc),
            }

    async def recall_memories(
        self,
        query: str,
        service: str | None = None,
        budget: str = "mid",
    ) -> dict[str, Any]:
        """Recall relevant historical incidents and deployment lessons from Hindsight."""
        client = self._get_client()
        if client is None:
            return {
                "ok": False,
                "memory_available": False,
                "results": [],
                "count": 0,
                "error": "HINDSIGHT_API_KEY is missing or still set to placeholder.",
            }

        tags = [service] if service else None
        try:
            response = await asyncio.wait_for(
                client.arecall(
                    bank_id=self.bank_id,
                    query=query,
                    budget=budget,
                    tags=tags,
                    tags_match="any",
                ),
                timeout=self.timeout,
            )
            formatted: list[dict[str, Any]] = []
            for item in getattr(response, "results", []) or []:
                formatted.append(
                    {
                        "id": getattr(item, "id", None),
                        "type": getattr(item, "type", None),
                        "text": getattr(item, "text", ""),
                        "context": getattr(item, "context", None),
                        "document_id": getattr(item, "document_id", None),
                        "metadata": getattr(item, "metadata", None) or {},
                        "tags": getattr(item, "tags", None) or [],
                        "scores": getattr(item, "scores", None),
                    }
                )
            return {
                "ok": True,
                "memory_available": True,
                "results": formatted,
                "count": len(formatted),
                "error": None,
            }
        except Exception as exc:
            logger.warning("Hindsight recall_memories failed: %s", exc)
            return {
                "ok": False,
                "memory_available": False,
                "results": [],
                "count": 0,
                "error": str(exc),
            }

    async def reflect_patterns(
        self,
        query: str | None = None,
        budget: str = "high",
    ) -> dict[str, Any]:
        """Run on-demand pattern synthesis across stored organizational memories."""
        client = self._get_client()
        if client is None:
            return {
                "ok": False,
                "memory_available": False,
                "analysis": "",
                "based_on": [],
                "error": "HINDSIGHT_API_KEY is missing or still set to placeholder.",
            }

        reflect_query = query or (
            "Analyze our historical deployments and incidents. Identify:\n"
            "1. Repeated root causes.\n"
            "2. Services with recurring failures.\n"
            "3. Deployment patterns associated with incidents.\n"
            "4. Fixes that repeatedly succeeded.\n"
            "5. Fixes that failed.\n"
            "6. Preventive recommendations.\n"
            "Distinguish observed evidence from hypotheses."
        )

        try:
            response = await asyncio.wait_for(
                client.areflect(
                    bank_id=self.bank_id,
                    query=reflect_query,
                    budget=budget,
                    include_facts=True,
                ),
                timeout=self.timeout,
            )
            raw_sources = getattr(response, "based_on", None) or []
            return {
                "ok": True,
                "memory_available": True,
                "analysis": getattr(response, "text", ""),
                "based_on": [str(src) for src in raw_sources],
                "error": None,
            }
        except Exception as exc:
            logger.warning("Hindsight reflect_patterns failed: %s", exc)
            return {
                "ok": False,
                "memory_available": False,
                "analysis": "",
                "based_on": [],
                "error": str(exc),
            }


memory_service = MemoryService()
