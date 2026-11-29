"""Product detail page (design §5, §3.8)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from app.api import deps
from app.orchestrator.orchestrator import Orchestrator

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.get("/{run_id}/products/{item_id}")
async def product_detail(
    run_id: str, item_id: int, session_id: str, orc: Annotated[Orchestrator, Depends(deps.orchestrator)]
) -> dict[str, Any]:
    """All praise/complaints with quotes, per-criterion scores, fit checks, shop, risk flags."""
    r = orc.state(session_id).result
    if not r or r.run_id != run_id or item_id not in r.data.facts:
        raise HTTPException(404, "product not found in this run")
    f, a = r.data.facts[item_id], r.data.analyses[item_id]
    score = next((s for s in r.ranked if s.item_id == item_id), None)
    return {
        "product": f.product.model_dump(mode="json"),
        "shop": f.shop.model_dump(mode="json"),
        "price": r.data.prices[item_id].model_dump(),
        "score": score.model_dump() if score else None,
        "fit_checks": [c.model_dump() for c in a.fit_checks],
        "review_insights": [i.model_dump() for i in a.review_insights],
        "risk_flags": [x.model_dump() for x in a.risk_flags],
        "data_label": r.data_label,
    }
