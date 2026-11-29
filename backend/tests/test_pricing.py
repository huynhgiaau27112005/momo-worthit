"""Effective price from shop + wallet vouchers (design §3.6)."""

from datetime import UTC, datetime, timedelta

from app.pipeline.pricing import PricedItem, compute_effective_price
from app.voucher_source.base import Voucher

NOW = datetime(2026, 11, 29, tzinfo=UTC)
ITEM = PricedItem(item_id=1, shop_id=77, category="Tai nghe", list_price=500_000)


def v(id: str, **kw: object) -> Voucher:
    base: dict[str, object] = {
        "id": id,
        "source": "shop",
        "scope": "shop",
        "scope_shop_id": 77,
        "confirmed": True,
    }
    return Voucher.model_validate(base | kw)


def price(vouchers: list[Voucher], item: PricedItem = ITEM) -> tuple[int, str, list[str]]:
    p = compute_effective_price(item, vouchers, now=NOW)
    return p.effective_price, p.price_source, p.voucher_ids


def test_no_voucher_is_list_price() -> None:
    assert price([]) == (500_000, "list", [])


def test_best_shop_voucher_wins_and_percent_respects_cap() -> None:
    vouchers = [v("fixed", amount=30_000), v("pct", percent=10, max_discount=40_000)]
    assert price(vouchers) == (460_000, "shop_voucher", ["pct"])


def test_shop_and_platform_vouchers_stack_one_each() -> None:
    wallet = v("plat", source="screenshot", scope="platform", scope_shop_id=None, amount=50_000)
    other_wallet = v("plat2", source="oauth", scope="platform", scope_shop_id=None, amount=20_000)
    assert price([v("shop", amount=30_000), wallet, other_wallet]) == (
        420_000,
        "wallet_voucher",
        ["shop", "plat"],
    )


def test_vouchers_that_do_not_apply_are_ignored() -> None:
    vouchers = [
        v("min", amount=100_000, min_spend=600_000),
        v("expired", amount=100_000, expires_at=NOW - timedelta(days=1)),
        v("other_shop", amount=100_000, scope_shop_id=99),
        v("wrong_cat", source="screenshot", scope="category", scope_category="Mỹ phẩm", amount=100_000),
        v("unconfirmed", source="screenshot", scope="platform", amount=100_000, confirmed=False),
    ]
    assert price(vouchers) == (500_000, "list", [])


def test_unknown_scope_and_freeship_are_noted_not_deducted() -> None:
    p = compute_effective_price(
        ITEM,
        [
            v("maybe", source="screenshot", scope="unknown", scope_shop_id=None, amount=50_000),
            v("ship", kind="freeship", scope="platform", scope_shop_id=None, amount=30_000),
        ],
        now=NOW,
    )
    assert (p.effective_price, p.price_source) == (500_000, "list")
    assert any("có thể áp dụng" in n for n in p.notes)
    assert any("freeship" in n.lower() for n in p.notes)


def test_price_never_goes_below_zero() -> None:
    assert price([v("huge", amount=900_000)])[0] == 0
