"""Recommendation: top 3 cards, comparison table, detail data (design §3.8). Code + Sonnet.

Sonnet writes one sentence per product from numbers code hands it; code checks every number
in that sentence exists in the data, rewrites once, then falls back to a fixed template.
"""

import json
import re
from datetime import datetime

from app.domain import (
    Candidate,
    EffectivePrice,
    ProductAnalysis,
    ProductCard,
    Recommendation,
    ScoredProduct,
)
from app.llm.client import LLMClient, as_data
from app.llm.prompts import load_prompt
from app.llm.schemas import ReasonOutput
from app.pipeline.product_analyzer import ProductFacts
from app.pipeline.run_data import RunData

TOP_N = 3
CRITERION_LABELS = {
    "fit": "Phù hợp",
    "quality": "Chất lượng",
    "value": "Giá trị",
    "shop_trust": "Tin cậy shop",
    "risk": "Rủi ro",
    "delivery": "Giao hàng",
}
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def data_label(data_source: str, at: datetime) -> str:
    return f"trực tiếp lúc {at:%H:%M}" if data_source == "live" else f"dữ liệu quét ngày {at:%d/%m}"


def product_url(shop_id: int, item_id: int) -> str:
    return f"https://shopee.vn/product/{shop_id}/{item_id}"


def numbers_in(text: str) -> set[str]:
    """Numbers as digits only ("450.000" and "450,000" -> "450000")."""
    return {re.sub(r"[.,]", "", n) for n in _NUMBER.findall(text)}


def allowed_numbers(facts: dict[str, object]) -> set[str]:
    out: set[str] = set()
    for v in facts.values():
        if isinstance(v, (int, float)):
            out |= {str(int(v)), str(v).replace(".", ""), str(round(float(v), 1)).replace(".", "")}
    return out


def numbers_match(reason: str, facts: dict[str, object]) -> bool:
    return numbers_in(reason) <= allowed_numbers(facts)


def template_reason(facts: dict[str, object]) -> str:
    return f"Điểm đáng mua {facts['total']}/100, giá hiệu lực {facts['effective_price']:,}đ."


def _facts(s: ScoredProduct, f: ProductFacts, price: EffectivePrice) -> dict[str, object]:
    return {
        "total": s.total,
        "effective_price": price.effective_price,
        "list_price": price.list_price,
        "rating": f.product.rating or 0,
        "rating_count": f.product.rating_count,
        "sold": f.product.sold,
        **{f"score_{c}": v.score for c, v in s.criteria.items()},
    }


def build_card(
    s: ScoredProduct,
    cand: Candidate,
    f: ProductFacts,
    a: ProductAnalysis,
    price: EffectivePrice,
    reason: str,
    label: str,
) -> ProductCard:
    pros = [i for i in a.review_insights if i.polarity == "positive"][:2]
    cons = [i for i in a.review_insights if i.polarity == "negative"][:1]
    warnings = [r.evidence for r in a.risk_flags if r.severity in ("high", "medium")]
    return ProductCard(
        item_id=cand.item_id,
        shop_id=cand.shop_id,
        title=f.product.title,
        url=product_url(cand.shop_id, cand.item_id),
        total=s.total,
        list_price=price.list_price,
        effective_price=price.effective_price,
        price_source=price.price_source,
        reason=reason,
        pros=pros,
        cons=cons,
        warnings=warnings,
        data_label=label,
        is_anchor=cand.is_anchor,
    )


def comparison_table(
    cards: list[ProductCard], ranked: dict[int, ScoredProduct], facts: dict[int, ProductFacts]
) -> list[dict[str, str]]:
    """Rows x 3 product columns. Built by code, no LLM."""
    rows = [
        {"row": "Giá hiệu lực", **{str(c.item_id): f"{c.effective_price:,}đ" for c in cards}},
        {"row": "Điểm đáng mua", **{str(c.item_id): f"{c.total}" for c in cards}},
    ]
    for key, label in CRITERION_LABELS.items():
        rows.append(
            {"row": label, **{str(c.item_id): f"{ranked[c.item_id].criteria[key].score:g}" for c in cards}}
        )
    rows.append(
        {"row": "Khen chính", **{str(c.item_id): c.pros[0].summary if c.pros else "-" for c in cards}}
    )
    rows.append({"row": "Chê chính", **{str(c.item_id): c.cons[0].summary if c.cons else "-" for c in cards}})
    rows.append({"row": "Shop", **{str(c.item_id): facts[c.item_id].shop.name for c in cards}})
    return rows


async def write_reasons(llm: LLMClient, facts_by_item: dict[int, dict[str, object]]) -> dict[int, str]:
    """Sonnet writes, code checks numbers; one rewrite, then the fixed template."""
    reasons: dict[int, str] = {}
    pending = dict(facts_by_item)
    for _ in range(2):
        if not pending:
            break
        out = await llm.structured(
            tier="sonnet",
            system=load_prompt("recommend"),
            user=as_data("data", json.dumps({str(k): v for k, v in pending.items()}, ensure_ascii=False)),
            output_type=ReasonOutput,
            effort="medium",
        )
        for r in out.reasons:
            if r.item_id in pending and numbers_match(r.reason, pending[r.item_id]):
                reasons[r.item_id] = r.reason
                del pending[r.item_id]
    for item_id, facts in pending.items():
        reasons[item_id] = template_reason(facts)
    return reasons


async def recommend(
    llm: LLMClient | None, ranked: list[ScoredProduct], data: RunData, label: str
) -> Recommendation:
    """Top 3 safe products (+ the linked product, if any) as cards.

    `llm=None` skips Sonnet and uses the fixed template reason (run out of time).
    """
    cands = data.candidates
    safe = [
        s for s in ranked if not s.red_warning and not s.excluded_reason and not cands[s.item_id].is_anchor
    ]
    top = safe[:TOP_N]
    anchor = next((s for s in ranked if cands[s.item_id].is_anchor and not s.excluded_reason), None)
    chosen = top + ([anchor] if anchor else [])

    card_facts = {s.item_id: _facts(s, data.facts[s.item_id], data.prices[s.item_id]) for s in chosen}
    if llm is None or not chosen:
        reasons = {i: template_reason(f) for i, f in card_facts.items()}
    else:
        reasons = await write_reasons(llm, card_facts)

    def card(s: ScoredProduct) -> ProductCard:
        i = s.item_id
        return build_card(s, cands[i], data.facts[i], data.analyses[i], data.prices[i], reasons[i], label)

    cards = [card(s) for s in top]
    by_id = {s.item_id: s for s in ranked}
    notes = []
    if len(top) < TOP_N:
        notes.append(
            f"Chỉ có {len(top)} sản phẩm đạt yêu cầu và không có rủi ro cao, nên không đề xuất thêm."
        )
    return Recommendation(
        cards=cards,
        anchor_card=card(anchor) if anchor else None,
        comparison=comparison_table(cards, by_id, data.facts) if cards else [],
        notes=notes,
    )
