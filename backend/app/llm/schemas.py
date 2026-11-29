"""Structured outputs the LLM must return (design §6). Code validates them afterwards."""

from typing import Literal

from pydantic import BaseModel

from app.domain import ClarifyQuestion, Priority

GuardLabel = Literal["shopping", "off_topic", "prohibited", "injection"]
FollowupIntent = Literal["none", "change_priorities", "ask_product", "new_need"]


class GuardResult(BaseModel):
    """Input Guard + Follow-up Router share one Haiku call per message."""

    label: GuardLabel
    followup_intent: FollowupIntent = "none"
    new_priorities: list[Priority] = []
    product_index: int | None = None  # 1-based card position the user asks about


class IntakeExtraction(BaseModel):
    product_type: str
    purpose: str | None = None
    must_have: list[str] = []
    nice_to_have: list[str] = []
    budget_min_vnd: int | None = None
    budget_max_vnd: int | None = None
    priorities: list[Priority] = []
    search_queries: list[str]
    review_focus: list[str]
    questions: list[ClarifyQuestion] = []  # only for missing info, max 4


class MatchScore(BaseModel):
    item_id: int
    score: float  # 0-10


class MatchScores(BaseModel):
    items: list[MatchScore]


class FitCheckItem(BaseModel):
    index: int  # 1-based number of the requirement in the list given
    status: Literal["met", "not_met", "unknown"]
    quote: str | None = None  # verbatim from the description


class FitCheckOutput(BaseModel):
    checks: list[FitCheckItem]


class InsightQuote(BaseModel):
    review_id: int
    text: str  # verbatim from the review


class InsightItem(BaseModel):
    aspect: str
    polarity: Literal["positive", "negative"]
    summary: str
    mention_count: int
    quotes: list[InsightQuote]


class ReviewSummaryOutput(BaseModel):
    insights: list[InsightItem]


class CriterionItem(BaseModel):
    criterion: str
    score: float
    reason: str
    evidence_ids: list[str]


class ProductScoreItem(BaseModel):
    item_id: int
    criteria: list[CriterionItem]


class ScoringOutput(BaseModel):
    products: list[ProductScoreItem]


class ReasonItem(BaseModel):
    item_id: int
    reason: str


class ReasonOutput(BaseModel):
    reasons: list[ReasonItem]


class VoucherReadItem(BaseModel):
    kind: Literal["discount", "freeship", "coin_cashback"]
    amount: int | None = None
    percent: float | None = None
    max_discount: int | None = None
    min_spend: int = 0
    scope: Literal["platform", "shop", "category", "unknown"] = "unknown"
    scope_name: str | None = None
    expires_at: str | None = None  # ISO date as read from the image


class VoucherReadOutput(BaseModel):
    vouchers: list[VoucherReadItem]
