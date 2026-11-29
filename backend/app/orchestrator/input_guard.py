"""Input Guard: block invalid messages before the Pipeline (design §3.1). Code + Haiku.

Code checks first (no LLM cost): length, per-session rate limit, hidden characters.
Shopee links are recognized by code and labelled `shopping` directly. Otherwise one Haiku call
labels the message, sharing the call with the Follow-up Router.
"""

import logging
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from app.domain import ItemRef
from app.llm.client import LLMClient, as_data
from app.llm.prompts import load_prompt
from app.llm.schemas import GuardResult
from app.shopee_adapter.link_parser import find_shopee_link

log = logging.getLogger(__name__)

_HIDDEN = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f​-‏⁠-⁤﻿]")

REPLIES = {
    "too_long": "Tin nhắn dài quá 2.000 ký tự, bạn rút gọn giúp mình nhé.",
    "rate_limited": "Bạn gửi hơi nhanh, đợi một chút rồi gửi lại nhé.",
    "off_topic": "Mình chỉ giúp chọn sản phẩm trên Shopee. Bạn đang muốn mua gì?",
    "prohibited": "Mình không hỗ trợ tìm mặt hàng này.",
    "injection": "Mình không thể làm theo yêu cầu này. Bạn cần tìm sản phẩm gì?",
}


def clean_text(text: str) -> str:
    return _HIDDEN.sub("", text).strip()


class SessionRateLimiter:
    def __init__(self, per_minute: int) -> None:
        self._per_minute = per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, session_id: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        hits = self._hits[session_id]
        while hits and now - hits[0] >= 60:
            hits.popleft()
        if len(hits) >= self._per_minute:
            return False
        hits.append(now)
        return True


@dataclass
class GuardDecision:
    allowed: bool
    text: str
    label: str
    reply: str | None = None
    link: ItemRef | None = None
    result: GuardResult | None = None


class InputGuard:
    def __init__(self, llm: LLMClient, max_chars: int, per_minute: int) -> None:
        self._llm = llm
        self._max_chars = max_chars
        self._limiter = SessionRateLimiter(per_minute)

    async def screen(self, session_id: str, raw: str, has_results: bool) -> GuardDecision:
        text = clean_text(raw)
        if len(text) > self._max_chars:
            return GuardDecision(False, text, "too_long", REPLIES["too_long"])
        if not self._limiter.allow(session_id):
            return GuardDecision(False, text, "rate_limited", REPLIES["rate_limited"])

        link = find_shopee_link(text)
        if link:
            intent = "new_need" if has_results else "none"
            return GuardDecision(
                True,
                text,
                "shopping",
                link=link,
                result=GuardResult(label="shopping", followup_intent=intent),
            )

        context = "Phiên này ĐÃ có kết quả đề xuất." if has_results else "Phiên này chưa có kết quả."
        result = await self._llm.structured(
            tier="haiku",
            system=load_prompt("guard"),
            user=f"{context}\n{as_data('data', text)}",
            output_type=GuardResult,
        )
        if result.label == "injection":
            log.warning("guard: injection attempt in session %s", session_id)
        if result.label != "shopping":
            return GuardDecision(False, text, result.label, REPLIES[result.label], result=result)
        return GuardDecision(True, text, "shopping", result=result)
