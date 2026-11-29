"""Read and write NORMALIZED `products`, `shops`, `reviews` (cache and snapshot).

The only module allowed to write these tables. Reading is a plain read: rows are already
normalized, nothing is re-processed. `raw_json` is stored for re-normalizing after a fix in
`normalize.py`; no other module reads it.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import ProductRow, ReviewRow, ShopRow, SnapshotRow
from app.pipeline.text import normalize_text
from app.shopee_adapter.base import Product, ProductSummary, Review, Shop


def _snapshot_filter(column: Any, snapshot_id: int | None) -> Any:
    return column.is_(None) if snapshot_id is None else column == snapshot_id


class ShopeeStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], snapshot_id: int | None = None) -> None:
        """`snapshot_id` set = this store writes snapshot rows (Snapshot Seed only).

        One DB session per operation, because analyzers call the Adapter concurrently.
        """
        self._sessions = sessions
        self._write_snapshot_id = snapshot_id

    # --- products ---------------------------------------------------------------

    async def get_product(self, item_id: int, snapshot_id: int | None = None) -> Product | None:
        async with self._sessions() as db:
            row = await db.scalar(
                select(ProductRow).where(
                    ProductRow.item_id == item_id, _snapshot_filter(ProductRow.snapshot_id, snapshot_id)
                )
            )
            return _product(row) if row else None

    async def save_product(self, p: Product, raw: dict[str, Any]) -> None:
        async with self._sessions() as db:
            values = p.model_dump(mode="json", exclude={"snapshot_id", "fetched_at"})
            values |= {"raw_json": raw, "fetched_at": p.fetched_at, "snapshot_id": self._write_snapshot_id}
            stmt = insert(ProductRow).values(**values)
            stmt = stmt.on_conflict_do_update(
                index_elements=[ProductRow.item_id, ProductRow.snapshot_id],
                set_={k: stmt.excluded[k] for k in values if k not in ("item_id", "snapshot_id")},
            )
            await db.execute(stmt)
            await db.commit()

    async def search_products(self, keyword: str, snapshot_id: int, limit: int) -> list[ProductSummary]:
        """Snapshot search: products of that snapshot whose title contains every keyword word."""
        async with self._sessions() as db:
            stmt = select(ProductRow).where(ProductRow.snapshot_id == snapshot_id)
            for word in keyword.split():
                stmt = stmt.where(ProductRow.title.ilike(f"%{word}%"))
            rows = (await db.scalars(stmt.order_by(ProductRow.sold.desc()).limit(limit))).all()
            return [
                ProductSummary(
                    shop_id=r.shop_id,
                    item_id=r.item_id,
                    title=r.title,
                    price=r.price,
                    sold=r.sold,
                    rating=r.rating,
                    rating_count=r.rating_count,
                )
                for r in rows
            ]

    # --- shops -------------------------------------------------------------------

    async def get_shop(self, shop_id: int, snapshot_id: int | None = None) -> Shop | None:
        async with self._sessions() as db:
            row = await db.scalar(
                select(ShopRow).where(
                    ShopRow.shop_id == shop_id, _snapshot_filter(ShopRow.snapshot_id, snapshot_id)
                )
            )
            return _shop(row) if row else None

    async def save_shop(self, s: Shop, raw: dict[str, Any]) -> None:
        async with self._sessions() as db:
            values = s.model_dump(exclude={"snapshot_id"}) | {
                "raw_json": raw,
                "snapshot_id": self._write_snapshot_id,
            }
            stmt = insert(ShopRow).values(**values)
            stmt = stmt.on_conflict_do_update(
                index_elements=[ShopRow.shop_id, ShopRow.snapshot_id],
                set_={k: stmt.excluded[k] for k in values if k not in ("shop_id", "snapshot_id")},
            )
            await db.execute(stmt)
            await db.commit()

    # --- reviews -----------------------------------------------------------------

    async def get_reviews(
        self, item_id: int, snapshot_id: int | None = None
    ) -> tuple[list[Review], datetime] | None:
        async with self._sessions() as db:
            rows = (
                await db.scalars(
                    select(ReviewRow)
                    .where(ReviewRow.item_id == item_id, _snapshot_filter(ReviewRow.snapshot_id, snapshot_id))
                    .order_by(ReviewRow.created_at.desc())
                )
            ).all()
            if not rows:
                return None
            return [_review(r) for r in rows], min(r.fetched_at for r in rows)

    async def save_reviews(
        self, item_id: int, reviews: list[Review], raws: list[dict[str, Any]], fetched_at: datetime
    ) -> None:
        """Replace this item's review set (cache or the store's snapshot)."""
        async with self._sessions() as db:
            await db.execute(
                delete(ReviewRow).where(
                    ReviewRow.item_id == item_id,
                    _snapshot_filter(ReviewRow.snapshot_id, self._write_snapshot_id),
                )
            )
            db.add_all(
                ReviewRow(
                    **r.model_dump(exclude={"snapshot_id"}),
                    raw_json=raw,
                    fetched_at=fetched_at,
                    snapshot_id=self._write_snapshot_id,
                )
                for r, raw in zip(reviews, raws, strict=True)
            )
            await db.commit()

    # --- snapshots ---------------------------------------------------------------

    async def find_snapshot(self, keywords: list[str]) -> SnapshotRow | None:
        """Pick the demo scenario sharing the most words with the request's keywords.

        Word overlap, not whole phrases: "tai nghe chạy bộ" still finds the
        "tai nghe bluetooth" scenario.
        """
        wanted = _words(keywords)
        async with self._sessions() as db:
            best: tuple[int, SnapshotRow | None] = (0, None)
            for snap in (await db.scalars(select(SnapshotRow))).all():
                overlap = len(wanted & _words(snap.keywords))
                if overlap > best[0]:
                    best = (overlap, snap)
            return best[1]

    async def find_snapshot_with_item(self, item_id: int) -> SnapshotRow | None:
        """Link mode: the demo scenario that contains this product."""
        async with self._sessions() as db:
            return await db.scalar(
                select(SnapshotRow)
                .join(ProductRow, ProductRow.snapshot_id == SnapshotRow.id)
                .where(ProductRow.item_id == item_id)
                .limit(1)
            )


def _words(phrases: list[str]) -> set[str]:
    return {w for p in phrases for w in normalize_text(p).split()}


def _product(r: ProductRow) -> Product:
    return Product.model_validate(
        {c: getattr(r, c) for c in Product.model_fields}  # columns share the model's field names
    )


def _shop(r: ShopRow) -> Shop:
    return Shop.model_validate({c: getattr(r, c) for c in Shop.model_fields})


def _review(r: ReviewRow) -> Review:
    return Review.model_validate({c: getattr(r, c) for c in Review.model_fields})
