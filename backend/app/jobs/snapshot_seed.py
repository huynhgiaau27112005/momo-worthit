"""Snapshot Seed: preload data for 3-5 demo scenarios. DEMO ONLY, run by hand before a demo.

    uv run python -m app.jobs.snapshot_seed --scenario tai-nghe --keywords "tai nghe bluetooth chạy bộ"

Runs Sourcing + the Shopee Adapter like a normal run, but the Adapter's store writes rows
tagged with this scenario's `snapshot_id`, so the regular cache never overwrites them.
Remove with `snapshot.py`, the `snapshots` table and the `snapshot_id` columns when running for real.
"""

import argparse
import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.config import get_settings
from app.db.models import SnapshotRow
from app.db.session import SessionFactory
from app.domain import Requirement
from app.llm.client import LLMClient
from app.pipeline.sourcing import find_candidates
from app.shopee_adapter.base import NoMatchingSnapshot, ShopeeUnavailable
from app.shopee_adapter.guarded import GuardedShopeeSource
from app.shopee_adapter.live import LiveShopeeFetcher
from app.shopee_adapter.store import ShopeeStore

MAX_REVIEWS = 60


async def _snapshot_id(scenario: str, keywords: list[str]) -> int:
    async with SessionFactory() as db:
        snap = await db.scalar(select(SnapshotRow).where(SnapshotRow.scenario == scenario))
        if snap is None:
            snap = SnapshotRow(scenario=scenario, keywords=keywords, scraped_at=datetime.now(UTC))
            db.add(snap)
        else:
            snap.keywords, snap.scraped_at = keywords, datetime.now(UTC)
        await db.commit()
        return snap.id


async def seed(scenario: str, keywords: str) -> None:
    s = get_settings()
    snapshot_id = await _snapshot_id(scenario, [keywords])
    store = ShopeeStore(SessionFactory, snapshot_id=snapshot_id)
    source = GuardedShopeeSource(
        live=LiveShopeeFetcher(s.shopee_base_url),
        store=store,
        snapshot=None,  # no fallback while seeding: a block should fail loudly
        cache_ttl=timedelta(0),  # always download fresh
        min_interval_s=s.shopee_min_interval_ms / 1000,
    )
    req = Requirement(mode="need", product_type=keywords, search_queries=[keywords], review_focus=[])
    try:
        candidates = await find_candidates(LLMClient(), source, req)
        for c in candidates:
            await source.get_product(c.shop_id, c.item_id)
            await source.get_shop(c.shop_id)
            await source.get_reviews(c.shop_id, c.item_id, limit=MAX_REVIEWS)
    except ShopeeUnavailable as exc:
        raise SystemExit(f"Chưa lấy được dữ liệu Shopee thật ({exc}). Cần cài xong live.py trước.") from exc
    except NoMatchingSnapshot as exc:
        raise SystemExit("Shopee đang chặn truy cập, thử lại sau.") from exc
    print(f"Snapshot '{scenario}' (id={snapshot_id}): {len(candidates)} sản phẩm")


def main() -> None:
    p = argparse.ArgumentParser(description="Snapshot Seed (demo only)")
    p.add_argument("--scenario", required=True)
    p.add_argument("--keywords", required=True, help='search phrase, e.g. "tai nghe bluetooth chạy bộ"')
    args = p.parse_args()
    asyncio.run(seed(args.scenario, args.keywords.strip()))


if __name__ == "__main__":
    main()
