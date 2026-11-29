"""Voucher image upload and confirmation (design §5, §3.9)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from app.api import deps
from app.db.repo import Repo
from app.llm.client import LLMClient
from app.orchestrator.orchestrator import Orchestrator
from app.voucher_source.base import Voucher
from app.voucher_source.screenshot import MAX_IMAGE_BYTES, InvalidVoucherImage, read_voucher_image

router = APIRouter(prefix="/api/sessions/{session_id}/vouchers", tags=["vouchers"])


@router.post("/image")
async def upload_image(
    session_id: str,
    file: UploadFile,
    r: Annotated[Repo, Depends(deps.repo)],
    llm: Annotated[LLMClient, Depends(deps.llm)],
) -> list[Voucher]:
    """Read vouchers from a screenshot. The image is not stored; the user reviews the result."""
    await deps.require_session(session_id, r)
    image = await file.read(MAX_IMAGE_BYTES + 1)
    try:
        return await read_voucher_image(llm, image, file.content_type or "")
    except InvalidVoucherImage as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        del image


@router.put("")
async def confirm_vouchers(
    session_id: str,
    vouchers: list[Voucher],
    r: Annotated[Repo, Depends(deps.repo)],
    orc: Annotated[Orchestrator, Depends(deps.orchestrator)],
) -> list[Voucher]:
    """User-confirmed (possibly edited) wallet vouchers; recompute prices, then Value scores."""
    await deps.require_session(session_id, r)
    return await orc.confirm_vouchers(session_id, vouchers)
