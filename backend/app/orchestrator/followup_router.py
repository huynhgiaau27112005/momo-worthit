"""Follow-up Router: handle a new message once results exist (design §3.10).

The intent comes from the same Haiku call as the Input Guard (`GuardResult.followup_intent`).
- change_priorities -> recompute weights and totals (no LLM), rerun Recommendation
- ask_product       -> Sonnet answers only from stored fit_checks / review_insights
- new_need          -> back to Intake
"""

import json
from typing import Literal

from app.domain import ProductAnalysis
from app.llm.client import LLMClient, as_data
from app.llm.prompts import load_prompt
from app.llm.schemas import GuardResult

Route = Literal["rescore", "answer", "intake"]


def route(result: GuardResult | None) -> Route:
    match result.followup_intent if result else "new_need":
        case "change_priorities":
            return "rescore"
        case "ask_product":
            return "answer"
        case _:
            return "intake"


async def answer_question(llm: LLMClient, question: str, title: str, analysis: ProductAnalysis) -> str:
    data = {
        "product": title,
        "fit_checks": [c.model_dump() for c in analysis.fit_checks],
        "review_insights": [i.model_dump() for i in analysis.review_insights],
    }
    return await llm.text(
        tier="sonnet",
        system=load_prompt("followup_answer"),
        user=as_data("data", json.dumps(data, ensure_ascii=False)) + "\nCâu hỏi: " + question,
    )
