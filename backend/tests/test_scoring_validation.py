"""Code checks Sonnet's scores, applies weights and the high-risk rule (design §3.7)."""

from app.domain import DEFAULT_WEIGHTS, UNKNOWN, Criterion, FitCheck, ProductAnalysis, Requirement, RiskFlag
from app.llm.schemas import CriterionItem, ProductScoreItem, ScoringOutput
from app.pipeline.scoring import hard_filter, price_outlier_flags, rank, validate_scores

ALL = list(DEFAULT_WEIGHTS)


DEFAULT_EVIDENCE = {"shop_trust": "shop", "value": "price"}


def item(item_id: int, scores: dict[str, float]) -> ProductScoreItem:
    return ProductScoreItem(
        item_id=item_id,
        criteria=[
            CriterionItem(
                criterion=c, score=s, reason=f"lý do {c}", evidence_ids=[DEFAULT_EVIDENCE.get(c, "product")]
            )
            for c, s in scores.items()
        ],
    )


EVIDENCE = {1: {"product", "shop", "fit:1:0"}, 2: {"product", "shop"}}


def test_valid_scores_pass_and_total_uses_weights() -> None:
    out = ScoringOutput(products=[item(1, dict.fromkeys(ALL, 8.0)), item(2, dict.fromkeys(ALL, 6.0))])
    scores, problems = validate_scores(out, EVIDENCE)
    assert problems == []
    ranked = rank(scores, DEFAULT_WEIGHTS, flags={})
    assert [(p.item_id, p.total) for p in ranked] == [(1, 80.0), (2, 60.0)]


def test_bad_criteria_are_reported_and_then_scored_neutral() -> None:
    bad = dict.fromkeys(ALL, 8.0) | {"value": 14.0}  # out of range
    del bad["delivery"]  # missing
    p1 = item(1, bad)
    p1.criteria[0].evidence_ids = ["review:made-up"]  # fit: evidence that does not exist
    scores, problems = validate_scores(ScoringOutput(products=[p1]), {1: EVIDENCE[1]})

    assert {(p.item_id, p.criterion) for p in problems} == {(1, "value"), (1, "delivery"), (1, "fit")}
    [ranked] = rank(scores, DEFAULT_WEIGHTS, flags={})
    for c in ("fit", "value", "delivery"):
        assert ranked.criteria[c].score == 5.0
        assert ranked.criteria[c].reason == UNKNOWN
    # 5*25 + 8*25 + 5*20 + 8*15 + 8*10 + 5*5 = 650 -> /10
    assert ranked.total == 65.0


def test_product_missing_from_output_gets_all_neutral_scores() -> None:
    scores, problems = validate_scores(ScoringOutput(products=[item(1, dict.fromkeys(ALL, 8.0))]), EVIDENCE)
    assert len([p for p in problems if p.item_id == 2]) == 6
    by_id = {p.item_id: p for p in rank(scores, DEFAULT_WEIGHTS, flags={})}
    assert by_id[2].total == 50.0


def test_high_risk_gets_red_warning_and_ranks_after_safe_products() -> None:
    out = ScoringOutput(products=[item(1, dict.fromkeys(ALL, 9.0)), item(2, dict.fromkeys(ALL, 6.0))])
    scores, _ = validate_scores(out, EVIDENCE)
    high = RiskFlag(id="flag:x", code="counterfeit_mentions", severity="high", evidence="...")
    ranked = rank(scores, DEFAULT_WEIGHTS, flags={1: [high]})
    assert [p.item_id for p in ranked] == [2, 1]
    assert ranked[1].red_warning and ranked[1].risk_level == "high"
    assert not ranked[0].red_warning


def test_must_have_not_met_is_excluded_before_scoring() -> None:
    req = Requirement(mode="need", product_type="tai nghe", must_have=["chống nước"])
    analyses = [
        ProductAnalysis(
            item_id=1, fit_checks=[FitCheck(id="f1", criterion="chống nước", required=True, status="not_met")]
        ),
        ProductAnalysis(
            item_id=2, fit_checks=[FitCheck(id="f2", criterion="chống nước", required=True, status="unknown")]
        ),
        ProductAnalysis(
            item_id=3, fit_checks=[FitCheck(id="f3", criterion="pin 8 giờ", required=False, status="not_met")]
        ),
    ]
    kept, excluded = hard_filter(analyses, req)
    assert [a.item_id for a in kept] == [2, 3]
    assert "chống nước" in excluded[1]


def test_price_below_half_of_group_median_is_flagged_medium() -> None:
    flags = price_outlier_flags({1: 400_000, 2: 420_000, 3: 450_000, 4: 150_000})
    assert list(flags) == [4]
    assert flags[4].severity == "medium"


def test_evidence_must_be_of_the_right_kind_for_the_criterion() -> None:
    good = item(1, dict.fromkeys(ALL, 8.0))
    good.criteria[0].evidence_ids = ["shop"]  # fit cannot be justified by shop data
    good.criteria[1].evidence_ids = ["fit:1:0"]  # quality must cite reviews, not fit checks
    _, problems = validate_scores(ScoringOutput(products=[good]), {1: EVIDENCE[1]})
    assert {(p.criterion, p.issue) for p in problems} == {
        ("fit", "evidence not found"),
        ("quality", "evidence not found"),
    }


def test_fit_may_cite_the_items_own_fit_checks() -> None:
    p = item(1, dict.fromkeys(ALL, 8.0))
    p.criteria[0].evidence_ids = ["fit:1:0"]
    _, problems = validate_scores(ScoringOutput(products=[p]), {1: EVIDENCE[1]})
    assert problems == []


def test_rescoring_only_value_reports_only_value_problems() -> None:
    out = ScoringOutput(products=[item(1, {"value": 7.0})])
    scores, problems = validate_scores(out, {1: EVIDENCE[1]}, criteria=[Criterion.VALUE])
    assert problems == []
    assert list(scores[1]) == ["value"]
