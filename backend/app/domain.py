"""Domain types shared by the Pipeline phases (design §3, §4).

Shopee data types live in `shopee_adapter/base.py`; voucher types in `voucher_source/base.py`.
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

UNKNOWN = "Chưa rõ"
NEUTRAL_SCORE = 5.0


class Criterion(StrEnum):
    """The 6 scoring criteria (design §3.7). Values are the keys used in `weights`."""

    FIT = "fit"
    QUALITY = "quality"
    VALUE = "value"
    SHOP_TRUST = "shop_trust"
    RISK = "risk"
    DELIVERY = "delivery"


DEFAULT_WEIGHTS: dict[str, int] = {
    Criterion.FIT: 25,
    Criterion.QUALITY: 25,
    Criterion.VALUE: 20,
    Criterion.SHOP_TRUST: 15,
    Criterion.RISK: 10,
    Criterion.DELIVERY: 5,
}

Priority = Literal["price", "quality", "durability", "fast_delivery"]
VoucherKind = Literal["discount", "freeship", "coin_cashback"]


class ItemRef(BaseModel):
    shop_id: int
    item_id: int


class Requirement(BaseModel):
    """What the user wants to buy (design §4)."""

    mode: Literal["need", "link"]
    anchor_item: ItemRef | None = None
    product_type: str
    purpose: str | None = None
    must_have: list[str] = []
    nice_to_have: list[str] = []
    budget_min_vnd: int | None = None
    budget_max_vnd: int | None = None
    priorities: list[Priority] = Field(default=[], max_length=2)
    # filled by the system
    search_queries: list[str] = []
    review_focus: list[str] = []
    weights: dict[str, int] = Field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    assumptions: list[str] = []


class ClarifyQuestion(BaseModel):
    """A follow-up question shown as chips (design §3.2)."""

    key: Literal["budget", "purpose", "priorities", "must_have"]
    question: str
    chips: list[str]


class Candidate(BaseModel):
    """A product kept by Sourcing (design §3.3)."""

    shop_id: int
    item_id: int
    title: str
    price: int
    match_score: float = 0.0
    is_anchor: bool = False


FitStatus = Literal["met", "not_met", "unknown"]


class FitCheck(BaseModel):
    """One user requirement checked against the description (design §3.4)."""

    id: str
    criterion: str
    required: bool = False  # user marked it must-have
    status: FitStatus
    quote: str | None = None


class Quote(BaseModel):
    review_id: int
    text: str
    created_at: str | None = None


class ReviewInsight(BaseModel):
    """One praise/complaint on an aspect, backed by quotes (design §3.5)."""

    id: str
    aspect: str
    polarity: Literal["positive", "negative"]
    summary: str
    mention_count: int
    quotes: list[Quote]


RiskSeverity = Literal["high", "medium", "low"]


class RiskFlag(BaseModel):
    """A risk signal computed by code (design §3.5, §3.7)."""

    id: str
    code: str
    severity: RiskSeverity
    evidence: str


class ProductAnalysis(BaseModel):
    """Everything Product Analyzer + Review Analyzer know about one candidate."""

    item_id: int
    fit_checks: list[FitCheck] = []
    review_insights: list[ReviewInsight] = []
    risk_flags: list[RiskFlag] = []


PriceSource = Literal["list", "shop_voucher", "wallet_voucher"]


class EffectivePrice(BaseModel):
    """Output of Pricing (design §3.6)."""

    item_id: int
    list_price: int
    effective_price: int
    voucher_ids: list[str] = []
    price_source: PriceSource = "list"
    notes: list[str] = []


class CriterionScore(BaseModel):
    score: float
    reason: str
    evidence_ids: list[str] = []


class ScoredProduct(BaseModel):
    """One row of the ranked list (design §3.7)."""

    item_id: int
    criteria: dict[str, CriterionScore]
    total: float = 0.0
    risk_level: RiskSeverity | None = None
    red_warning: bool = False
    excluded_reason: str | None = None


class ProductCard(BaseModel):
    """A product card shown to the user (design §3.8)."""

    item_id: int
    shop_id: int
    title: str
    url: str
    total: float
    list_price: int
    effective_price: int
    price_source: PriceSource
    price_note: str = "Giá thật có thể khác khi thanh toán"
    reason: str
    pros: list[ReviewInsight] = []
    cons: list[ReviewInsight] = []
    warnings: list[str] = []
    data_label: str
    is_anchor: bool = False


class Recommendation(BaseModel):
    cards: list[ProductCard]
    anchor_card: ProductCard | None = None
    comparison: list[dict[str, str]] = []
    notes: list[str] = []
