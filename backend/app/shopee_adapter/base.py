"""Shopee Adapter interface and normalized data types (design §3.11).

Every implementation (live, snapshot, guarded) returns these same normalized types,
so the Pipeline never knows whether data came from live, cache or snapshot.
"""

from datetime import datetime
from typing import Literal, Protocol

from pydantic import BaseModel

from app.domain import VoucherKind


class ShopVoucher(BaseModel):
    """A voucher shown publicly on a product page."""

    code: str
    kind: VoucherKind = "discount"
    amount: int | None = None  # fixed VND discount
    percent: float | None = None  # percentage discount, 0-100
    max_discount: int | None = None
    min_spend: int = 0
    expires_at: datetime | None = None


class ProductSummary(BaseModel):
    """A search result: just enough for Sourcing to filter and rank."""

    shop_id: int
    item_id: int
    title: str
    price: int
    sold: int
    rating: float | None = None
    rating_count: int = 0
    short_specs: str | None = None


class Product(BaseModel):
    shop_id: int
    item_id: int
    title: str
    description: str
    category: str | None = None
    price: int
    price_before_discount: int | None = None
    sold: int
    rating: float | None = None
    rating_count: int = 0
    variations: list[str] = []
    specs: dict[str, str] = {}
    ship_from: str | None = None
    return_policy: str | None = None
    shop_vouchers: list[ShopVoucher] = []
    fetched_at: datetime
    snapshot_id: int | None = None


class Shop(BaseModel):
    shop_id: int
    name: str
    is_mall: bool = False
    is_preferred: bool = False
    response_rate: float | None = None  # 0-100
    joined_at: datetime | None = None
    rating: float | None = None
    fetched_at: datetime
    snapshot_id: int | None = None


class Review(BaseModel):
    review_id: int
    item_id: int
    rating: int
    text: str
    has_media: bool = False
    created_at: datetime
    snapshot_id: int | None = None


DataSource = Literal["live", "snapshot"]


class ShopeeError(Exception):
    """Base error of the Shopee Adapter."""


class ShopeeBlocked(ShopeeError):
    """Shopee refused us (HTTP 403/429, verification page, repeated empty data)."""


class ShopeeUnavailable(ShopeeBlocked):
    """Live fetching is not set up yet: behaves like being blocked, so demos use snapshots."""


class NoMatchingSnapshot(ShopeeError):
    """Live is blocked and no snapshot covers this request: tell the user plainly."""


class ShopeeSource(Protocol):
    async def search(self, keyword: str, limit: int = 40) -> list[ProductSummary]: ...
    async def get_product(self, shop_id: int, item_id: int) -> Product: ...  # includes shop_vouchers
    async def get_shop(self, shop_id: int) -> Shop: ...
    async def get_reviews(self, shop_id: int, item_id: int, limit: int = 60) -> list[Review]: ...
