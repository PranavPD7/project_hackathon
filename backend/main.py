"""
AI Workflow Orchestration Assistant — FastAPI Application Entry Point
"""
# ── PROXY MUST BE SET BEFORE ANY openai/httpx IMPORTS ───────────────────────
import os as _os
from pathlib import Path as _Path
_env_path = str(_Path(__file__).resolve().parent.parent / ".env")
try:
    from dotenv import dotenv_values as _dv
    _e = _dv(_env_path)
    _proxy = _e.get("HTTPS_PROXY") or _e.get("HTTP_PROXY") or ""
except Exception:
    _proxy = ""
if _proxy:
    _os.environ["HTTPS_PROXY"] = _proxy
    _os.environ["HTTP_PROXY"] = _proxy
# ─────────────────────────────────────────────────────────────────────────────

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.routers import (
    meetings_router,
    tasks_router,
    blockers_router,
    followups_router,
    scheduler_router,
    memory_router,
    graph_router,
    chat_router,
    planner_router,
    calendar_router,
    teams_router,
)
from backend.routers.reminders import router as reminders_router

app = FastAPI(
    title="AI Workflow Orchestration Assistant",
    description=(
        "Transforms meeting conversations into dynamically prioritized operational workflows "
        "using contextual memory, semantic retrieval, and adaptive scheduling intelligence."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register all routers ─────────────────────────────────────────────────────
app.include_router(meetings_router)
app.include_router(tasks_router)
app.include_router(blockers_router)
app.include_router(followups_router)
app.include_router(scheduler_router)
app.include_router(memory_router)
app.include_router(graph_router)
app.include_router(chat_router)
app.include_router(planner_router)
app.include_router(calendar_router)
app.include_router(teams_router)
app.include_router(reminders_router)


@app.get("/", tags=["Health"])
def root():
    return {
        "service": "AI Workflow Orchestration Assistant",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
