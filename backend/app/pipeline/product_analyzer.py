"""Product Analyzer: read product + shop facts, check the description against each user
requirement (design §3.4). Code + Haiku.

Price, sold, rating, shop info and shop vouchers come straight from Shopee data, not the LLM.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.domain import Candidate, FitCheck, Requirement, RiskFlag
from app.llm.client import LLMClient, as_data
from app.llm.prompts import load_prompt
from app.llm.schemas import FitCheckOutput
from app.pipeline.text import contains_quote, is_ai_directed
from app.shopee_adapter.base import Product, Shop, ShopeeSource

NEW_SHOP_AGE = timedelta(days=90)


@dataclass
class ProductFacts:
    product: Product
    shop: Shop
    fit_checks: list[FitCheck]
    risk_flags: list[RiskFlag] = field(default_factory=list)


def verify_fit_checks(checks: list[FitCheck], description: str) -> list[FitCheck]:
    """A conclusion whose quote is not verbatim in the description becomes "unknown"."""
    out = []
    for c in checks:
        if c.status != "unknown" and not (c.quote and contains_quote(description, c.quote)):
            c = c.model_copy(update={"status": "unknown", "quote": None})
        out.append(c)
    return out


def to_fit_checks(out: FitCheckOutput, item_id: int, req: Requirement) -> list[FitCheck]:
    """Map the model's answers back onto OUR requirement list by index, so the criterion text
    and the must-have flag come from the Requirement, never from the model's wording.
    Requirements the model skipped become "unknown"."""
    criteria = req.must_have + req.nice_to_have
    answered = {c.index: c for c in out.checks if 1 <= c.index <= len(criteria)}
    checks = []
    for i, criterion in enumerate(criteria, start=1):
        a = answered.get(i)
        checks.append(
            FitCheck(
                id=f"fit:{item_id}:{i}",
                criterion=criterion,
                required=i <= len(req.must_have),
                status=a.status if a else "unknown",
                quote=a.quote if a else None,
            )
        )
    return checks


def shop_age_flag(shop: Shop, now: datetime) -> RiskFlag | None:
    if shop.joined_at and now - shop.joined_at < NEW_SHOP_AGE:
        return RiskFlag(
            id=f"flag:new_shop:{shop.shop_id}",
            code="new_shop",
            severity="low",
            evidence=f"Shop hoạt động từ {shop.joined_at:%d/%m/%Y}",
        )
    return None


def description_flag(product: Product) -> RiskFlag | None:
    if is_ai_directed(product.description):
        return RiskFlag(
            id=f"flag:ai_directed_text:desc:{product.item_id}",
            code="ai_directed_text",
            severity="low",
            evidence="Mô tả sản phẩm chứa câu lệnh nhắm vào AI",
        )
    return None


async def analyze_product(
    llm: LLMClient, source: ShopeeSource, candidate: Candidate, req: Requirement
) -> ProductFacts:
    product = await source.get_product(candidate.shop_id, candidate.item_id)
    shop = await source.get_shop(candidate.shop_id)

    criteria = req.must_have + req.nice_to_have
    checks: list[FitCheck] = []
    if criteria:
        out = await llm.structured(
            tier="haiku",
            system=load_prompt("product_fit"),
            user=as_data("product", f"{product.title}\n\n{product.description}")
            + "\nYêu cầu cần đối chiếu (trả lời theo số thứ tự):\n"
            + "\n".join(f"{i}. {c}" for i, c in enumerate(criteria, start=1)),
            output_type=FitCheckOutput,
        )
        checks = to_fit_checks(out, product.item_id, req)
    flags = [f for f in (shop_age_flag(shop, datetime.now(UTC)), description_flag(product)) if f]
    return ProductFacts(product, shop, verify_fit_checks(checks, product.description), flags)
