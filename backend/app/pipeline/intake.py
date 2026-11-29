"""Intake: understand what the user wants to buy (design §3.2). Sonnet + code.

Sonnet extracts the need and proposes keywords; code computes weights and defaults.
"""

from fractions import Fraction
from typing import Any

from app.domain import DEFAULT_WEIGHTS, ClarifyQuestion, Criterion, ItemRef, Priority, Requirement
from app.llm.client import LLMClient, as_data
from app.llm.prompts import load_prompt
from app.llm.schemas import IntakeExtraction
from app.shopee_adapter.base import Product

PRIORITY_BOOST: dict[Priority, Criterion] = {
    "price": Criterion.VALUE,
    "quality": Criterion.QUALITY,
    "durability": Criterion.QUALITY,
    "fast_delivery": Criterion.DELIVERY,
}
BOOST = 10
MAX_QUESTIONS = 4
LINK_BUDGET_SPREAD = 0.30


def compute_weights(priorities: list[Priority]) -> dict[str, int]:
    """+10 to each prioritized criterion; the others shrink proportionally so the total stays 100.

    Rounding uses the largest-remainder method (ties broken by criterion order).
    """
    chosen = priorities[:2]
    boosted: dict[str, int] = {}
    for p in chosen:
        target = PRIORITY_BOOST[p]
        boosted[target] = boosted.get(target, DEFAULT_WEIGHTS[target]) + BOOST
    if not boosted:
        return dict(DEFAULT_WEIGHTS)

    rest = {c: w for c, w in DEFAULT_WEIGHTS.items() if c not in boosted}
    budget = 100 - sum(boosted.values())
    exact = {c: Fraction(w * budget, sum(rest.values())) for c, w in rest.items()}
    scaled = {c: int(v) for c, v in exact.items()}
    leftover = budget - sum(scaled.values())
    order = list(DEFAULT_WEIGHTS)
    for c in sorted(exact, key=lambda c: (-(exact[c] - scaled[c]), order.index(c)))[:leftover]:
        scaled[c] += 1
    return {c: boosted.get(c, scaled.get(c, 0)) for c in DEFAULT_WEIGHTS}


def review_focus_for(priorities: list[Priority], focus: list[str]) -> list[str]:
    out = list(focus)
    if "durability" in priorities and "độ bền" not in out:
        out.append("độ bền")
    return out


def link_budget(anchor_price: int) -> tuple[int, int]:
    """Link mode: default budget is the anchor price ±30%."""
    return round(anchor_price * (1 - LINK_BUDGET_SPREAD)), round(anchor_price * (1 + LINK_BUDGET_SPREAD))


async def extract(
    llm: LLMClient, message: str, anchor: Product | None = None
) -> tuple[Requirement, list[ClarifyQuestion]]:
    """Draft requirement + the 0-4 chip questions for what is still missing."""
    user = as_data("data", message)
    if anchor:
        user += "\n" + as_data(
            "product", f"{anchor.title}\nDanh mục: {anchor.category}\nGiá: {anchor.price} VND"
        )
    out = await llm.structured(
        tier="sonnet",
        system=load_prompt("intake"),
        user=user,
        output_type=IntakeExtraction,
        effort="low",
    )
    req = Requirement(
        mode="link" if anchor else "need",
        anchor_item=ItemRef(shop_id=anchor.shop_id, item_id=anchor.item_id) if anchor else None,
        product_type=anchor.category or out.product_type if anchor else out.product_type,
        purpose=out.purpose,
        must_have=out.must_have,
        nice_to_have=out.nice_to_have,
        budget_min_vnd=out.budget_min_vnd,
        budget_max_vnd=out.budget_max_vnd,
        priorities=out.priorities[:2],
        search_queries=out.search_queries[:3],
        review_focus=out.review_focus,
    )
    if anchor and req.budget_max_vnd is None:
        req.budget_min_vnd, req.budget_max_vnd = link_budget(anchor.price)
        req.assumptions.append("Ngân sách mặc định: giá sản phẩm gốc ±30%")
    return finalize(req), out.questions[:MAX_QUESTIONS]


def apply_answers(req: Requirement, answers: dict[str, Any]) -> Requirement:
    """Merge chip answers. Skipped questions keep defaults and are listed in `assumptions`."""
    data = req.model_copy(deep=True)
    if "budget_max_vnd" in answers:
        data.budget_max_vnd = int(answers["budget_max_vnd"])
    if "budget_min_vnd" in answers:
        data.budget_min_vnd = int(answers["budget_min_vnd"])
    if "purpose" in answers:
        data.purpose = str(answers["purpose"])
    if "priorities" in answers:
        data.priorities = list(answers["priorities"])[:2]
    if "must_have" in answers:
        data.must_have = list(answers["must_have"])
    if data.budget_max_vnd is None:
        data.assumptions.append("Chưa có ngân sách: không lọc theo giá")
    if not data.priorities:
        data.assumptions.append("Không chọn ưu tiên: dùng trọng số mặc định")
    return finalize(data)


def finalize(req: Requirement) -> Requirement:
    req.weights = compute_weights(req.priorities)
    req.review_focus = review_focus_for(req.priorities, req.review_focus)
    return req
