"""Weights from user priorities (design §3.2): +10 per priority, rest scaled, total 100."""

from app.domain import DEFAULT_WEIGHTS
from app.pipeline.intake import compute_weights, review_focus_for


def test_no_priority_keeps_defaults() -> None:
    assert compute_weights([]) == DEFAULT_WEIGHTS


def test_price_priority_boosts_value_and_scales_the_rest() -> None:
    # value 20 -> 30; the other 80 points shrink to 70 (largest remainder rounding)
    assert compute_weights(["price"]) == {
        "fit": 22,
        "quality": 22,
        "value": 30,
        "shop_trust": 13,
        "risk": 9,
        "delivery": 4,
    }


def test_two_priorities_still_sum_to_100() -> None:
    weights = compute_weights(["price", "fast_delivery"])
    assert weights == {"fit": 19, "quality": 18, "value": 30, "shop_trust": 11, "risk": 7, "delivery": 15}
    assert sum(weights.values()) == 100


def test_durability_boosts_quality_and_adds_review_focus() -> None:
    assert compute_weights(["durability"])["quality"] == 35
    assert "độ bền" in review_focus_for(["durability"], ["pin trâu"])
    assert review_focus_for(["price"], ["pin trâu"]) == ["pin trâu"]
