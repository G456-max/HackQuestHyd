"""Automated unit and API tests for SentinelGuard AI backend."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402
from app.services.risk_service import evaluate_deployment_risk  # noqa: E402


SAMPLE_INCIDENTS = [
    {
        "incident_id": "INC-001",
        "service": "payment-service",
        "symptom": "Payment API latency spiked with Redis PoolExhaustedError",
        "root_cause": "Deployment payment-v2.0 lowered Redis max_connections from 100 to 20",
        "deployment": "payment-v2.0",
        "resolution": "Increased Redis max_connections back to 100",
        "failed_attempts": ["Restarted pods without changing pool limit"],
        "outcome": "success",
        "verified": True,
    },
    {
        "incident_id": "INC-017",
        "service": "global-infra",
        "symptom": "CDN static asset cache-control header missing max-age on SVG icons",
        "root_cause": "S3 upload script omitted Cache-Control flag",
        "deployment": "infra-assets-v1.2",
        "resolution": "Updated CI asset sync command",
        "failed_attempts": [],
        "outcome": "success",
        "verified": True,
    },
    {
        "incident_id": "INC-020",
        "service": "payment-service",
        "symptom": "Unverified latency investigation",
        "root_cause": "Hypothesis only",
        "deployment": "payment-v2.3",
        "resolution": "",
        "failed_attempts": [],
        "outcome": "unverified",
        "verified": False,
    },
]

SAMPLE_DEPLOYMENTS = [
    {
        "deployment_id": "DEP-001",
        "service": "payment-service",
        "version": "payment-v2.0",
        "changes": ["Reduced Redis max_connections from 100 to 20"],
        "outcome": "incident_triggered",
        "linked_incident_id": "INC-001",
    }
]


class TestRiskScoring(unittest.TestCase):
    def test_memory_off_returns_baseline_insufficient(self):
        res = evaluate_deployment_risk(
            service="payment-service",
            version="payment-v2.4",
            changes=["Redis connection pool configuration"],
            recalled_memories=[{"document_id": "INC-001", "text": "Redis pool", "metadata": {"incident_id": "INC-001", "service": "payment-service", "outcome": "success"}}],
            sqlite_incidents=SAMPLE_INCIDENTS,
            sqlite_deployments=SAMPLE_DEPLOYMENTS,
            memory_enabled=False,
        )
        self.assertEqual(res["risk_score"], 25)
        self.assertEqual(res["evidence_quality"], "Insufficient")
        self.assertEqual(res["historical_evidence"], [])
        self.assertFalse(res["memory_replay"]["available"])

    def test_memory_on_matches_verified_incident_and_builds_replay(self):
        recalled = [
            {
                "document_id": "INC-001",
                "text": "Service: payment-service\nSymptom: Redis PoolExhaustedError\nRoot Cause: Redis max_connections lowered",
                "metadata": {"incident_id": "INC-001", "service": "payment-service", "outcome": "success"},
            },
            {
                "document_id": "INC-020",
                "text": "Service: payment-service\nSymptom: Unverified latency investigation",
                "metadata": {"incident_id": "INC-020", "service": "payment-service", "outcome": "unverified"},
            },
        ]
        res = evaluate_deployment_risk(
            service="payment-service",
            version="payment-v2.4",
            changes=["Redis max_connections pool configuration"],
            recalled_memories=recalled,
            sqlite_incidents=SAMPLE_INCIDENTS,
            sqlite_deployments=SAMPLE_DEPLOYMENTS,
            memory_enabled=True,
        )
        self.assertGreaterEqual(res["risk_score"], 60)
        self.assertEqual(len(res["historical_evidence"]), 1)
        self.assertEqual(res["historical_evidence"][0]["incident_id"], "INC-001")
        self.assertIn("Restarted pods without changing pool limit", res["failed_fix_warnings"])
        self.assertTrue(res["memory_replay"]["available"])
        self.assertEqual(res["memory_replay"]["matched_incident_id"], "INC-001")

    def test_unrelated_memory_is_filtered_out(self):
        unrelated_recall = [
            {
                "document_id": "INC-017",
                "text": "Service: global-infra\nSymptom: CDN static asset cache-control header missing max-age on SVG icons",
                "metadata": {"incident_id": "INC-017", "service": "global-infra", "outcome": "success"},
            }
        ]
        res = evaluate_deployment_risk(
            service="payment-service",
            version="payment-v2.4",
            changes=["Redis connection pool tuning"],
            recalled_memories=unrelated_recall,
            sqlite_incidents=SAMPLE_INCIDENTS,
            sqlite_deployments=SAMPLE_DEPLOYMENTS,
            memory_enabled=True,
        )
        self.assertEqual(res["risk_score"], 25)
        self.assertEqual(res["historical_evidence"], [])
        self.assertEqual(res["evidence_quality"], "Insufficient")


class TestFastAPIEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_ctx = TestClient(app)
        cls.client = cls.client_ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)

    def test_health_and_dashboard(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        dash = self.client.get("/api/dashboard")
        self.assertEqual(dash.status_code, 200)
        data = dash.json()
        self.assertGreaterEqual(data["metrics"]["total_incidents"], 20)
        self.assertGreaterEqual(data["metrics"]["total_deployments"], 10)

    def test_memory_toggle_comparison_with_mocked_hindsight(self):
        mocked_recall = {
            "ok": True,
            "memory_available": True,
            "count": 1,
            "results": [
                {
                    "id": "mem-1",
                    "type": "world",
                    "text": "Incident ID: INC-001\nService: payment-service\nSymptom: Redis PoolExhaustedError\nRoot Cause: Redis max_connections reduced",
                    "document_id": "INC-001",
                    "metadata": {"incident_id": "INC-001", "service": "payment-service", "outcome": "success"},
                    "tags": ["payment-service"],
                }
            ],
            "error": None,
        }
        with patch("app.services.deployment_service.memory_service.recall_memories", new=AsyncMock(return_value=mocked_recall)):
            resp = self.client.post(
                "/api/demo/memory-toggle",
                json={
                    "service": "payment-service",
                    "version": "payment-v2.4",
                    "changes": ["Redis max_connections pool configuration"],
                    "memory_enabled": True,
                },
            )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["memory_off"]["risk_score"], 25)
        self.assertEqual(body["memory_off"]["memories_used_count"], 0)
        self.assertGreater(body["memory_on"]["risk_score"], body["memory_off"]["risk_score"])
        self.assertEqual(body["memory_on"]["memories_used_count"], 1)
        self.assertTrue(body["memory_on"]["memory_replay"]["available"])

    def test_simulate_and_resolve_incident_lifecycle(self):
        mocked_empty_recall = {"ok": False, "memory_available": False, "count": 0, "results": [], "error": "Offline test"}
        mocked_retain = {"ok": True, "memory_available": True, "bank_id": "sentinelguard-demo", "items_count": 1, "error": None}

        with patch("app.services.incident_service.memory_service.recall_memories", new=AsyncMock(return_value=mocked_empty_recall)):
            sim_resp = self.client.post(
                "/api/incidents/simulate",
                json={
                    "service": "order-service",
                    "severity": "high",
                    "symptom": "Kafka consumer lag spike on order fulfillment",
                    "deployment": "order-v2.1",
                    "memory_enabled": True,
                },
            )
        self.assertEqual(sim_resp.status_code, 200)
        sim_data = sim_resp.json()
        inc_id = sim_data["incident_id"]
        self.assertEqual(sim_data["status"], "investigating")
        self.assertFalse(sim_data["memory_available"])

        with patch("app.services.incident_service.memory_service.retain_incident", new=AsyncMock(return_value=mocked_retain)):
            res_resp = self.client.post(
                f"/api/incidents/{inc_id}/resolve",
                json={
                    "root_cause": "max.poll.records too high",
                    "resolution": "Reduced max.poll.records to 250",
                    "outcome": "success",
                    "verification": "Consumer lag cleared to 0",
                    "verified": True,
                    "failed_attempts": ["Added extra consumer pods beyond partition count"],
                },
            )
        self.assertEqual(res_resp.status_code, 200)
        res_data = res_resp.json()
        self.assertEqual(res_data["status"], "resolved")
        self.assertTrue(res_data["verified"])
        self.assertTrue(res_data["retained_in_memory"])

        # Clean up test incident from demo SQLite DB
        from app.models.database import SessionLocal
        from app.models.incident import IncidentRecord

        db = SessionLocal()
        try:
            db.query(IncidentRecord).filter_by(incident_id=inc_id).delete()
            db.commit()
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
