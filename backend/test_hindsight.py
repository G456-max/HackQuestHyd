"""Milestone 1 smoke test: verify Hindsight bank creation, retain, and recall."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core.config import HINDSIGHT_API_KEY, HINDSIGHT_BANK_ID, HINDSIGHT_BASE_URL
from app.services.memory_service import MemoryService


async def main() -> int:
    print(f"Hindsight Base URL : {HINDSIGHT_BASE_URL}")
    print(f"Hindsight Bank ID  : {HINDSIGHT_BANK_ID}")

    if not HINDSIGHT_API_KEY or HINDSIGHT_API_KEY == "your_hindsight_api_key":
        print("\n[ACTION NEEDED] Please set HINDSIGHT_API_KEY in backend/.env and re-run:")
        print("  SentinelGuard-AI\\backend\\venv\\Scripts\\python.exe SentinelGuard-AI\\backend\\test_hindsight.py")
        return 1

    service = MemoryService()
    try:
        print("\n1. Initializing memory bank...")
        bank_res = await service.initialize_bank()
        print("   Result:", bank_res)
        if not bank_res["ok"]:
            return 1

        print("\n2. Retaining simulated Redis incident (INC-TEST-001)...")
        sample_incident = {
            "incident_id": "INC-TEST-001",
            "service": "payment-service",
            "symptom": "Payment API latency spiked to 4.2s with Redis connection timeout errors",
            "root_cause": "Redis max_connections pool cap reduced during deployment payment-v2.1",
            "deployment": "payment-v2.1",
            "resolution": "Restored Redis connection pool max_connections=100 and set socket_timeout=2s",
            "outcome": "success",
            "verification": "P99 latency returned below 120ms for 30 minutes",
            "verified": True,
        }
        retain_res = await service.retain_incident(sample_incident)
        print("   Result:", retain_res)
        if not retain_res["ok"]:
            return 1

        print("\n3. Recalling related incidents for Redis timeout on payment-service...")
        recall_res = await service.recall_memories(
            query="payment-service Redis connection pool latency timeout deployment",
            service="payment-service",
            budget="mid",
        )
        print(f"   Memories retrieved: {recall_res['count']}")
        for idx, item in enumerate(recall_res["results"], start=1):
            print(f"   [{idx}] ({item.get('type')}) {item.get('text')}")

        return 0
    finally:
        await service.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
