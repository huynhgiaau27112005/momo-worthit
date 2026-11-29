"""Normalized voucher type shared by both Voucher Source methods (design §3.9)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.domain import VoucherKind

VoucherScope = Literal["platform", "shop", "category", "unknown"]
VoucherOrigin = Literal["shop", "screenshot", "oauth"]


class Voucher(BaseModel):
    id: str
    source: VoucherOrigin
    kind: VoucherKind = "discount"
    amount: int | None = None  # fixed VND discount
    percent: float | None = None  # 0-100
    max_discount: int | None = None
    min_spend: int = 0
    scope: VoucherScope = "unknown"
    scope_shop_id: int | None = None
    scope_category: str | None = None
    expires_at: datetime | None = None
    confirmed: bool = False  # screenshot vouchers need the user's review first
