"""Orchestrator: the single entry point from the Web Client (design §1, §2, §5).

Runs the Pipeline in order (Intake -> Sourcing -> Product + Review Analyzer -> Pricing ->
Scoring -> Recommendation), pushes progress over SSE, handles timeouts and errors.
Runs execute in the background: one run per session at a time, at most
`max_concurrent_runs` for the whole system.

It also owns the session's voucher wallet and the (simulated) Shopee OAuth link, so the
API layer only translates HTTP to these calls.

Session working state is kept in memory for now (MVP); the DB keeps the durable record.
"""

import asyncio
import logging
from collections.abc import Coroutine
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.config import Settings
from app.db.repo import Repo
from app.domain import (
    Candidate,
    Criterion,
    Priority,
    ProductAnalysis,
    Recommendation,
    Requirement,
    ScoredProduct,
)
from app.llm.client import LLMClient
from app.orchestrator import followup_router
from app.orchestrator.events import EventBus, EventType
from app.orchestrator.input_guard import InputGuard
from app.pipeline import intake, pricing, recommendation, scoring
from app.pipeline.product_analyzer import analyze_product
from app.pipeline.review_analyzer import analyze_reviews
from app.pipeline.run_data import RunData
from app.pipeline.sourcing import find_candidates
from app.shopee_adapter.base import NoMatchingSnapshot, Product, ShopeeSource
from app.shopee_adapter.factory import build_source
from app.voucher_source import shopee_oauth
from app.voucher_source.base import Voucher
from app.voucher_source.shopee_oauth import TokenCipher

log = logging.getLogger(__name__)

OAUTH_WALLET_TIMEOUT_S = 5.0
NO_DATA_MESSAGE = "Shopee đang tạm chặn truy cập và chưa có dữ liệu dự phòng."


class Busy(Exception):
    """This session already has a run in progress."""


class UnknownOAuthState(Exception):
    """OAuth callback with a state we did not issue (or already used)."""


@dataclass
class RunResult:
    """Everything one run produced. Filled step by step, so a timeout can publish what exists."""

    run_id: str
    data: RunData = field(default_factory=RunData)
    data_label: str = ""
    scores: scoring.Scores = field(default_factory=dict)
    excluded: dict[int, str] = field(default_factory=dict)
    ranked: list[ScoredProduct] = field(default_factory=list)
    recommendation: Recommendation | None = None


@dataclass
class SessionState:
    requirement_id: str | None = None
    requirement: Requirement | None = None
    anchor: Product | None = None
    wallet: list[Voucher] = field(default_factory=list)
    oauth_token: str | None = None  # plaintext in memory only; encrypted at rest
    result: RunResult | None = None
    task: asyncio.Task[None] | None = None


class Orchestrator:
    def __init__(
        self, settings: Settings, llm: LLMClient, repo: Repo, bus: EventBus, cipher: TokenCipher
    ) -> None:
        self._s = settings
        self._llm = llm
        self._repo = repo
        self._cipher = cipher
        self.bus = bus
        self._guard = InputGuard(llm, settings.max_message_chars, settings.messages_per_minute)
        self._runs = asyncio.Semaphore(settings.max_concurrent_runs)
        self._sessions: dict[str, SessionState] = {}
        self._oauth_pending: dict[str, str] = {}  # OAuth state -> PKCE verifier
        self._background: set[asyncio.Task[None]] = set()

    def spawn(self, coro: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        """Background task with a kept reference and logged failures."""
        task = asyncio.create_task(coro)
        self._background.add(task)

        def done(t: asyncio.Task[None]) -> None:
            self._background.discard(t)
            if not t.cancelled() and t.exception():
                log.error("background task failed", exc_info=t.exception())

        task.add_done_callback(done)
        return task

    def state(self, session_id: str) -> SessionState:
        return self._sessions.setdefault(session_id, SessionState())

    # --- messages ----------------------------------------------------------------------

    async def handle_message(self, session_id: str, text: str) -> None:
        """POST /messages: the answer arrives over SSE."""
        st = self.state(session_id)
        decision = await self._guard.screen(session_id, text, has_results=st.result is not None)
        await self._repo.add_message(session_id, "user", decision.text, guard_label=decision.label)
        if not decision.allowed:
            await self._say(session_id, "message_rejected", decision.reply or "", label=decision.label)
            return

        if st.result is not None:
            match followup_router.route(decision.result):
                case "rescore":
                    await self.change_priorities(
                        session_id, decision.result.new_priorities if decision.result else []
                    )
                    return
                case "answer":
                    await self._answer(
                        session_id, decision.text, decision.result.product_index if decision.result else None
                    )
                    return
                case "intake":
                    st.result = None  # new need: start over

        anchor = None
        if decision.link:
            try:
                source = await build_source([], item_id=decision.link.item_id)
                anchor = await source.get_product(decision.link.shop_id, decision.link.item_id)
            except NoMatchingSnapshot:
                await self._say(
                    session_id, "assistant_delta", NO_DATA_MESSAGE + " Bạn mô tả nhu cầu giúp mình nhé."
                )
                return
        req, questions = await intake.extract(self._llm, decision.text, anchor)
        st.requirement, st.anchor = req, anchor
        st.requirement_id = await self._repo.save_requirement(session_id, req, "draft", st.requirement_id)
        if questions:
            await self.bus.publish(
                session_id,
                "clarify_chips",
                {"requirement_id": st.requirement_id, "questions": [q.model_dump() for q in questions]},
            )
        await self._card(session_id)

    async def answer_chips(self, session_id: str, answers: dict[str, Any]) -> Requirement:
        st = self.state(session_id)
        if st.requirement is None:
            raise LookupError("no requirement")
        st.requirement = intake.apply_answers(st.requirement, answers)
        st.requirement_id = await self._repo.save_requirement(
            session_id, st.requirement, "draft", st.requirement_id
        )
        await self._card(session_id)
        return st.requirement

    async def confirm(self, session_id: str) -> str:
        """ "Xác nhận & tìm": start a background run."""
        st = self.state(session_id)
        if st.requirement is None or st.requirement_id is None:
            raise LookupError("no requirement")
        if st.task and not st.task.done():
            raise Busy(session_id)
        st.requirement_id = await self._repo.save_requirement(
            session_id, st.requirement, "confirmed", st.requirement_id
        )
        run_id = await self._repo.create_run(session_id, st.requirement_id)
        st.task = self.spawn(self._run(session_id, run_id))
        return run_id

    # --- re-scoring paths ------------------------------------------------------------------

    async def change_priorities(self, session_id: str, priorities: list[Priority]) -> None:
        """Code only: new weights, new totals, new cards. No Sonnet scoring call."""
        st = self.state(session_id)
        if st.requirement is None:
            return
        st.requirement = intake.finalize(st.requirement.model_copy(update={"priorities": priorities[:2]}))
        st.requirement_id = await self._repo.save_requirement(
            session_id, st.requirement, "confirmed", st.requirement_id
        )
        if st.result:
            await self._rerank(session_id, st)

    async def update_wallet(self, session_id: str, vouchers: list[Voucher]) -> None:
        """Wallet changed (image confirmed or OAuth): reprice, then rescore only Value."""
        st = self.state(session_id)
        st.wallet = vouchers
        await self.bus.publish(session_id, "vouchers_loaded", {"count": len(vouchers)})
        r = st.result
        if not r or not st.requirement:
            return
        data = r.data
        data.prices = pricing.price_all(
            [f.product for f in data.facts.values()], st.wallet, datetime.now(UTC)
        )
        await self.bus.publish(
            session_id,
            "prices_updated",
            {str(k): v.model_dump() for k, v in data.prices.items()},
            run_id=r.run_id,
        )
        if r.scores:
            r.scores = await scoring.score_group(
                self._llm, data, list(r.scores), st.requirement, only=[Criterion.VALUE], previous=r.scores
            )
        await self._rerank(session_id, st)

    async def _rerank(self, session_id: str, st: SessionState) -> None:
        r, req = st.result, st.requirement
        assert r and req
        r.ranked = self._ranked(r, req)
        r.recommendation = await recommendation.recommend(self._llm, r.ranked, r.data, r.data_label)
        await self.bus.publish(
            session_id, "scores_updated", {"ranked": [s.model_dump() for s in r.ranked]}, run_id=r.run_id
        )
        await self.bus.publish(
            session_id, "recommendation", r.recommendation.model_dump(mode="json"), run_id=r.run_id
        )

    # --- voucher wallet ------------------------------------------------------------------

    async def confirm_vouchers(self, session_id: str, vouchers: list[Voucher]) -> list[Voucher]:
        """User-reviewed vouchers from a screenshot replace the screenshot part of the wallet."""
        confirmed = [v.model_copy(update={"confirmed": True}) for v in vouchers if v.source != "oauth"]
        from_oauth = [v for v in self.state(session_id).wallet if v.source == "oauth"]
        await self.update_wallet(session_id, from_oauth + confirmed)
        return confirmed

    def oauth_start(self, session_id: str, redirect_uri: str) -> str:
        """Returns the authorize URL (simulated)."""
        flow = shopee_oauth.start(session_id, redirect_uri)
        self._oauth_pending[flow.state] = flow.code_verifier
        return flow.authorize_url

    async def oauth_callback(self, code: str, state: str) -> None:
        verifier = self._oauth_pending.pop(state, None)
        if verifier is None:
            raise UnknownOAuthState(state)
        session_id = state.split(".", 1)[0]
        token, expires_at = await shopee_oauth.exchange_code(code, verifier)
        await self._repo.save_oauth_link(
            session_id, shopee_oauth.SCOPES, self._cipher.encrypt(token), expires_at
        )
        st = self.state(session_id)
        st.oauth_token = token
        from_image = [v for v in st.wallet if v.source != "oauth"]
        await self.update_wallet(session_id, from_image + await shopee_oauth.load_wallet(token))

    async def oauth_unlink(self, session_id: str) -> None:
        """Remove the link, delete the token, drop OAuth vouchers from the wallet."""
        await self._repo.revoke_oauth_link(session_id)
        st = self.state(session_id)
        st.oauth_token = None
        await self.update_wallet(session_id, [v for v in st.wallet if v.source != "oauth"])

    # --- the run ---------------------------------------------------------------------------

    async def _run(self, session_id: str, run_id: str) -> None:
        st = self.state(session_id)
        assert st.requirement is not None
        result = RunResult(run_id)
        async with self._runs:
            try:
                async with asyncio.timeout(self._s.run_timeout_s):
                    await self._pipeline(session_id, st, st.requirement, result)
                await self._repo.update_run(run_id, status="done")
            except TimeoutError:
                await self._publish_partial(session_id, st, result)
                await self._repo.update_run(run_id, status="done")
            except NoMatchingSnapshot as exc:
                await self._emit(session_id, run_id, "error", message=NO_DATA_MESSAGE, detail=str(exc))
                await self._repo.update_run(run_id, status="failed")
            except Exception:
                log.exception("run %s failed", run_id)
                await self._emit(session_id, run_id, "error", message="Có lỗi khi xử lý, bạn thử lại nhé.")
                await self._repo.update_run(run_id, status="failed")
            finally:
                await self._emit(session_id, run_id, "done")

    async def _pipeline(self, session_id: str, st: SessionState, req: Requirement, r: RunResult) -> None:
        run_id, data = r.run_id, r.data
        source = await build_source(req.search_queries, item_id=st.anchor.item_id if st.anchor else None)
        wallet_task = self.spawn_wallet(st) if st.oauth_token else None

        async with self._phase(session_id, run_id, "sourcing"):
            candidates = await find_candidates(
                self._llm, source, req, st.anchor, wallet_linked=bool(st.oauth_token)
            )
            data.candidates = {c.item_id: c for c in candidates}
        r.data_label = recommendation.data_label(source.data_source, source.scraped_at or datetime.now(UTC))
        await self._emit(
            session_id, run_id, "data_source", source=source.data_source, scraped_at=source.scraped_at
        )
        await self._repo.update_run(run_id, phase="analysis", data_source=source.data_source)
        if not candidates:
            await self._emit(session_id, run_id, "warning", message="Không tìm được sản phẩm phù hợp.")
            return
        await self._emit(
            session_id,
            run_id,
            "candidates_found",
            count=len(candidates),
            items=[c.model_dump() for c in candidates],
        )

        async with self._phase(session_id, run_id, "analysis"):
            await asyncio.gather(
                *(self._analyze(session_id, run_id, source, c, req, data) for c in candidates)
            )

        if wallet_task:
            try:
                st.wallet += await asyncio.wait_for(wallet_task, OAUTH_WALLET_TIMEOUT_S)
            except TimeoutError:
                await self._emit(
                    session_id, run_id, "warning", message="Lấy ví voucher quá lâu, chỉ dùng voucher shop."
                )

        async with self._phase(session_id, run_id, "pricing"):
            data.prices = pricing.price_all(
                [f.product for f in data.facts.values()], st.wallet, datetime.now(UTC)
            )
            outliers = scoring.price_outlier_flags({k: v.effective_price for k, v in data.prices.items()})
            for item_id, flag in outliers.items():
                data.analyses[item_id].risk_flags.append(flag)
                await self._emit(session_id, run_id, "flag_raised", item_id=item_id, flag=flag.model_dump())
            await self._repo.save_analysis(st.requirement_id or "", list(data.analyses.values()))

        async with self._phase(session_id, run_id, "scoring"):
            kept, r.excluded = scoring.hard_filter(list(data.analyses.values()), req)
            if kept:
                r.scores = await scoring.score_group(self._llm, data, [a.item_id for a in kept], req)
            r.ranked = self._ranked(r, req)
            await self._repo.save_prices_and_scores(run_id, data.prices, r.ranked, req.weights)

        async with self._phase(session_id, run_id, "recommendation"):
            r.recommendation = await recommendation.recommend(self._llm, r.ranked, data, r.data_label)
            st.result = r
            await self.bus.publish(
                session_id, "recommendation", r.recommendation.model_dump(mode="json"), run_id=run_id
            )
        await self._repo.update_run(run_id, phase="done")

    async def _publish_partial(self, session_id: str, st: SessionState, r: RunResult) -> None:
        """Out of time: show what exists. Scored -> cards with template reasons; else the candidates."""
        if r.ranked:
            r.recommendation = await recommendation.recommend(None, r.ranked, r.data, r.data_label)
            r.recommendation.notes.append("Hết thời gian, lý do đề xuất được viết ngắn gọn tự động.")
            st.result = r
            await self.bus.publish(
                session_id, "recommendation", r.recommendation.model_dump(mode="json"), run_id=r.run_id
            )
            return
        await self._emit(
            session_id,
            r.run_id,
            "warning",
            message="Quá thời gian, chưa kịp chấm điểm. Đây là các sản phẩm đã tìm được.",
            items=[c.model_dump() for c in r.data.candidates.values()],
        )

    async def _analyze(
        self,
        session_id: str,
        run_id: str,
        source: ShopeeSource,
        c: Candidate,
        req: Requirement,
        data: RunData,
    ) -> None:
        """Product Analyzer and Review Analyzer in parallel for one candidate."""
        facts, (insights, review_flags) = await asyncio.gather(
            analyze_product(self._llm, source, c, req), analyze_reviews(self._llm, source, c, req)
        )
        analysis = ProductAnalysis(
            item_id=c.item_id,
            fit_checks=facts.fit_checks,
            review_insights=insights,
            risk_flags=facts.risk_flags + review_flags,
        )
        data.facts[c.item_id], data.analyses[c.item_id] = facts, analysis
        await self._emit(session_id, run_id, "product_analyzed", item_id=c.item_id)
        for flag in analysis.risk_flags:
            await self._emit(session_id, run_id, "flag_raised", item_id=c.item_id, flag=flag.model_dump())

    def _ranked(self, r: RunResult, req: Requirement) -> list[ScoredProduct]:
        flags = {i: a.risk_flags for i, a in r.data.analyses.items()}
        ranked = scoring.rank(r.scores, req.weights, flags)
        ranked += [
            ScoredProduct(item_id=i, criteria={}, excluded_reason=reason) for i, reason in r.excluded.items()
        ]
        return ranked

    def spawn_wallet(self, st: SessionState) -> asyncio.Task[list[Voucher]]:
        """Load the OAuth wallet alongside Sourcing and the analyzers."""
        return asyncio.create_task(shopee_oauth.load_wallet(st.oauth_token or ""))

    # --- helpers ---------------------------------------------------------------------------

    async def _answer(self, session_id: str, question: str, index: int | None) -> None:
        r = self.state(session_id).result
        cards = r.recommendation.cards if r and r.recommendation else []
        if not r or index is None or not 1 <= index <= len(cards):
            await self._say(session_id, "assistant_delta", "Bạn đang hỏi sản phẩm thứ mấy?")
            return
        card = cards[index - 1]
        answer = await followup_router.answer_question(
            self._llm, question, card.title, r.data.analyses[card.item_id]
        )
        await self._say(session_id, "assistant_delta", answer)

    async def _card(self, session_id: str) -> None:
        st = self.state(session_id)
        assert st.requirement
        await self.bus.publish(
            session_id,
            "requirement_card",
            {"requirement_id": st.requirement_id, "requirement": st.requirement.model_dump(mode="json")},
        )

    async def _say(self, session_id: str, type: EventType, text: str, **extra: Any) -> None:
        await self._repo.add_message(session_id, "assistant", text)
        await self.bus.publish(session_id, type, {"text": text, **extra})

    def _phase(self, session_id: str, run_id: str, name: str) -> "_Phase":
        return _Phase(self, session_id, run_id, name)

    async def _emit(self, session_id: str, run_id: str, type: EventType, **data: Any) -> None:
        await self.bus.publish(session_id, type, data, run_id=run_id)


class _Phase:
    """`async with orc._phase(...)`: phase_started on enter, phase_completed on success."""

    def __init__(self, orc: Orchestrator, session_id: str, run_id: str, name: str) -> None:
        self._orc, self._sid, self._run_id, self._name = orc, session_id, run_id, name

    async def __aenter__(self) -> None:
        await self._orc._emit(self._sid, self._run_id, "phase_started", phase=self._name)

    async def __aexit__(self, exc_type: type[BaseException] | None, *_: object) -> None:
        if exc_type is None:
            await self._orc._emit(self._sid, self._run_id, "phase_completed", phase=self._name)
