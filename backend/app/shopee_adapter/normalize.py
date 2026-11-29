"""Turn raw Shopee data (from `live.py`) into normalized types. The ONLY place with
normalization logic: cache and snapshot rows are already normalized and never pass here.

Field names follow Shopee's public JSON as commonly seen; adjust once `live.py` is settled.
Prices in that JSON are VND x 100000.
"""

from datetime import UTC, datetime
from typing import Any

from app.shopee_adapter.base import Product, ProductSummary, Review, Shop, ShopVoucher

PRICE_SCALE = 100_000


def _price(value: Any) -> int:
    return int(value or 0) // PRICE_SCALE


def _ts(value: Any) -> datetime | None:
    return datetime.fromtimestamp(int(value), tz=UTC) if value else None


def _rating(raw: dict[str, Any]) -> tuple[float | None, int]:
    r = raw.get("item_rating") or {}
    counts = r.get("rating_count") or [0]
    star = r.get("rating_star")
    return (float(star) if star else None, int(counts[0]))


def normalize_summary(raw: dict[str, Any]) -> ProductSummary:
    rating, rating_count = _rating(raw)
    return ProductSummary(
        shop_id=int(raw["shopid"]),
        item_id=int(raw["itemid"]),
        title=str(raw.get("name", "")),
        price=_price(raw.get("price")),
        sold=int(raw.get("historical_sold") or raw.get("sold") or 0),
        rating=rating,
        rating_count=rating_count,
        short_specs=None,
    )


def normalize_voucher(raw: dict[str, Any]) -> ShopVoucher:
    percent = raw.get("percentage_used") or raw.get("discount_percentage")
    return ShopVoucher(
        code=str(raw.get("voucher_code", "")),
        kind="freeship" if raw.get("reward_type") == "free_shipping" else "discount",
        amount=_price(raw["discount_value"]) if raw.get("discount_value") else None,
        percent=float(percent) if percent else None,
        max_discount=_price(raw["discount_cap"]) if raw.get("discount_cap") else None,
        min_spend=_price(raw.get("min_spend")),
        expires_at=_ts(raw.get("end_time")),
    )


def normalize_product(raw: dict[str, Any], fetched_at: datetime) -> Product:
    rating, rating_count = _rating(raw)
    variations = [o for tv in raw.get("tier_variations") or [] for o in tv.get("options") or []]
    specs = {str(a.get("name")): str(a.get("value")) for a in raw.get("attributes") or [] if a.get("name")}
    before = raw.get("price_before_discount")
    return Product(
        shop_id=int(raw["shopid"]),
        item_id=int(raw["itemid"]),
        title=str(raw.get("name", "")),
        description=str(raw.get("description") or ""),
        category=(raw.get("categories") or [{}])[-1].get("display_name"),
        price=_price(raw.get("price")),
        price_before_discount=_price(before) if before else None,
        sold=int(raw.get("historical_sold") or raw.get("sold") or 0),
        rating=rating,
        rating_count=rating_count,
        variations=variations,
        specs=specs,
        ship_from=raw.get("shop_location"),
        return_policy=raw.get("return_policy"),
        shop_vouchers=[normalize_voucher(v) for v in raw.get("vouchers") or []],
        fetched_at=fetched_at,
    )


def normalize_shop(raw: dict[str, Any], fetched_at: datetime) -> Shop:
    return Shop(
        shop_id=int(raw["shopid"]),
        name=str(raw.get("name", "")),
        is_mall=bool(raw.get("is_official_shop")),
        is_preferred=bool(raw.get("is_preferred_plus_seller") or raw.get("show_shopee_verified_label")),
        response_rate=float(raw["response_rate"]) if raw.get("response_rate") is not None else None,
        joined_at=_ts(raw.get("ctime")),
        rating=float(raw["rating_star"]) if raw.get("rating_star") else None,
        fetched_at=fetched_at,
    )


def normalize_review(raw: dict[str, Any]) -> Review:
    return Review(
        review_id=int(raw["cmtid"]),
        item_id=int(raw["itemid"]),
        rating=int(raw.get("rating_star") or 0),
        text=str(raw.get("comment") or ""),
        has_media=bool(raw.get("images") or raw.get("videos")),
        created_at=_ts(raw.get("ctime")) or datetime.now(UTC),
    )
