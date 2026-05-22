"""Unified usage tracking and cost estimation.

Pricing is per million tokens (input / output), in USD. Rates are estimates
as of 2026-05; treat resulting numbers as ballpark, not invoices.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# (input_per_M, output_per_M) in USD. Estimates as of 2026-05.
# Solar pricing from Upstage console (Solar Pro tier). Claude from Anthropic public pricing.
PRICING: dict[str, tuple[float, float]] = {
    "solar-pro2": (0.30, 1.50),         # Upstage 추정치 — Claude보다 ~10배 저렴
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-opus-4-7": (15.0, 75.0),
}

# Map model -> provider for cost-by-provider breakdowns
PROVIDER: dict[str, str] = {
    "solar-pro2": "Upstage",
    "claude-sonnet-4-6": "Anthropic",
    "claude-opus-4-7": "Anthropic",
}


@dataclass
class Usage:
    model: str
    input_tokens: int
    output_tokens: int
    # If set (e.g. from Claude Code's total_cost_usd which factors in cache discounts
    # and any sub-model routing), used as the authoritative cost; else fall back to
    # the PRICING table.
    actual_cost_usd: float | None = None

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def cost_usd(self) -> float:
        if self.actual_cost_usd is not None:
            return self.actual_cost_usd
        if self.model not in PRICING:
            return 0.0
        in_rate, out_rate = PRICING[self.model]
        return (self.input_tokens * in_rate + self.output_tokens * out_rate) / 1_000_000


@dataclass
class UsageBundle:
    """Sum of usages across multiple model calls in a pipeline."""
    usages: list[Usage] = field(default_factory=list)

    def add(self, u: Usage) -> None:
        self.usages.append(u)

    @property
    def total_input_tokens(self) -> int:
        return sum(u.input_tokens for u in self.usages)

    @property
    def total_output_tokens(self) -> int:
        return sum(u.output_tokens for u in self.usages)

    @property
    def total_tokens(self) -> int:
        return self.total_input_tokens + self.total_output_tokens

    @property
    def total_cost_usd(self) -> float:
        return sum(u.cost_usd for u in self.usages)
