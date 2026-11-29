"""Review Analyzer: praise/complaints on the aspects the user cares about, plus fake-review
and counterfeit signals (design §3.5). Code + Haiku.
"""

import re
from collections import Counter
from datetime import timedelta

from app.domain import Candidate, Quote, Requirement, ReviewInsight, RiskFlag
from app.llm.client import LLMClient, as_data
from app.llm.prompts import load_prompt
from app.llm.schemas import ReviewSummaryOutput
from app.pipeline.text import contains_quote, is_ai_directed, normalize_text
from app.shopee_adapter.base import Review, ShopeeSource

MAX_REVIEWS = 60
SAMPLE_NEWEST, SAMPLE_LOWEST, SAMPLE_MEDIA = 30, 20, 10

# Near-identical reviews: only texts long enough to be distinctive count;
# three plain "ok" / "tốt" reviews are normal, not suspicious.
NEAR_DUPLICATE_MIN = 3
NEAR_DUPLICATE_MIN_CHARS = 15
EMPTY_FIVE_STAR_RATIO = 0.5
# Burst: a 2-day window far denser than the product's usual pace. Comparing with the
# average rate (not the share of the sample) keeps busy products from being flagged.
BURST_WINDOW = timedelta(days=2)
BURST_MIN = 10
BURST_VS_AVERAGE = 5.0
BURST_MIN_SPAN = timedelta(days=30)
MENTION_MIN = 3

COUNTERFEIT = re.compile(r"\bfake\b|hàng giả|không chính hãng|hàng nhái")
NOT_AS_DESCRIBED = re.compile(r"không giống (mô tả|hình)|khác (mô tả|hình)")


def sample_reviews(reviews: list[Review]) -> list[Review]:
    """30 newest + 20 lowest-rated + 10 with photos/videos, de-duplicated (max 60)."""
    newest = sorted(reviews, key=lambda r: r.created_at, reverse=True)[:SAMPLE_NEWEST]
    lowest = sorted(reviews, key=lambda r: (r.rating, -r.created_at.timestamp()))[:SAMPLE_LOWEST]
    media = [r for r in newest if r.has_media] + [r for r in reviews if r.has_media]
    seen: dict[int, Review] = {}
    for r in newest + lowest + media[:SAMPLE_MEDIA]:
        seen.setdefault(r.review_id, r)
    return list(seen.values())[:MAX_REVIEWS]


def strip_ai_directed(reviews: list[Review]) -> tuple[list[Review], list[RiskFlag]]:
    """Reviews containing instructions aimed at the AI are dropped from analysis and flagged."""
    bad = [r for r in reviews if is_ai_directed(r.text)]
    if not bad:
        return reviews, []
    flag = RiskFlag(
        id=f"flag:ai_directed_text:{bad[0].item_id}",
        code="ai_directed_text",
        severity="low",
        evidence=f"{len(bad)} bình luận chứa câu lệnh nhắm vào AI",
    )
    bad_ids = {r.review_id for r in bad}
    return [r for r in reviews if r.review_id not in bad_ids], [flag]


def _burst(reviews: list[Review]) -> int | None:
    """Size of the densest 2-day window, if it is abnormally dense; else None."""
    times = sorted(r.created_at for r in reviews)
    span = times[-1] - times[0]
    if span < BURST_MIN_SPAN:
        return None  # too little history to call anything unusual
    best, start = 0, 0
    for end, t in enumerate(times):
        while t - times[start] >= BURST_WINDOW:
            start += 1
        best = max(best, end - start + 1)
    average = len(times) * (BURST_WINDOW / span)
    return best if best >= BURST_MIN and best >= BURST_VS_AVERAGE * average else None


def review_risk_flags(reviews: list[Review]) -> list[RiskFlag]:
    if not reviews:
        return []
    item = reviews[0].item_id
    flags: list[RiskFlag] = []

    fake_reasons = []
    texts = Counter(
        t for t in (normalize_text(r.text) for r in reviews) if len(t) >= NEAR_DUPLICATE_MIN_CHARS
    )
    if texts and (top := texts.most_common(1)[0][1]) >= NEAR_DUPLICATE_MIN:
        fake_reasons.append(f"{top} bình luận gần như giống hệt nhau")
    fives = [r for r in reviews if r.rating == 5]
    empty = [r for r in fives if not normalize_text(r.text)]
    if fives and len(empty) / len(fives) > EMPTY_FIVE_STAR_RATIO:
        fake_reasons.append(f"{len(empty)}/{len(fives)} bình luận 5 sao không có chữ")
    if burst := _burst(reviews):
        fake_reasons.append(f"{burst} bình luận dồn trong 2 ngày")
    if fake_reasons:
        flags.append(
            RiskFlag(
                id=f"flag:suspected_fake_reviews:{item}",
                code="suspected_fake_reviews",
                severity="high",
                evidence="; ".join(fake_reasons),
            )
        )

    counterfeit = [r for r in reviews if COUNTERFEIT.search(r.text.lower())]
    if len(counterfeit) >= MENTION_MIN:
        flags.append(
            RiskFlag(
                id=f"flag:counterfeit_mentions:{item}",
                code="counterfeit_mentions",
                severity="high",
                evidence=f"{len(counterfeit)} bình luận nhắc hàng giả / không chính hãng",
            )
        )
    differs = [r for r in reviews if NOT_AS_DESCRIBED.search(r.text.lower())]
    if len(differs) >= MENTION_MIN:
        flags.append(
            RiskFlag(
                id=f"flag:not_as_described:{item}",
                code="not_as_described",
                severity="medium",
                evidence=f"{len(differs)} bình luận nói không giống mô tả",
            )
        )
    return flags


def verify_insights(insights: list[ReviewInsight], reviews: list[Review]) -> list[ReviewInsight]:
    """Keep only quotes found verbatim in the review they cite; drop insights left without one."""
    by_id = {r.review_id: r for r in reviews}
    out = []
    for ins in insights:
        quotes = [
            q for q in ins.quotes if q.review_id in by_id and contains_quote(by_id[q.review_id].text, q.text)
        ]
        if quotes:
            out.append(ins.model_copy(update={"quotes": quotes}))
    return out


async def analyze_reviews(
    llm: LLMClient, source: ShopeeSource, candidate: Candidate, req: Requirement
) -> tuple[list[ReviewInsight], list[RiskFlag]]:
    fetched = await source.get_reviews(candidate.shop_id, candidate.item_id, limit=MAX_REVIEWS)
    clean, flags = strip_ai_directed(fetched)
    flags += review_risk_flags(clean)  # signals use every fetched review, not the biased sample
    sample = sample_reviews(clean)
    if not sample or not req.review_focus:
        return [], flags

    out = await llm.structured(
        tier="haiku",
        system=load_prompt("review_summary"),
        user="Khía cạnh cần soi: "
        + ", ".join(req.review_focus)
        + "\n"
        + "\n".join(as_data("review", f"id={r.review_id} sao={r.rating}\n{r.text}") for r in sample),
        output_type=ReviewSummaryOutput,
    )
    by_id = {r.review_id: r for r in sample}
    insights = [
        ReviewInsight(
            id=f"ins:{candidate.item_id}:{i}",
            aspect=x.aspect,
            polarity=x.polarity,
            summary=x.summary,
            mention_count=x.mention_count,
            quotes=[
                Quote(
                    review_id=q.review_id,
                    text=q.text,
                    created_at=f"{by_id[q.review_id].created_at:%d/%m/%Y}" if q.review_id in by_id else None,
                )
                for q in x.quotes
            ],
        )
        for i, x in enumerate(out.insights)
    ]
    return verify_insights(insights, sample), flags
