"""FastAPI application entrypoint for SentinelGuard AI."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analytics, deployments, incidents, memory
from app.models.database import init_db
from app.seed.generate_data import load_json, seed_sqlite
from app.services.memory_service import memory_service


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    try:
        seed_sqlite(load_json("incidents.json"), load_json("deployments.json"))
    except FileNotFoundError:
        pass
    await memory_service.initialize_bank()
    yield
    await memory_service.close()


app = FastAPI(
    title="SentinelGuard AI API",
    description="Autonomous Incident Intelligence & Deployment Prevention Agent powered by Hindsight and Groq.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analytics.router)
app.include_router(deployments.router)
app.include_router(incidents.router)
app.include_router(memory.router)


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "SentinelGuard AI"}
