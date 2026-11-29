"""Builds the Shopee Adapter for one run."""

from datetime import timedelta

from app.config import get_settings
from app.db.session import SessionFactory
from app.shopee_adapter.guarded import GuardedShopeeSource
from app.shopee_adapter.live import LiveShopeeFetcher
from app.shopee_adapter.snapshot import SnapshotSource
from app.shopee_adapter.store import ShopeeStore


async def build_source(keywords: list[str], item_id: int | None = None) -> GuardedShopeeSource:
    """One guarded source per run, with the best-matching demo snapshot as fallback.

    `item_id` (link mode) picks the snapshot that contains that product.
    """
    s = get_settings()
    store = ShopeeStore(SessionFactory)
    return GuardedShopeeSource(
        live=LiveShopeeFetcher(s.shopee_base_url),
        store=store,
        snapshot=await SnapshotSource.find(store, keywords, item_id),
        cache_ttl=timedelta(hours=s.shopee_cache_ttl_hours),
        max_concurrency=s.shopee_max_concurrency,
        min_interval_s=s.shopee_min_interval_ms / 1000,
        block_threshold=s.shopee_block_threshold,
    )
