"""PostgreSQL tables (design §4).

Ownership rules:
- `products`, `shops`, `reviews` hold NORMALIZED Shopee data and are written only by
  the Shopee Adapter (`shopee_adapter/store.py`).
- `fit_checks`, `review_insights`, `risk_flags`, `effective_prices`, `scores` are written
  only by the Pipeline.
- Cache and snapshot share the Shopee tables: `snapshot_id` NULL = regular cache (refreshed
  after 24h by `fetched_at`), set = demo data that the cache never overwrites.
  Unique keys use NULLS NOT DISTINCT (PostgreSQL 15+) so there is one cache row per item.
"""

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.schema import Index

Json = JSON().with_variant(JSONB(), "postgresql")


def _uuid() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --- working data -----------------------------------------------------------


class SessionRow(TimestampMixin, Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)


class MessageRow(TimestampMixin, Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user / assistant
    text: Mapped[str] = mapped_column(Text, default="")
    ui_payload: Mapped[dict[str, Any] | None] = mapped_column(Json, nullable=True)
    guard_label: Mapped[str | None] = mapped_column(String(16), nullable=True)


class RequirementRow(TimestampMixin, Base):
    __tablename__ = "requirements"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft / confirmed
    version: Mapped[int] = mapped_column(Integer, default=1)
    data: Mapped[dict[str, Any]] = mapped_column(Json)  # app.domain.Requirement


class SnapshotRow(Base):
    """A saved demo scenario (Snapshot Seed, demo only)."""

    __tablename__ = "snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scenario: Mapped[str] = mapped_column(String(64), unique=True)
    keywords: Mapped[list[str]] = mapped_column(Json)
    scraped_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RunRow(TimestampMixin, Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    requirement_id: Mapped[str] = mapped_column(ForeignKey("requirements.id"))
    phase: Mapped[str] = mapped_column(String(32), default="sourcing")
    status: Mapped[str] = mapped_column(String(16), default="running")  # running / done / failed
    data_source: Mapped[str] = mapped_column(String(16), default="live")  # live / snapshot
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class RunEventRow(Base):
    """SSE events, replayed when the client reconnects."""

    __tablename__ = "run_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str | None] = mapped_column(ForeignKey("runs.id"), nullable=True)
    seq: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict[str, Any]] = mapped_column(Json)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --- Shopee data (written only by the Shopee Adapter) ----------------------


class ShopRow(Base):
    __tablename__ = "shops"
    __table_args__ = (
        Index(
            "uq_shops_shop_snapshot",
            "shop_id",
            "snapshot_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(BigInteger, index=True)
    name: Mapped[str] = mapped_column(String(255))
    is_mall: Mapped[bool] = mapped_column(Boolean, default=False)
    is_preferred: Mapped[bool] = mapped_column(Boolean, default=False)
    response_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_json: Mapped[dict[str, Any] | None] = mapped_column(Json, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class ProductRow(Base):
    __tablename__ = "products"
    __table_args__ = (
        Index(
            "uq_products_item_snapshot",
            "item_id",
            "snapshot_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(BigInteger, index=True)
    shop_id: Mapped[int] = mapped_column(BigInteger, index=True)
    title: Mapped[str] = mapped_column(String(512))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str | None] = mapped_column(String(255), nullable=True)
    price: Mapped[int] = mapped_column(BigInteger)
    price_before_discount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    sold: Mapped[int] = mapped_column(Integer, default=0)
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    rating_count: Mapped[int] = mapped_column(Integer, default=0)
    variations: Mapped[list[str]] = mapped_column(Json, default=list)
    specs: Mapped[dict[str, str]] = mapped_column(Json, default=dict)
    ship_from: Mapped[str | None] = mapped_column(String(255), nullable=True)
    return_policy: Mapped[str | None] = mapped_column(String(255), nullable=True)
    shop_vouchers: Mapped[list[dict[str, Any]]] = mapped_column(Json, default=list)
    raw_json: Mapped[dict[str, Any] | None] = mapped_column(Json, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


class ReviewRow(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        Index(
            "uq_reviews_review_snapshot",
            "review_id",
            "snapshot_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(BigInteger, index=True)
    item_id: Mapped[int] = mapped_column(BigInteger, index=True)
    rating: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text, default="")
    has_media: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    raw_json: Mapped[dict[str, Any] | None] = mapped_column(Json, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)


# --- analysis data (written only by the Pipeline) ---------------------------


class FitCheckRow(Base):
    __tablename__ = "fit_checks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    requirement_id: Mapped[str] = mapped_column(ForeignKey("requirements.id"), index=True)
    item_id: Mapped[int] = mapped_column(BigInteger, index=True)
    criterion: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(16))  # met / not_met / unknown
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)


class ReviewInsightRow(Base):
    __tablename__ = "review_insights"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    requirement_id: Mapped[str] = mapped_column(ForeignKey("requirements.id"), index=True)
    item_id: Mapped[int] = mapped_column(BigInteger, index=True)
    aspect: Mapped[str] = mapped_column(String(255))
    polarity: Mapped[str] = mapped_column(String(16))
    summary: Mapped[str] = mapped_column(Text)
    mention_count: Mapped[int] = mapped_column(Integer, default=0)
    review_ids: Mapped[list[int]] = mapped_column(Json, default=list)


class RiskFlagRow(Base):
    __tablename__ = "risk_flags"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(BigInteger, index=True)
    code: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16))
    evidence: Mapped[str] = mapped_column(Text)


class ScoreRow(Base):
    __tablename__ = "scores"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int] = mapped_column(BigInteger)
    criteria: Mapped[dict[str, float]] = mapped_column(Json)
    reasons: Mapped[dict[str, str]] = mapped_column(Json)
    weights: Mapped[dict[str, int]] = mapped_column(Json)
    total: Mapped[float] = mapped_column(Float)
    risk_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    excluded_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


# --- pricing data -------------------------------------------------------------


class VoucherRow(TimestampMixin, Base):
    __tablename__ = "vouchers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source: Mapped[str] = mapped_column(String(16))  # shop / screenshot / oauth
    session_id: Mapped[str | None] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=True
    )
    shop_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    kind: Mapped[str] = mapped_column(String(16))
    amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_discount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    min_spend: Mapped[int] = mapped_column(BigInteger, default=0)
    scope: Mapped[str] = mapped_column(String(16), default="unknown")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)


class EffectivePriceRow(Base):
    __tablename__ = "effective_prices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int] = mapped_column(BigInteger)
    list_price: Mapped[int] = mapped_column(BigInteger)
    effective_price: Mapped[int] = mapped_column(BigInteger)
    voucher_ids: Mapped[list[str]] = mapped_column(Json, default=list)
    price_source: Mapped[str] = mapped_column(String(16))


class OAuthLinkRow(TimestampMixin, Base):
    __tablename__ = "oauth_links"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(32), default="shopee")
    scopes: Mapped[list[str]] = mapped_column(Json, default=list)
    token_encrypted: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
