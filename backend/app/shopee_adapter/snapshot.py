"""Demo-only fallback: read a snapshot loaded by Snapshot Seed (`jobs/snapshot_seed.py`).

Reads go through `store.py`; rows are already normalized, nothing is re-normalized here.
Remove this file (with the job, the `snapshots` table and `snapshot_id`) when running for real.
"""

from datetime import datetime

from app.shopee_adapter.base import NoMatchingSnapshot, Product, ProductSummary, Review, Shop
from app.shopee_adapter.store import ShopeeStore


class SnapshotSource:
    def __init__(self, store: ShopeeStore, snapshot_id: int, scraped_at: datetime) -> None:
        self._store = store
        self.snapshot_id = snapshot_id
        self.scraped_at = scraped_at

    @classmethod
    async def find(
        cls, store: ShopeeStore, keywords: list[str], item_id: int | None = None
    ) -> "SnapshotSource | None":
        """The scenario holding the linked product if any, else the best keyword match."""
        snap = await store.find_snapshot_with_item(item_id) if item_id else None
        snap = snap or await store.find_snapshot(keywords)
        return cls(store, snap.id, snap.scraped_at) if snap else None

    async def search(self, keyword: str, limit: int = 40) -> list[ProductSummary]:
        return await self._store.search_products(keyword, self.snapshot_id, limit)

    async def get_product(self, shop_id: int, item_id: int) -> Product:
        p = await self._store.get_product(item_id, self.snapshot_id)
        if p is None:
            raise NoMatchingSnapshot(f"Snapshot {self.snapshot_id} không có sản phẩm {item_id}")
        return p

    async def get_shop(self, shop_id: int) -> Shop:
        s = await self._store.get_shop(shop_id, self.snapshot_id)
        if s is None:
            raise NoMatchingSnapshot(f"Snapshot {self.snapshot_id} không có shop {shop_id}")
        return s

    async def get_reviews(self, shop_id: int, item_id: int, limit: int = 60) -> list[Review]:
        found = await self._store.get_reviews(item_id, self.snapshot_id)
        return found[0][:limit] if found else []
