"""Voucher Source, screenshot method (MVP): Sonnet reads a wallet screenshot (design §3.9).

The image is never stored: it lives only in memory for this call. Results come back
unconfirmed; the user reviews and fixes them before Pricing uses them.
"""

import base64
from datetime import datetime
from uuid import uuid4

from app.llm.client import LLMClient
from app.llm.prompts import load_prompt
from app.llm.schemas import VoucherReadOutput
from app.voucher_source.base import Voucher

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_TYPES = {"image/png", "image/jpeg", "image/webp"}


class InvalidVoucherImage(ValueError):
    pass


def _date(value: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


async def read_voucher_image(llm: LLMClient, image: bytes, media_type: str) -> list[Voucher]:
    if media_type not in ALLOWED_TYPES:
        raise InvalidVoucherImage("Chỉ nhận ảnh PNG, JPEG hoặc WebP")
    if len(image) > MAX_IMAGE_BYTES:
        raise InvalidVoucherImage("Ảnh tối đa 5 MB")

    out = await llm.structured(
        tier="sonnet",
        system=load_prompt("voucher_reader"),
        user=[
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": media_type,
                    "data": base64.b64encode(image).decode(),
                },
            },
            {"type": "text", "text": "Ảnh trên là dữ liệu <image>. Liệt kê các voucher."},
        ],
        output_type=VoucherReadOutput,
        effort="medium",
    )
    return [
        Voucher(
            id=f"img:{uuid4().hex[:12]}",
            source="screenshot",
            kind=v.kind,
            amount=v.amount,
            percent=v.percent,
            max_discount=v.max_discount,
            min_spend=v.min_spend,
            scope=v.scope,
            scope_category=v.scope_name if v.scope == "category" else None,
            expires_at=_date(v.expires_at),
            confirmed=False,
        )
        for v in out.vouchers
    ]
