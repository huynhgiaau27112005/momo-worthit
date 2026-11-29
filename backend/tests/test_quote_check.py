"""Every conclusion must have a verbatim source; fake quotes are dropped (design §3.4, §3.5)."""

from datetime import UTC, datetime

from app.domain import FitCheck, Quote, ReviewInsight
from app.pipeline.product_analyzer import verify_fit_checks
from app.pipeline.review_analyzer import verify_insights
from app.shopee_adapter.base import Review

DESCRIPTION = "Tai nghe chống nước IPX5.  Pin nghe nhạc 8 giờ, sạc nhanh Type-C."


def review(review_id: int, text: str) -> Review:
    return Review(
        review_id=review_id, item_id=1, rating=5, text=text, created_at=datetime(2026, 11, 1, tzinfo=UTC)
    )


def fit(criterion: str, status: str, quote: str | None) -> FitCheck:
    return FitCheck(id=f"fit:{criterion}", criterion=criterion, status=status, quote=quote)  # type: ignore[arg-type]


def test_fit_quote_found_verbatim_is_kept_ignoring_case_and_spacing() -> None:
    [check] = verify_fit_checks([fit("chống nước", "met", "chống nước  ipx5")], DESCRIPTION)
    assert check.status == "met"


def test_fit_quote_not_in_description_becomes_unknown() -> None:
    [check] = verify_fit_checks([fit("pin", "met", "pin 20 giờ")], DESCRIPTION)
    assert check.status == "unknown"
    assert check.quote is None


def test_fit_claim_without_quote_becomes_unknown() -> None:
    [check] = verify_fit_checks([fit("bluetooth 5.3", "not_met", None)], DESCRIPTION)
    assert check.status == "unknown"


def insight(quotes: list[Quote]) -> ReviewInsight:
    return ReviewInsight(
        id="ins:pin", aspect="pin", polarity="positive", summary="Pin tốt", mention_count=2, quotes=quotes
    )


def test_insight_keeps_only_quotes_found_in_their_review() -> None:
    reviews = [review(10, "Pin dùng cả ngày, rất ổn"), review(11, "Giao nhanh")]
    [kept] = verify_insights(
        [
            insight(
                [Quote(review_id=10, text="pin dùng cả ngày"), Quote(review_id=11, text="pin dùng cả ngày")]
            )
        ],
        reviews,
    )
    assert [q.review_id for q in kept.quotes] == [10]


def test_insight_with_no_real_quote_is_dropped() -> None:
    reviews = [review(10, "Giao nhanh")]
    assert verify_insights([insight([Quote(review_id=10, text="pin trâu")])], reviews) == []
    assert verify_insights([insight([Quote(review_id=99, text="Giao nhanh")])], reviews) == []


def test_fit_checks_follow_our_requirement_list_not_the_model_wording() -> None:
    from app.domain import Requirement
    from app.llm.schemas import FitCheckItem, FitCheckOutput
    from app.pipeline.product_analyzer import to_fit_checks

    req = Requirement(
        mode="need", product_type="tai nghe", must_have=["chống nước"], nice_to_have=["pin 8 giờ"]
    )
    out = FitCheckOutput(checks=[FitCheckItem(index=1, status="not_met", quote="không chống nước")])
    checks = to_fit_checks(out, item_id=7, req=req)
    assert [(c.criterion, c.required, c.status) for c in checks] == [
        ("chống nước", True, "not_met"),
        ("pin 8 giờ", False, "unknown"),  # skipped by the model
    ]
