"""Shared FastAPI dependencies. Singletons are created once in `main.py` lifespan."""

from fastapi import HTTPException, Request

from app.db.repo import Repo
from app.llm.client import LLMClient
from app.orchestrator.orchestrator import Orchestrator


def orchestrator(request: Request) -> Orchestrator:
    return request.app.state.orchestrator  # type: ignore[no-any-return]


def repo(request: Request) -> Repo:
    return request.app.state.repo  # type: ignore[no-any-return]


def llm(request: Request) -> LLMClient:
    return request.app.state.llm  # type: ignore[no-any-return]


async def require_session(session_id: str, r: Repo) -> None:
    if not await r.session_exists(session_id):
        raise HTTPException(404, "session not found")
