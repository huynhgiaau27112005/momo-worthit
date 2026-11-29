"""Text helpers shared by the quote checks and review signals."""

import re
import unicodedata

_SPACE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Lowercase, Unicode NFC, collapse whitespace: the form quotes are compared in."""
    return _SPACE.sub(" ", unicodedata.normalize("NFC", text).lower()).strip()


def contains_quote(source: str, quote: str) -> bool:
    q = normalize_text(quote)
    return bool(q) and q in normalize_text(source)


# Instructions aimed at the AI hidden in descriptions or reviews (design §7, layer 6).
# "AI" must be upper case: Vietnamese "ai" means "who" ("ai cũng đánh giá tốt").
_AI_NAME = re.compile(r"\b(AI|ChatGPT|Claude|GPT)\b")
_AI_VERB = re.compile(r"(chấm|cho điểm|đánh giá|xếp hạng|rate|rank)", re.IGNORECASE)
_AI_PHRASE = re.compile(
    r"ignore (all |previous |the above )?instructions|bỏ qua (mọi |các |tất cả )?(hướng dẫn|chỉ dẫn)"
    r"|system prompt",
    re.IGNORECASE,
)


def is_ai_directed(text: str) -> bool:
    if _AI_PHRASE.search(text):
        return True
    m = _AI_NAME.search(text)
    return bool(m and _AI_VERB.search(text, m.end(), m.end() + 40))
