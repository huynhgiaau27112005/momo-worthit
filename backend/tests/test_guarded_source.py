"""Shopee Adapter outer layer: cache, normalize-once, fallback to snapshot (design §3.11)."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.shopee_adapter.base import NoMatchingSnapshot, Product, ProductSummary, Review, Shop, ShopeeBlocked
from app.shopee_adapter.guarded import GuardedShopeeSource

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def raw_item(item_id: int, name: str = "Tai nghe A") -> dict[str, Any]:
    return {
        "itemid": item_id,
        "shopid": 1,
        "name": name,
        "description": "Chống nước IPX5",
        "price": 450_000 * 100_000,
        "historical_sold": 120,
        "item_rating": {"rating_star": 4.7, "rating_count": [300]},
    }


def product(item_id: int, fetched_at: datetime, snapshot_id: int | None = None) -> Product:
    return Product(
        shop_id=1,
        item_id=item_id,
        title=f"Sản phẩm {item_id}",
        description="",
        price=100_000,
        sold=10,
        fetched_at=fetched_at,
        snapshot_id=snapshot_id,
    )


class FakeLive:
    def __init__(self, items: dict[int, dict[str, Any]] | None = None, blocked: bool = False) -> None:
        self.items = items or {}
        self.blocked = blocked
        self.search_results: list[dict[str, Any]] = []
        self.calls = 0

    async def fetch_item(self, shop_id: int, item_id: int) -> dict[str, Any]:
        self.calls += 1
        if self.blocked:
            raise ShopeeBlocked("403")
        return self.items[item_id]

    async def fetch_search(self, keyword: str, limit: int) -> list[dict[str, Any]]:
        self.calls += 1
        if self.blocked:
            raise ShopeeBlocked("403")
        return self.search_results

    async def fetch_shop(self, shop_id: int) -> dict[str, Any]:
        raise NotImplementedError

    async def fetch_reviews(self, shop_id: int, item_id: int, limit: int) -> list[dict[str, Any]]:
        raise NotImplementedError


class FakeStore:
    """In-memory stand-in for the PostgreSQL store (the DB boundary)."""

    def __init__(self) -> None:
        self.products: dict[tuple[int, int | None], Product] = {}
        self.raw: dict[int, dict[str, Any]] = {}

    async def get_product(self, item_id: int, snapshot_id: int | None = None) -> Product | None:
        return self.products.get((item_id, snapshot_id))

    async def save_product(self, p: Product, raw: dict[str, Any]) -> None:
        self.products[(p.item_id, p.snapshot_id)] = p
        self.raw[p.item_id] = raw

    async def get_shop(self, shop_id: int, snapshot_id: int | None = None) -> Shop | None:
        return None

    async def save_shop(self, s: Shop, raw: dict[str, Any]) -> None:
        pass

    async def get_reviews(
        self, item_id: int, snapshot_id: int | None = None
    ) -> tuple[list[Review], datetime] | None:
        return None

    async def save_reviews(
        self, item_id: int, reviews: list[Review], raws: list[dict[str, Any]], fetched_at: datetime
    ) -> None:
        pass


class FakeSnapshot:
    def __init__(self, products: dict[int, Product]) -> None:
        self.products = products
        self.scraped_at = NOW - timedelta(days=3)

    async def search(self, keyword: str, limit: int = 40) -> list[ProductSummary]:
        return [
            ProductSummary(shop_id=p.shop_id, item_id=p.item_id, title=p.title, price=p.price, sold=p.sold)
            for p in self.products.values()
        ]

    async def get_product(self, shop_id: int, item_id: int) -> Product:
        if item_id not in self.products:
            raise NoMatchingSnapshot(str(item_id))
        return self.products[item_id]

    async def get_shop(self, shop_id: int) -> Shop:
        raise NoMatchingSnapshot(str(shop_id))

    async def get_reviews(self, shop_id: int, item_id: int, limit: int = 60) -> list[Review]:
        return []


def make(live: FakeLive, store: FakeStore, snapshot: FakeSnapshot | None = None) -> GuardedShopeeSource:
    return GuardedShopeeSource(live=live, store=store, snapshot=snapshot, clock=lambda: NOW, min_interval_s=0)


async def test_fresh_cache_is_read_without_calling_shopee() -> None:
    live, store = FakeLive(), FakeStore()
    store.products[(5, None)] = product(5, fetched_at=NOW - timedelta(hours=2))

    result = await make(live, store).get_product(1, 5)

    assert result.item_id == 5
    assert live.calls == 0


async def test_cache_miss_downloads_normalizes_once_and_saves_with_raw() -> None:
    live, store = FakeLive(items={7: raw_item(7)}), FakeStore()

    result = await make(live, store).get_product(1, 7)

    assert result.price == 450_000
    assert result.rating_count == 300
    assert store.products[(7, None)] == result
    assert store.raw[7]["itemid"] == 7


async def test_stale_cache_is_refreshed_from_shopee() -> None:
    live, store = FakeLive(items={5: raw_item(5, name="Bản mới")}), FakeStore()
    store.products[(5, None)] = product(5, fetched_at=NOW - timedelta(hours=30))

    result = await make(live, store).get_product(1, 5)

    assert result.title == "Bản mới"
    assert live.calls == 1


async def test_blocked_switches_to_snapshot_for_the_rest_of_the_run() -> None:
    live = FakeLive(blocked=True)
    snap = FakeSnapshot({5: product(5, NOW - timedelta(days=3), snapshot_id=1)})
    source = make(live, FakeStore(), snap)

    first = await source.get_product(1, 5)
    await source.get_product(1, 5)

    assert first.snapshot_id == 1
    assert source.data_source == "snapshot"
    assert source.scraped_at == snap.scraped_at
    assert live.calls == 1


async def test_blocked_without_snapshot_reports_plainly() -> None:
    source = make(FakeLive(blocked=True), FakeStore(), snapshot=None)

    with pytest.raises(NoMatchingSnapshot):
        await source.get_product(1, 5)


async def test_three_empty_searches_in_a_row_count_as_blocked() -> None:
    live = FakeLive()
    snap = FakeSnapshot({5: product(5, NOW, snapshot_id=1)})
    source = make(live, FakeStore(), snap)

    assert await source.search("tai nghe") == []
    assert await source.search("tai nghe") == []
    third = await source.search("tai nghe")

    assert [p.item_id for p in third] == [5]
    assert source.data_source == "snapshot"


async def test_empty_item_answer_falls_back_for_that_call_only() -> None:
    live = FakeLive(items={5: {}})
    snap = FakeSnapshot({5: product(5, NOW, snapshot_id=1)})
    source = make(live, FakeStore(), snap)

    result = await source.get_product(1, 5)

    assert result.snapshot_id == 1
    assert source.data_source == "live"  # one empty answer is not yet "blocked"


async def test_live_not_set_up_behaves_like_blocked() -> None:
    from app.shopee_adapter.base import ShopeeUnavailable

    class NotSetUp(FakeLive):
        async def fetch_item(self, shop_id: int, item_id: int) -> dict[str, Any]:
            raise ShopeeUnavailable("live.py chưa cài")

    snap = FakeSnapshot({5: product(5, NOW, snapshot_id=1)})
    source = make(NotSetUp(), FakeStore(), snap)

    assert (await source.get_product(1, 5)).snapshot_id == 1
    assert source.data_source == "snapshot"
