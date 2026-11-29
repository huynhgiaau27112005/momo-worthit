"""What the Pipeline knows about the candidate group, passed between the later steps."""

from dataclasses import dataclass, field

from app.domain import Candidate, EffectivePrice, ProductAnalysis
from app.pipeline.product_analyzer import ProductFacts


@dataclass
class RunData:
    candidates: dict[int, Candidate] = field(default_factory=dict)
    facts: dict[int, ProductFacts] = field(default_factory=dict)
    analyses: dict[int, ProductAnalysis] = field(default_factory=dict)
    prices: dict[int, EffectivePrice] = field(default_factory=dict)
