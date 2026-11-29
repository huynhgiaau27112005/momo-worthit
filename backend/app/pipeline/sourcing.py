"""Sourcing: find up to 8 candidates on Shopee (design §3.3). Code + Haiku."""

import json
from difflib import SequenceMatcher

from app.domain import Candidate, Requirement
from app.llm.client import LLMClient, as_data
from app.llm.prompts import load_prompt
from app.llm.schemas import MatchScores
from app.pipeline.text import normalize_text
from app.shopee_adapter.base import Product, ProductSummary, ShopeeSource

PER_KEYWORD = 40
MAX_CANDIDATES = 8
BUDGET_SLACK = 1.15  # room for vouchers
BUDGET_SLACK_WITH_WALLET = 1.3
SAME_TITLE_RATIO = 0.85


def filter_results(
    results: list[ProductSummary], req: Requirement, wallet_linked: bool
) -> list[ProductSummary]:
    """Budget filter, drop items without sales or reviews, merge near-duplicates in a shop."""
    cap = None
    if req.budget_max_vnd:
        cap = req.budget_max_vnd * (BUDGET_SLACK_WITH_WALLET if wallet_linked else BUDGET_SLACK)
    kept: dict[int, ProductSummary] = {}
    for r in results:
        if r.sold <= 0 or r.rating_count <= 0:
            continue
        if cap is not None and r.price > cap:
            continue
        kept.setdefault(r.item_id, r)

    out: list[ProductSummary] = []
    for r in sorted(kept.values(), key=lambda x: x.sold, reverse=True):
        title = normalize_text(r.title)
        if any(
            o.shop_id == r.shop_id
            and SequenceMatcher(None, normalize_text(o.title), title).ratio() >= SAME_TITLE_RATIO
            for o in out
        ):
            continue  # keep the one with more sales (already first)
        out.append(r)
    return out


async def find_candidates(
    llm: LLMClient,
    source: ShopeeSource,
    req: Requirement,
    anchor: Product | None = None,
    wallet_linked: bool = False,
) -> list[Candidate]:
    results: list[ProductSummary] = []
    for kw in req.search_queries[:3]:
        results += await source.search(kw, limit=PER_KEYWORD)
    pool = filter_results(results, req, wallet_linked)
    if anchor:
        pool = [p for p in pool if p.item_id != anchor.item_id]
    slots = MAX_CANDIDATES - (1 if anchor else 0)

    scores: dict[int, float] = {}
    if pool:
        listing = [
            {"item_id": p.item_id, "title": p.title, "price": p.price, "specs": p.short_specs} for p in pool
        ]
        need = req.model_dump(include={"product_type", "purpose", "must_have", "nice_to_have"})
        out = await llm.structured(
            tier="haiku",
            system=load_prompt("sourcing_match"),
            user=as_data("data", json.dumps({"need": need, "items": listing}, ensure_ascii=False)),
            output_type=MatchScores,
        )
        scores = {m.item_id: max(0.0, min(10.0, m.score)) for m in out.items}
    best = sorted(pool, key=lambda p: scores.get(p.item_id, 0.0), reverse=True)[:slots]

    candidates = [
        Candidate(
            shop_id=p.shop_id,
            item_id=p.item_id,
            title=p.title,
            price=p.price,
            match_score=scores.get(p.item_id, 0.0),
        )
        for p in best
    ]
    if anchor:
        candidates.insert(
            0,
            Candidate(
                shop_id=anchor.shop_id,
                item_id=anchor.item_id,
                title=anchor.title,
                price=anchor.price,
                match_score=10,
                is_anchor=True,
            ),
        )
    return candidates
