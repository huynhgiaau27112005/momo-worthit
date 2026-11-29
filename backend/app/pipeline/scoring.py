"""Scoring: "worth buying" score and ranking (design §3.7). Sonnet + code.

Sonnet scores 6 criteria for the whole group in one call; code checks the output, applies
weights, ranks, and keeps high-risk products out of the top 3.
- Changing priorities only reruns `rank` (no LLM call).
- A wallet change rescores only the Value criterion and keeps the other five.
- The same input is never scored twice: results are cached by a hash of the input.
"""

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from statistics import median

from app.domain import (
    NEUTRAL_SCORE,
    UNKNOWN,
    Criterion,
    CriterionScore,
    ProductAnalysis,
    Requirement,
    RiskFlag,
    ScoredProduct,
)
from app.llm.client import LLMClient, as_data
from app.llm.prompts import load_prompt
from app.llm.schemas import ScoringOutput
from app.pipeline.run_data import RunData

CRITERIA: list[Criterion] = list(Criterion)
SEVERITY_ORDER = {"high": 3, "medium": 2, "low": 1}

# What each criterion may cite: fixed data blocks, plus ids of the matching kind of analysis.
CRITERION_EVIDENCE: dict[Criterion, tuple[set[str], tuple[str, ...]]] = {
    Criterion.FIT: ({"product"}, ("fit:",)),
    Criterion.QUALITY: ({"product"}, ("ins:",)),
    Criterion.VALUE: ({"price", "product"}, ("ins:", "fit:")),
    Criterion.SHOP_TRUST: ({"shop"}, ()),
    Criterion.RISK: ({"product", "shop", "price"}, ("flag:",)),
    Criterion.DELIVERY: ({"product"}, ()),
}

_CACHE_MAX = 256
_cache: dict[str, "Scores"] = {}


@dataclass(frozen=True)
class ScoreProblem:
    item_id: int
    criterion: str
    issue: str


Scores = dict[int, dict[str, CriterionScore]]


def hard_filter(
    analyses: list[ProductAnalysis], req: Requirement
) -> tuple[list[ProductAnalysis], dict[int, str]]:
    """Drop products that fail a must-have requirement, before Sonnet sees them."""
    kept, excluded = [], {}
    for a in analyses:
        failed = [f.criterion for f in a.fit_checks if f.required and f.status == "not_met"]
        if failed:
            excluded[a.item_id] = "Không đạt yêu cầu bắt buộc: " + ", ".join(failed)
        else:
            kept.append(a)
    return kept, excluded


def price_outlier_flags(prices: dict[int, int]) -> dict[int, RiskFlag]:
    """Price under 50% of the group median is a medium risk."""
    if len(prices) < 3:
        return {}
    mid = median(prices.values())
    return {
        item_id: RiskFlag(
            id=f"flag:price_outlier:{item_id}",
            code="price_outlier",
            severity="medium",
            evidence=f"Giá {price:,}đ dưới 50% giá giữa của nhóm ({mid:,.0f}đ)",
        )
        for item_id, price in prices.items()
        if price < mid * 0.5
    }


def _allowed(criterion: Criterion, item_evidence: set[str]) -> set[str]:
    base, prefixes = CRITERION_EVIDENCE[criterion]
    return base | {e for e in item_evidence if e.startswith(prefixes)} if prefixes else base


def validate_scores(
    out: ScoringOutput, evidence: dict[int, set[str]], criteria: Iterable[Criterion] = CRITERIA
) -> tuple[Scores, list[ScoreProblem]]:
    """Keep criteria that are complete, in 0-10 and backed by real evidence of the right kind.

    `evidence` maps every expected item_id to the analysis ids it may cite.
    """
    wanted = list(criteria)
    scores: Scores = {item_id: {} for item_id in evidence}
    problems: list[ScoreProblem] = []
    for p in out.products:
        if p.item_id not in evidence:
            continue
        for c in p.criteria:
            if c.criterion not in wanted:
                continue
            crit = Criterion(c.criterion)
            if not 0 <= c.score <= 10:
                problems.append(ScoreProblem(p.item_id, crit, "score out of range"))
            elif not c.evidence_ids or not set(c.evidence_ids) <= _allowed(crit, evidence[p.item_id]):
                problems.append(ScoreProblem(p.item_id, crit, "evidence not found"))
            else:
                scores[p.item_id][crit] = CriterionScore(
                    score=c.score, reason=c.reason, evidence_ids=c.evidence_ids
                )
    for item_id, got in scores.items():
        for name in wanted:
            if name not in got and not any(x.item_id == item_id and x.criterion == name for x in problems):
                problems.append(ScoreProblem(item_id, name, "missing"))
    return scores, problems


def rank(scores: Scores, weights: dict[str, int], flags: dict[int, list[RiskFlag]]) -> list[ScoredProduct]:
    """Fill gaps with 5/10 "Chưa rõ", total = sum(score x weight) / 10, high risk last."""
    ranked = []
    for item_id, crit in scores.items():
        full = {c: crit.get(c) or CriterionScore(score=NEUTRAL_SCORE, reason=UNKNOWN) for c in CRITERIA}
        total = sum(full[c].score * weights.get(c, 0) for c in CRITERIA) / 10
        item_flags = flags.get(item_id, [])
        level = max((f.severity for f in item_flags), key=SEVERITY_ORDER.__getitem__, default=None)
        ranked.append(
            ScoredProduct(
                item_id=item_id,
                criteria=full,
                total=round(total, 1),
                risk_level=level,
                red_warning=level == "high",
            )
        )
    return sorted(ranked, key=lambda p: (p.red_warning, -p.total))


def _scoring_input(data: RunData, item_ids: list[int], req: Requirement) -> str:
    """Only checked, normalized data: no raw descriptions or reviews (design §7, layer 3)."""
    group = []
    for item_id in item_ids:
        f, a = data.facts[item_id], data.analyses[item_id]
        group.append(
            {
                "item_id": item_id,
                "product": {
                    "title": f.product.title,
                    "rating": f.product.rating,
                    "rating_count": f.product.rating_count,
                    "sold": f.product.sold,
                    "ship_from": f.product.ship_from,
                    "return_policy": f.product.return_policy,
                },
                "shop": f.shop.model_dump(
                    mode="json", include={"is_mall", "is_preferred", "response_rate", "joined_at", "rating"}
                ),
                "price": data.prices[item_id].model_dump(
                    include={"list_price", "effective_price", "price_source"}
                ),
                "fit_checks": [c.model_dump() for c in a.fit_checks],
                "review_insights": [
                    i.model_dump(include={"id", "aspect", "polarity", "summary", "mention_count"})
                    for i in a.review_insights
                ],
                "risk_flags": [r.model_dump(include={"id", "code", "severity"}) for r in a.risk_flags],
            }
        )
    need = req.model_dump(include={"product_type", "purpose", "must_have", "nice_to_have", "review_focus"})
    return as_data(
        "data", json.dumps({"need": need, "candidates": group}, ensure_ascii=False, sort_keys=True)
    )


async def score_group(
    llm: LLMClient,
    data: RunData,
    item_ids: list[int],
    req: Requirement,
    only: list[Criterion] | None = None,
    previous: Scores | None = None,
) -> Scores:
    """One Sonnet call for the group; retry once on invalid criteria, then keep what is valid.

    `only` rescores just those criteria (e.g. Value after a wallet change) on top of `previous`.
    """
    criteria = only or CRITERIA
    user = _scoring_input(data, item_ids, req)
    if only:
        user += "\nChỉ chấm lại các tiêu chí: " + ", ".join(only)
    key = hashlib.sha256(user.encode()).hexdigest()

    scores: Scores = _cache.get(key) or {}
    if not scores:
        evidence = {
            i: {c.id for c in data.analyses[i].fit_checks}
            | {x.id for x in data.analyses[i].review_insights}
            | {r.id for r in data.analyses[i].risk_flags}
            for i in item_ids
        }
        prompt = user
        for attempt in range(2):
            out = await llm.structured(
                tier="sonnet",
                system=load_prompt("scoring"),
                user=prompt,
                output_type=ScoringOutput,
                effort="medium",
            )
            new, problems = validate_scores(out, evidence, criteria)
            for item_id, crit in new.items():  # keep valid criteria across attempts
                scores.setdefault(item_id, {}).update(crit)
            if not problems:
                break
            if attempt == 0:
                prompt = (
                    user
                    + "\nLần trước bị lỗi, hãy sửa: "
                    + "; ".join(f"{p.item_id}/{p.criterion}: {p.issue}" for p in problems)
                )
        if len(_cache) >= _CACHE_MAX:
            _cache.pop(next(iter(_cache)))
        _cache[key] = scores

    if previous is None:
        return {i: dict(c) for i, c in scores.items()}
    merged = {i: dict(previous.get(i, {})) for i in item_ids}
    for i, crit in scores.items():
        merged.setdefault(i, {}).update(crit)
    return merged
