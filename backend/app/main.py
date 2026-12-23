"""Entry point of the API: builds the FastAPI app and plugs in every router.

uvicorn runs `app.main:app`. On startup it creates the tables and seeds the demo
family; on shutdown it closes the shared HTTP clients used for voice.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import Base, SessionLocal, engine
from app.routers import assistant, auth, tasks, voice
from app.services.voice import close_clients
from app.seed import seed

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Code before `yield` runs at startup, code after it runs at shutdown."""
    # create_all is enough for a take-home; a real deployment would use Alembic migrations.
    Base.metadata.create_all(engine)
    if get_settings().seed_demo_data:
        with SessionLocal() as db:
            if seed(db):
                logging.info("Seeded demo family")
    yield
    # Shutdown: close the long-lived HTTP connections (Groq / Deepgram).
    await close_clients()


app = FastAPI(title="CareCircle Lite", lifespan=lifespan)
# CORS: only needed for the Vite dev server (port 5173). In Docker, nginx serves the
# page and the API from the same origin, so the browser never makes a cross-site call.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Each router file adds its own group of /api/... endpoints.
app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(assistant.router)
app.include_router(voice.router)


@app.get("/api/health")
def health():
    """Liveness check. The only endpoint (besides login) that needs no session."""
    return {"ok": True}
