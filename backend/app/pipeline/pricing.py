"""Pricing: effective price per product (design §3.6). Pure code, < 1 second.

Combination: at most 1 shop voucher + 1 platform voucher (+ freeship, noted only).
TODO: re-check the Shopee stacking rule before the demo.
"""

from dataclasses import dataclass
from datetime import datetime

from app.domain import UNKNOWN, EffectivePrice, PriceSource
from app.shopee_adapter.base import Product
from app.voucher_source.base import Voucher

ESTIMATE_NOTE = "Giá thật có thể khác khi thanh toán"


@dataclass(frozen=True)
class PricedItem:
    item_id: int
    shop_id: int
    category: str | None
    list_price: int

    @classmethod
    def of(cls, p: Product) -> "PricedItem":
        return cls(item_id=p.item_id, shop_id=p.shop_id, category=p.category, list_price=p.price)


def shop_voucher_to_voucher(p: Product) -> list[Voucher]:
    """Shop vouchers read by Product Analyzer, in the common Voucher shape."""
    return [
        Voucher(
            id=f"shop:{p.shop_id}:{sv.code or i}",
            source="shop",
            kind=sv.kind,
            amount=sv.amount,
            percent=sv.percent,
            max_discount=sv.max_discount,
            min_spend=sv.min_spend,
            scope="shop",
            scope_shop_id=p.shop_id,
            expires_at=sv.expires_at,
            confirmed=True,
        )
        for i, sv in enumerate(p.shop_vouchers)
    ]


def discount(v: Voucher, price: int) -> int:
    if v.amount:
        d = v.amount
    elif v.percent:
        d = round(price * v.percent / 100)
        if v.max_discount:
            d = min(d, v.max_discount)
    else:
        d = 0
    return min(d, price)


def _usable(v: Voucher, item: PricedItem, now: datetime) -> bool:
    if v.source == "screenshot" and not v.confirmed:
        return False
    if v.expires_at and v.expires_at < now:
        return False
    return item.list_price >= v.min_spend


def _slot(v: Voucher, item: PricedItem) -> str | None:
    """Which slot a voucher fills: "shop", "platform", or None when it does not apply."""
    if v.scope == "shop":
        return "shop" if v.scope_shop_id in (None, item.shop_id) else None
    if v.scope == "platform":
        return "platform"
    if v.scope == "category":
        return "platform" if v.scope_category and v.scope_category == item.category else None
    return None


def compute_effective_price(item: PricedItem, vouchers: list[Voucher], now: datetime) -> EffectivePrice:
    notes = [ESTIMATE_NOTE]
    best: dict[str, Voucher] = {}
    for v in vouchers:
        if not _usable(v, item, now):
            continue
        if v.kind == "freeship":
            notes.append("Có voucher freeship, chưa trừ vì chưa biết phí ship")
            continue
        if v.kind == "coin_cashback":
            notes.append("Có voucher hoàn xu, không trừ vào giá")
            continue
        if v.scope == "unknown":
            notes.append(f"Voucher có thể áp dụng, phạm vi {UNKNOWN.lower()}")
            continue
        slot = _slot(v, item)
        if slot and (
            slot not in best or discount(v, item.list_price) > discount(best[slot], item.list_price)
        ):
            best[slot] = v

    used = [best[s] for s in ("shop", "platform") if s in best]
    total_discount = sum(discount(v, item.list_price) for v in used)
    source: PriceSource = "list"
    if any(v.source in ("screenshot", "oauth") for v in used):
        source = "wallet_voucher"
    elif used:
        source = "shop_voucher"
    return EffectivePrice(
        item_id=item.item_id,
        list_price=item.list_price,
        effective_price=max(item.list_price - total_discount, 0),
        voucher_ids=[v.id for v in used],
        price_source=source,
        notes=notes,
    )


def price_all(products: list[Product], wallet: list[Voucher], now: datetime) -> dict[int, EffectivePrice]:
    """Pricing for the whole candidate group; rerun whenever the wallet changes."""
    return {
        p.item_id: compute_effective_price(PricedItem.of(p), shop_voucher_to_voucher(p) + wallet, now)
        for p in products
    }
