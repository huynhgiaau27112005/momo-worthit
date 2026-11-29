"""Shopee OAuth link / unlink (design §5, §3.9). SIMULATED until a MoMo x Shopee partnership."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse

from app.api import deps
from app.db.repo import Repo
from app.orchestrator.orchestrator import Orchestrator, UnknownOAuthState
from app.voucher_source.shopee_oauth import SIMULATED_LABEL

router = APIRouter(tags=["oauth"])


@router.get("/api/oauth/shopee/start")
async def start(
    session_id: str,
    request: Request,
    r: Annotated[Repo, Depends(deps.repo)],
    orc: Annotated[Orchestrator, Depends(deps.orchestrator)],
) -> dict[str, str]:
    await deps.require_session(session_id, r)
    url = orc.oauth_start(session_id, str(request.url_for("callback")))
    return {"authorize_url": url, "label": SIMULATED_LABEL}


@router.get("/api/oauth/shopee/callback", name="callback")
async def callback(
    code: str, state: str, orc: Annotated[Orchestrator, Depends(deps.orchestrator)]
) -> RedirectResponse:
    try:
        await orc.oauth_callback(code, state)
    except UnknownOAuthState as exc:
        raise HTTPException(400, "unknown or expired state") from exc
    return RedirectResponse("/")  # back to the chat UI


@router.delete("/api/sessions/{session_id}/oauth/shopee", status_code=status.HTTP_204_NO_CONTENT)
async def unlink(
    session_id: str,
    r: Annotated[Repo, Depends(deps.repo)],
    orc: Annotated[Orchestrator, Depends(deps.orchestrator)],
) -> None:
    """Remove the link and delete the token."""
    await deps.require_session(session_id, r)
    await orc.oauth_unlink(session_id)
