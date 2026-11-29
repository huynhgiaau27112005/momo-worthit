"""SSE events: `{seq, type, ts, run_id?, data}` per session (design §5).

Events are kept per session so a reconnecting client can replay from its last `seq`;
`persist` (optional) also writes them to `run_events`.
"""

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

EventType = Literal[
    "assistant_delta",
    "message_rejected",
    "clarify_chips",
    "requirement_card",
    "phase_started",
    "phase_completed",
    "data_source",
    "candidates_found",
    "product_analyzed",
    "flag_raised",
    "recommendation",
    "vouchers_loaded",
    "prices_updated",
    "scores_updated",
    "warning",
    "error",
    "done",
]


class Event(BaseModel):
    seq: int
    type: EventType
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))
    run_id: str | None = None
    data: dict[str, Any] = {}


Persist = Callable[[str, Event], Awaitable[None]]


class EventBus:
    def __init__(self, persist: Persist | None = None) -> None:
        self._history: dict[str, list[Event]] = defaultdict(list)
        self._subscribers: dict[str, set[asyncio.Queue[Event]]] = defaultdict(set)
        self._persist = persist

    async def publish(
        self, session_id: str, type: EventType, data: dict[str, Any] | None = None, run_id: str | None = None
    ) -> Event:
        history = self._history[session_id]
        event = Event(seq=len(history) + 1, type=type, run_id=run_id, data=data or {})
        history.append(event)
        for q in self._subscribers[session_id]:
            q.put_nowait(event)
        if self._persist:
            await self._persist(session_id, event)
        return event

    async def subscribe(self, session_id: str, after_seq: int = 0) -> AsyncIterator[Event]:
        """Replay events after `after_seq`, then stream new ones until the client leaves."""
        queue: asyncio.Queue[Event] = asyncio.Queue()
        self._subscribers[session_id].add(queue)
        try:
            for event in self._history[session_id][after_seq:]:
                yield event
            while True:
                event = await queue.get()
                if event.seq > after_seq:
                    yield event
        finally:
            self._subscribers[session_id].discard(queue)
