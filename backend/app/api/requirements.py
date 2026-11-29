"""Chip answers, confirm, change priorities (design §5).

Buttons and chips arrive as structured REST calls and do not pass the Input Guard.
The path's requirement id must be the session's current one.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api import deps
from app.domain import Priority, Requirement
from app.orchestrator.orchestrator import Busy, Orchestrator, SessionState

router = APIRouter(prefix="/api/requirements", tags=["requirements"])

OrcDep = Annotated[Orchestrator, Depends(deps.orchestrator)]


class Answers(BaseModel):
    session_id: str
    answers: dict[str, Any]


class ConfirmIn(BaseModel):
    session_id: str


class PrioritiesIn(BaseModel):
    session_id: str
    priorities: list[Priority] = Field(max_length=2)


class RunStarted(BaseModel):
    run_id: str


def _current(orc: Orchestrator, session_id: str, requirement_id: str) -> SessionState:
    st = orc.state(session_id)
    if st.requirement_id != requirement_id:
        raise HTTPException(409, "requirement is not the session's current version")
    return st


@router.post("/{requirement_id}/answers")
async def answer(requirement_id: str, body: Answers, orc: OrcDep) -> Requirement:
    _current(orc, body.session_id, requirement_id)
    return await orc.answer_chips(body.session_id, body.answers)


@router.post("/{requirement_id}/confirm", status_code=status.HTTP_202_ACCEPTED)
async def confirm(requirement_id: str, body: ConfirmIn, orc: OrcDep) -> RunStarted:
    _current(orc, body.session_id, requirement_id)
    try:
        return RunStarted(run_id=await orc.confirm(body.session_id))
    except Busy as exc:
        raise HTTPException(409, "a run is already in progress for this session") from exc


@router.put("/{requirement_id}/priorities", status_code=status.HTTP_204_NO_CONTENT)
async def priorities(requirement_id: str, body: PrioritiesIn, orc: OrcDep) -> None:
    _current(orc, body.session_id, requirement_id)
    await orc.change_priorities(body.session_id, body.priorities)
