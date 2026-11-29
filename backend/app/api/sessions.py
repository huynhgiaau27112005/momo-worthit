"""Sessions, messages and the SSE stream (design §5)."""

from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Response, status
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.api import deps
from app.db.repo import Repo
from app.orchestrator.orchestrator import Orchestrator

router = APIRouter(prefix="/api/sessions", tags=["sessions"])

RepoDep = Annotated[Repo, Depends(deps.repo)]
OrcDep = Annotated[Orchestrator, Depends(deps.orchestrator)]


class SessionCreated(BaseModel):
    id: str


class MessageIn(BaseModel):
    text: str = Field(min_length=1)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_session(r: RepoDep) -> SessionCreated:
    return SessionCreated(id=await r.create_session())


@router.get("/{session_id}")
async def get_session(session_id: str, r: RepoDep) -> dict[str, Any]:
    await deps.require_session(session_id, r)
    return await r.history(session_id)


@router.post("/{session_id}/messages", status_code=status.HTTP_202_ACCEPTED)
async def post_message(session_id: str, body: MessageIn, r: RepoDep, orc: OrcDep) -> Response:
    """Accepted; the assistant's reply arrives over SSE."""
    await deps.require_session(session_id, r)
    orc.spawn(orc.handle_message(session_id, body.text))
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.get("/{session_id}/events")
async def events(
    session_id: str, r: RepoDep, orc: OrcDep, last_event_id: Annotated[int, Header()] = 0
) -> EventSourceResponse:
    """SSE stream. Reconnecting clients send `Last-Event-ID` to replay what they missed."""
    await deps.require_session(session_id, r)

    async def stream() -> AsyncIterator[dict[str, str]]:
        async for event in orc.bus.subscribe(session_id, after_seq=last_event_id):
            yield {"id": str(event.seq), "event": event.type, "data": event.model_dump_json()}

    return EventSourceResponse(stream())
