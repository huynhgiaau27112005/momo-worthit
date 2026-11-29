"""Outer layer of the Shopee Adapter: cache check, rate limit, retry, block detection and
fallback to snapshot (design §3.11). One instance per run.

    request -> fresh cache in DB? -> yes: read it
                                  -> no: live (raw) -> normalize once -> store -> return
                                         blocked -> snapshot for the rest of the run
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from app.shopee_adapter import normalize
from app.shopee_adapter.base import (
    DataSource,
    NoMatchingSnapshot,
    Product,
    ProductSummary,
    Review,
    Shop,
    ShopeeBlocked,
    ShopeeSource,
)
from app.shopee_adapter.live import RawShopeeFetcher, ShopeeTransient


class NormalizedCache(Protocol):
    """What guarded needs from `store.py`: read/write normalized cache rows (snapshot_id NULL)."""

    async def get_product(self, item_id: int, snapshot_id: int | None = None) -> Product | None: ...
    async def save_product(self, p: Product, raw: dict[str, Any]) -> None: ...
    async def get_shop(self, shop_id: int, snapshot_id: int | None = None) -> Shop | None: ...
    async def save_shop(self, s: Shop, raw: dict[str, Any]) -> None: ...
    async def get_reviews(
        self, item_id: int, snapshot_id: int | None = None
    ) -> tuple[list[Review], datetime] | None: ...
    async def save_reviews(
        self, item_id: int, reviews: list[Review], raws: list[dict[str, Any]], fetched_at: datetime
    ) -> None: ...


class SnapshotLike(ShopeeSource, Protocol):
    scraped_at: datetime


class RateLimiter:
    """At most N requests in flight and a minimum gap between request starts."""

    def __init__(self, max_concurrency: int, min_interval_s: float) -> None:
        self._sem = asyncio.Semaphore(max_concurrency)
        self._lock = asyncio.Lock()
        self._min_interval = min_interval_s
        self._last = 0.0

    async def __aenter__(self) -> None:
        await self._sem.acquire()
        async with self._lock:
            wait = self._last + self._min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last = time.monotonic()

    async def __aexit__(self, *exc: object) -> None:
        self._sem.release()


class GuardedShopeeSource:
    def __init__(
        self,
        live: RawShopeeFetcher,
        store: NormalizedCache,
        snapshot: SnapshotLike | None,
        *,
        cache_ttl: timedelta = timedelta(hours=24),
        max_concurrency: int = 3,
        min_interval_s: float = 0.3,
        block_threshold: int = 3,
        retries: int = 2,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._live = live
        self._store = store
        self._snapshot = snapshot
        self._ttl = cache_ttl
        self._limiter = RateLimiter(max_concurrency, min_interval_s)
        self._block_threshold = block_threshold
        self._retries = retries
        self._clock = clock
        self._empty_streak = 0
        self._blocked = False

    # --- state the Orchestrator reports to the UI ------------------------------

    @property
    def data_source(self) -> DataSource:
        return "snapshot" if self._blocked else "live"

    @property
    def scraped_at(self) -> datetime | None:
        return self._snapshot.scraped_at if self._blocked and self._snapshot else None

    # --- ShopeeSource ---------------------------------------------------------------

    async def search(self, keyword: str, limit: int = 40) -> list[ProductSummary]:
        async def keep(raw: list[dict[str, Any]]) -> list[ProductSummary]:
            return [normalize.normalize_summary(r) for r in raw]

        return await self._live_or_snapshot(
            lambda: self._live.fetch_search(keyword, limit),
            keep,
            lambda: self._require_snapshot().search(keyword, limit),
            empty_is_valid=True,
        )

    async def get_product(self, shop_id: int, item_id: int) -> Product:
        cached = await self._store.get_product(item_id)
        if cached and self._fresh(cached.fetched_at):
            return cached

        async def keep(raw: dict[str, Any]) -> Product:
            product = normalize.normalize_product(raw, fetched_at=self._clock())
            await self._store.save_product(product, raw)
            return product

        return await self._live_or_snapshot(
            lambda: self._live.fetch_item(shop_id, item_id),
            keep,
            lambda: self._require_snapshot().get_product(shop_id, item_id),
        )

    async def get_shop(self, shop_id: int) -> Shop:
        cached = await self._store.get_shop(shop_id)
        if cached and self._fresh(cached.fetched_at):
            return cached

        async def keep(raw: dict[str, Any]) -> Shop:
            shop = normalize.normalize_shop(raw, fetched_at=self._clock())
            await self._store.save_shop(shop, raw)
            return shop

        return await self._live_or_snapshot(
            lambda: self._live.fetch_shop(shop_id), keep, lambda: self._require_snapshot().get_shop(shop_id)
        )

    async def get_reviews(self, shop_id: int, item_id: int, limit: int = 60) -> list[Review]:
        cached = await self._store.get_reviews(item_id)
        if cached and self._fresh(cached[1]):
            return cached[0][:limit]

        async def keep(raws: list[dict[str, Any]]) -> list[Review]:
            reviews = [normalize.normalize_review(r) for r in raws]
            await self._store.save_reviews(item_id, reviews, raws, fetched_at=self._clock())
            return reviews

        return await self._live_or_snapshot(
            lambda: self._live.fetch_reviews(shop_id, item_id, limit),
            keep,
            lambda: self._require_snapshot().get_reviews(shop_id, item_id, limit),
            empty_is_valid=True,
            counts_toward_block=False,  # a product with no reviews yet is normal
        )

    # --- internals ----------------------------------------------------------------------

    async def _live_or_snapshot[R, T](
        self,
        fetch: Callable[[], Awaitable[R]],
        keep: Callable[[R], Awaitable[T]],
        fallback: Callable[[], Awaitable[T]],
        *,
        empty_is_valid: bool = False,
        counts_toward_block: bool = True,
    ) -> T:
        """Live first (raw -> `keep` normalizes once and stores); blocked or empty -> snapshot.

        Being blocked sticks for the rest of the run. An empty answer falls back for this call
        only, unless it is the Nth empty answer in a row, which counts as blocked.
        """
        if not self._blocked:
            try:
                raw = await self._call(fetch)
                if counts_toward_block:
                    self._note_result(bool(raw))
                if raw or empty_is_valid:
                    return await keep(raw)
            except ShopeeBlocked:
                self._blocked = True
        return await fallback()

    def _fresh(self, fetched_at: datetime) -> bool:
        return self._clock() - fetched_at < self._ttl

    async def _call(self, fn: Callable[[], Awaitable[Any]]) -> Any:
        delay = 0.5
        for attempt in range(self._retries + 1):
            try:
                async with self._limiter:
                    return await fn()
            except ShopeeTransient:
                if attempt == self._retries:
                    raise
                await asyncio.sleep(delay)
                delay *= 2

    def _note_result(self, non_empty: bool) -> None:
        """Abnormally empty data N times in a row is treated as being blocked."""
        self._empty_streak = 0 if non_empty else self._empty_streak + 1
        if self._empty_streak >= self._block_threshold:
            raise ShopeeBlocked("empty data repeatedly")

    def _require_snapshot(self) -> SnapshotLike:
        if self._snapshot is None:
            raise NoMatchingSnapshot("Shopee đang chặn và không có dữ liệu dự phòng cho yêu cầu này")
        return self._snapshot
