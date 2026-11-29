"""FastAPI entry point.

uv run uvicorn app.main:app --reload
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import oauth, requirements, runs, sessions, vouchers
from app.config import get_settings
from app.db.repo import Repo
from app.db.session import SessionFactory, engine
from app.llm.client import LLMClient
from app.orchestrator.events import EventBus
from app.orchestrator.orchestrator import Orchestrator
from app.voucher_source.shopee_oauth import TokenCipher

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    repo = Repo(SessionFactory)
    llm = LLMClient()
    app.state.repo = repo
    app.state.llm = llm
    app.state.orchestrator = Orchestrator(
        settings, llm, repo, EventBus(persist=repo.save_event), TokenCipher(settings.oauth_token_key)
    )
    yield
    await engine.dispose()


app = FastAPI(title="WorthIt Backend", version="0.1.0", lifespan=lifespan)
for module in (sessions, requirements, runs, vouchers, oauth):
    app.include_router(module.router)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
