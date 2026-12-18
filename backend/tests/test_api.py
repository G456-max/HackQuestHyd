"""Automated unit and API tests for SentinelGuard AI backend."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402
from app.models.database import SessionLocal  # noqa: E402
from app.models.deployment import DeploymentRecord  # noqa: E402
from app.models.incident import IncidentRecord  # noqa: E402
from app.services.llm_service import DeploymentLLMOutput, _call_groq_validated, _call_llm_validated  # noqa: E402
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

    def test_regex_recovers_incident_id_when_metadata_empty(self):
        recalled = [
            {
                "document_id": None,
                "text": "Incident ID: INC-001 on payment-service failed with Redis PoolExhaustedError",
                "metadata": {},
            }
        ]
        res = evaluate_deployment_risk(
            service="payment-service",
            version="payment-v2.5",
            changes=["Redis pool tuning"],
            recalled_memories=recalled,
            sqlite_incidents=SAMPLE_INCIDENTS,
            sqlite_deployments=SAMPLE_DEPLOYMENTS,
            memory_enabled=True,
        )
        self.assertEqual(len(res["historical_evidence"]), 1)
        self.assertEqual(res["historical_evidence"][0]["incident_id"], "INC-001")
        self.assertIn("Restarted pods without changing pool limit", res["failed_fix_warnings"])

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


class TestLLMValidationAndRetries(unittest.IsolatedAsyncioTestCase):
    async def test_llm_retries_invalid_json_and_validates_schema(self):
        bad_msg = SimpleNamespace(content="{not valid json", tool_calls=None)
        good_payload = {
            "summary": "Verified risk match found.",
            "recommendations": ["Check Redis max_connections"],
            "what_if_comparison": {
                "if_similar_deployed_before": "Triggered INC-001",
                "if_warnings_ignored": "Outage occurred",
                "what_prevented_failure": "Restored pool cap",
                "without_memory_blindspot": "Missed pool regression",
            },
            "learned_lesson": "Keep max_connections >= 100",
        }
        good_msg = SimpleNamespace(content=json.dumps(good_payload), tool_calls=None)

        mock_create = AsyncMock(
            side_effect=[
                SimpleNamespace(choices=[SimpleNamespace(message=bad_msg)]),
                SimpleNamespace(choices=[SimpleNamespace(message=good_msg)]),
            ]
        )
        mock_client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=mock_create)),
            close=AsyncMock(),
        )

        with (
            patch("app.services.llm_service._is_groq_configured", return_value=True),
            patch("app.services.llm_service.AsyncGroq", return_value=mock_client),
        ):
            result = await _call_groq_validated("sys", {"k": "v"}, DeploymentLLMOutput)

        self.assertIsInstance(result, DeploymentLLMOutput)
        self.assertEqual(mock_create.await_count, 2)
        self.assertEqual(result.summary, "Verified risk match found.")

    async def test_llm_rejects_unexpected_tool_calls_and_falls_back(self):
        tool_msg = SimpleNamespace(content=None, tool_calls=[{"id": "call_1"}])
        mock_create = AsyncMock(
            return_value=SimpleNamespace(choices=[SimpleNamespace(message=tool_msg)])
        )
        mock_client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=mock_create)),
            close=AsyncMock(),
        )

        with (
            patch("app.services.llm_service._is_groq_configured", return_value=True),
            patch("app.services.llm_service.AsyncGroq", return_value=mock_client),
        ):
            result = await _call_groq_validated("sys", {"k": "v"}, DeploymentLLMOutput)

        self.assertIsNone(result)
        self.assertEqual(mock_create.await_count, 2)

    async def test_gemini_provider_validates_schema_and_sets_source(self):
        good_payload = {
            "summary": "Gemini grounded summary.",
            "recommendations": ["Review Redis max_connections"],
            "what_if_comparison": {
                "if_similar_deployed_before": "Matched INC-001",
                "if_warnings_ignored": "Latency spike",
                "what_prevented_failure": "Restored pool cap",
                "without_memory_blindspot": "Missed config history",
            },
            "learned_lesson": "Keep max_connections >= 100",
        }
        fake_resp = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": json.dumps(good_payload)}}]},
        )
        fake_client = MagicMock()
        fake_client.post = AsyncMock(return_value=fake_resp)
        fake_client.__aenter__ = AsyncMock(return_value=fake_client)
        fake_client.__aexit__ = AsyncMock(return_value=False)

        with (
            patch("app.services.llm_service._is_groq_configured", return_value=False),
            patch("app.services.llm_service._is_gemini_configured", return_value=True),
            patch("app.services.llm_service.httpx.AsyncClient", return_value=fake_client),
        ):
            result, provider = await _call_llm_validated("sys", {"k": "v"}, DeploymentLLMOutput)

        self.assertIsInstance(result, DeploymentLLMOutput)
        self.assertEqual(provider, "gemini")
        self.assertEqual(result.summary, "Gemini grounded summary.")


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

    def test_multi_interaction_learning_curve(self):
        # 1. Before lesson: novel deployment has no matching history -> baseline 25
        empty_recall = {"ok": True, "memory_available": True, "count": 0, "results": [], "error": None}
        with patch("app.services.deployment_service.memory_service.recall_memories", new=AsyncMock(return_value=empty_recall)):
            before_resp = self.client.post(
                "/api/deployments/analyze",
                json={
                    "service": "order-service",
                    "version": "order-v9.1",
                    "changes": ["Enable experimental zstd batch compression"],
                    "memory_enabled": True,
                    "save_record": False,
                },
            )
        self.assertEqual(before_resp.status_code, 200)
        self.assertEqual(before_resp.json()["risk_score"], 25)
        self.assertEqual(before_resp.json()["evidence_quality"], "Insufficient")

        # 2. Simulate incident and confirm verified resolution -> aretain()
        retained_store = []

        async def fake_retain(incident):
            retained_store.append(incident)
            return {"ok": True, "memory_available": True, "bank_id": "sentinelguard-demo", "items_count": 1, "error": None}

        with patch("app.services.incident_service.memory_service.recall_memories", new=AsyncMock(return_value=empty_recall)):
            sim_resp = self.client.post(
                "/api/incidents/simulate",
                json={
                    "service": "order-service",
                    "severity": "high",
                    "symptom": "Worker crash after enabling zstd batch compression",
                    "deployment": "order-v9.1",
                    "memory_enabled": True,
                },
            )
        self.assertEqual(sim_resp.status_code, 200)
        inc_id = sim_resp.json()["incident_id"]

        with patch("app.services.incident_service.memory_service.retain_incident", side_effect=fake_retain):
            res_resp = self.client.post(
                f"/api/incidents/{inc_id}/resolve",
                json={
                    "root_cause": "Experimental zstd batch compression exceeded worker memory cap",
                    "resolution": "Disable zstd batch compression and cap payload chunking",
                    "outcome": "success",
                    "verification": "Order worker RSS stabilized at 380MB",
                    "verified": True,
                    "failed_attempts": ["Doubled pod CPU request without disabling zstd"],
                },
            )
        self.assertEqual(res_resp.status_code, 200)
        self.assertTrue(res_resp.json()["retained_in_memory"])
        self.assertEqual(len(retained_store), 1)

        # 3. After lesson: re-analyze similar deployment -> recalls newly retained incident
        learned_recall = {
            "ok": True,
            "memory_available": True,
            "count": 1,
            "results": [
                {
                    "id": "mem-learned",
                    "type": "world",
                    "text": (
                        f"Incident ID: {inc_id}\nService: order-service\n"
                        "Symptom: Worker crash after enabling zstd batch compression\n"
                        "Root Cause: Experimental zstd batch compression exceeded worker memory cap"
                    ),
                    "document_id": inc_id,
                    "metadata": {"incident_id": inc_id, "service": "order-service", "outcome": "success"},
                    "tags": ["order-service"],
                }
            ],
            "error": None,
        }
        with patch("app.services.deployment_service.memory_service.recall_memories", new=AsyncMock(return_value=learned_recall)):
            after_resp = self.client.post(
                "/api/deployments/analyze",
                json={
                    "service": "order-service",
                    "version": "order-v9.2",
                    "changes": ["Enable experimental zstd batch compression"],
                    "memory_enabled": True,
                    "save_record": False,
                },
            )
        self.assertEqual(after_resp.status_code, 200)
        after_data = after_resp.json()
        self.assertGreater(after_data["risk_score"], before_resp.json()["risk_score"])
        self.assertEqual(after_data["historical_evidence"][0]["incident_id"], inc_id)
        self.assertTrue(after_data["memory_replay"]["available"])

        # Clean up synthetic test incident from SQLite
        db = SessionLocal()
        try:
            db.query(IncidentRecord).filter_by(incident_id=inc_id).delete()
            db.query(DeploymentRecord).filter_by(version="order-v9.1").delete()
            db.commit()
        finally:
            db.close()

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

        db = SessionLocal()
        try:
            db.query(IncidentRecord).filter_by(incident_id=inc_id).delete()
            db.commit()
        finally:
            db.close()

    def test_outcome_regex_fallback_and_replay_failed_fix_step(self):
        recalled = [
            {
                "document_id": None,
                "text": (
                    "Incident ID: INC-REMOTE-1\n"
                    "Service: billing-service\n"
                    "Symptom: Webhook timeout\n"
                    "Outcome: success"
                ),
                "metadata": {},
            }
        ]
        res = evaluate_deployment_risk(
            service="billing-service",
            version="billing-v1.1",
            changes=["Webhook timeout configuration"],
            recalled_memories=recalled,
            sqlite_incidents=SAMPLE_INCIDENTS,
            sqlite_deployments=SAMPLE_DEPLOYMENTS,
            memory_enabled=True,
        )
        self.assertEqual(len(res["historical_evidence"]), 1)
        self.assertEqual(res["historical_evidence"][0]["incident_id"], "INC-REMOTE-1")

        replay_res = evaluate_deployment_risk(
            service="payment-service",
            version="payment-v2.9",
            changes=["Redis pool tuning"],
            recalled_memories=[
                {
                    "document_id": "INC-001",
                    "text": "Service: payment-service\nSymptom: Redis PoolExhaustedError",
                    "metadata": {"incident_id": "INC-001", "service": "payment-service", "outcome": "success"},
                }
            ],
            sqlite_incidents=SAMPLE_INCIDENTS,
            sqlite_deployments=SAMPLE_DEPLOYMENTS,
            memory_enabled=True,
        )
        steps = [s["step"] for s in replay_res["memory_replay"]["previous_timeline"]]
        self.assertIn("Failed Fix Attempted", steps)

    def test_deployment_outcome_and_dynamic_dashboard_service(self):
        mocked_empty_recall = {"ok": False, "memory_available": False, "count": 0, "results": [], "error": "Offline test"}
        with patch("app.services.deployment_service.memory_service.recall_memories", new=AsyncMock(return_value=mocked_empty_recall)):
            dep_resp = self.client.post(
                "/api/deployments/analyze",
                json={
                    "service": "billing-service",
                    "version": "billing-v2.0",
                    "changes": ["Enable invoice batching"],
                    "memory_enabled": True,
                    "save_record": True,
                },
            )
        self.assertEqual(dep_resp.status_code, 200)
        dep_id = dep_resp.json()["deployment_id"]

        out_resp = self.client.post(
            f"/api/deployments/{dep_id}/outcome",
            json={"outcome": "clean"},
        )
        self.assertEqual(out_resp.status_code, 200)
        self.assertEqual(out_resp.json()["outcome"], "clean")

        dash_resp = self.client.get("/api/dashboard")
        self.assertEqual(dash_resp.status_code, 200)
        services = [item["service"] for item in dash_resp.json()["service_health"]]
        self.assertIn("billing-service", services)
        self.assertEqual(len(services), len(set(services)))

        db = SessionLocal()
        try:
            db.query(DeploymentRecord).filter_by(deployment_id=dep_id).delete()
            db.commit()
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
