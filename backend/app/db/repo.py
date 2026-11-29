"""Writes and reads for working data (sessions, messages, requirements, runs, events) and the
analysis tables the Pipeline owns. Shopee tables are NOT written here (see `store.py`).
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import (
    EffectivePriceRow,
    FitCheckRow,
    MessageRow,
    OAuthLinkRow,
    RequirementRow,
    ReviewInsightRow,
    RiskFlagRow,
    RunEventRow,
    RunRow,
    ScoreRow,
    SessionRow,
)
from app.domain import EffectivePrice, ProductAnalysis, Requirement, ScoredProduct
from app.orchestrator.events import Event


class Repo:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def create_session(self) -> str:
        async with self._sessions() as db:
            row = SessionRow()
            db.add(row)
            await db.commit()
            return row.id

    async def session_exists(self, session_id: str) -> bool:
        async with self._sessions() as db:
            return await db.get(SessionRow, session_id) is not None

    async def add_message(
        self,
        session_id: str,
        role: str,
        text: str,
        ui_payload: dict[str, Any] | None = None,
        guard_label: str | None = None,
    ) -> None:
        async with self._sessions() as db:
            db.add(
                MessageRow(
                    session_id=session_id,
                    role=role,
                    text=text,
                    ui_payload=ui_payload,
                    guard_label=guard_label,
                )
            )
            await db.commit()

    async def save_requirement(
        self, session_id: str, req: Requirement, status: str, requirement_id: str | None
    ) -> str:
        """New version on every change; returns the requirement id."""
        async with self._sessions() as db:
            version = 1
            if requirement_id:
                prev = await db.get(RequirementRow, requirement_id)
                version = (prev.version + 1) if prev else 1
            row = RequirementRow(
                session_id=session_id, status=status, version=version, data=req.model_dump(mode="json")
            )
            db.add(row)
            await db.commit()
            return row.id

    async def create_run(self, session_id: str, requirement_id: str) -> str:
        async with self._sessions() as db:
            row = RunRow(session_id=session_id, requirement_id=requirement_id)
            db.add(row)
            await db.commit()
            return row.id

    async def update_run(self, run_id: str, **fields: Any) -> None:
        async with self._sessions() as db:
            row = await db.get(RunRow, run_id)
            if row:
                for k, v in fields.items():
                    setattr(row, k, v)
                await db.commit()

    async def save_event(self, session_id: str, event: Event) -> None:
        async with self._sessions() as db:
            db.add(
                RunEventRow(
                    session_id=session_id,
                    run_id=event.run_id,
                    seq=event.seq,
                    type=event.type,
                    payload=event.model_dump(mode="json")["data"],
                    ts=event.ts,
                )
            )
            await db.commit()

    async def save_analysis(self, requirement_id: str, analyses: list[ProductAnalysis]) -> None:
        async with self._sessions() as db:
            for a in analyses:
                db.add_all(
                    FitCheckRow(
                        requirement_id=requirement_id,
                        item_id=a.item_id,
                        criterion=c.criterion,
                        status=c.status,
                        quote=c.quote,
                    )
                    for c in a.fit_checks
                )
                db.add_all(
                    ReviewInsightRow(
                        requirement_id=requirement_id,
                        item_id=a.item_id,
                        aspect=i.aspect,
                        polarity=i.polarity,
                        summary=i.summary,
                        mention_count=i.mention_count,
                        review_ids=[q.review_id for q in i.quotes],
                    )
                    for i in a.review_insights
                )
                db.add_all(
                    RiskFlagRow(item_id=a.item_id, code=f.code, severity=f.severity, evidence=f.evidence)
                    for f in a.risk_flags
                )
            await db.commit()

    async def save_prices_and_scores(
        self,
        run_id: str,
        prices: dict[int, EffectivePrice],
        ranked: list[ScoredProduct],
        weights: dict[str, int],
    ) -> None:
        async with self._sessions() as db:
            db.add_all(
                EffectivePriceRow(
                    run_id=run_id,
                    item_id=p.item_id,
                    list_price=p.list_price,
                    effective_price=p.effective_price,
                    voucher_ids=p.voucher_ids,
                    price_source=p.price_source,
                )
                for p in prices.values()
            )
            db.add_all(
                ScoreRow(
                    run_id=run_id,
                    item_id=s.item_id,
                    criteria={c: v.score for c, v in s.criteria.items()},
                    reasons={c: v.reason for c, v in s.criteria.items()},
                    weights=weights,
                    total=s.total,
                    risk_level=s.risk_level,
                    excluded_reason=s.excluded_reason,
                )
                for s in ranked
            )
            await db.commit()

    async def history(self, session_id: str) -> dict[str, Any]:
        async with self._sessions() as db:
            messages = (
                await db.scalars(
                    select(MessageRow).where(MessageRow.session_id == session_id).order_by(MessageRow.id)
                )
            ).all()
            req = await db.scalar(
                select(RequirementRow)
                .where(RequirementRow.session_id == session_id)
                .order_by(RequirementRow.created_at.desc())
                .limit(1)
            )
            run = await db.scalar(
                select(RunRow)
                .where(RunRow.session_id == session_id)
                .order_by(RunRow.created_at.desc())
                .limit(1)
            )
            return {
                "messages": [
                    {"role": m.role, "text": m.text, "ui_payload": m.ui_payload, "created_at": m.created_at}
                    for m in messages
                ],
                "requirement": {"id": req.id, "status": req.status, "version": req.version, "data": req.data}
                if req
                else None,
                "run": {
                    "id": run.id,
                    "phase": run.phase,
                    "status": run.status,
                    "data_source": run.data_source,
                }
                if run
                else None,
            }

    # --- Shopee OAuth link (simulated) -----------------------------------------------

    async def save_oauth_link(
        self, session_id: str, scopes: list[str], token_encrypted: str, expires_at: datetime
    ) -> None:
        async with self._sessions() as db:
            db.add(
                OAuthLinkRow(
                    session_id=session_id,
                    scopes=scopes,
                    token_encrypted=token_encrypted,
                    expires_at=expires_at,
                )
            )
            await db.commit()

    async def revoke_oauth_link(self, session_id: str) -> None:
        """Mark revoked and wipe the stored token."""
        async with self._sessions() as db:
            await db.execute(
                update(OAuthLinkRow)
                .where(OAuthLinkRow.session_id == session_id, OAuthLinkRow.revoked_at.is_(None))
                .values(revoked_at=datetime.now(UTC), token_encrypted="")
            )
            await db.commit()
