"""Model prices, allowed models and per-role configuration for qualification.

Prices come from the Adaption hosted-model table measured in W7 Phase B
(``docs/w7/PHASE_B_MATRIX.md``), in credits per 1M tokens. W7 treats 1 credit
as 1 USD of platform usage (``docs/w7/CREDIT_BUDGET.md``), so costs are reported
in USD-equivalent credits. Every value here is an estimate input, never a quote.

No Qwen model is permitted anywhere in qualification.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPrice:
    input_per_million: float
    output_per_million: float
    min_output_tokens: int = 0
    tier: str = "budget"


PRICE_TABLE: dict[str, ModelPrice] = {
    "gemma-4-31b-it": ModelPrice(0.09, 0.34, 0, "default"),
    "gemma-4-26b-a4b-it": ModelPrice(0.077, 0.26, 0, "default"),
    # Provider applies role-specific floors: extract 4500, diagnose 4000,
    # propose 5000. The catalog records a 4000 floor for Stage D diagnosis.
    "deepseek-v4.1-flash-1017": ModelPrice(0.30, 1.20, 4000, "conditional"),
    "nemotron-SEA-LION-v4.8-120b-a12b": ModelPrice(0.08, 0.45, 3000, "not-selected"),
    "glm-5.3-flash": ModelPrice(0.15, 0.50, 3000, "not-selected"),
    "glm-5.2": ModelPrice(1.40, 4.40, 0, "disqualified"),
}

ALLOWED_QUALIFICATION_MODELS = frozenset(
    {"gemma-4-31b-it", "gemma-4-26b-a4b-it", "deepseek-v4.1-flash-1017"}
)
MOST_EXPENSIVE_ALLOWED_MODEL = "deepseek-v4.1-flash-1017"

ROLE_ENV_VARS: dict[str, str] = {
    "extract_claims": "ADAPTION_MODEL_EXTRACT",
    "diagnose": "ADAPTION_MODEL_DIAGNOSE",
    "propose_actions": "ADAPTION_MODEL_PROPOSE",
    "explain": "ADAPTION_MODEL_EXPLAIN",
}

DEFAULT_ROLE_MODELS: dict[str, str] = {
    "extract_claims": "gemma-4-31b-it",
    "diagnose": "gemma-4-31b-it",
    "propose_actions": "gemma-4-31b-it",
    "explain": "gemma-4-26b-a4b-it",
}

QUALIFICATION_ROLE_MODELS: dict[str, dict[str, str]] = {
    "gemma_defaults": dict(DEFAULT_ROLE_MODELS),
    "deepseek_diagnosis": {
        **DEFAULT_ROLE_MODELS,
        "diagnose": "deepseek-v4.1-flash-1017",
    },
}


class PricingError(ValueError):
    """Raised for a forbidden or unknown model in a qualification configuration."""


def is_forbidden_model(model: str | None) -> bool:
    """Qwen models are excluded from every W7 qualification run."""

    return bool(model) and "qwen" in str(model).lower()


def price_for(model: str) -> ModelPrice:
    if is_forbidden_model(model):
        raise PricingError(f"model {model!r} is forbidden (Qwen is not used)")
    try:
        return PRICE_TABLE[model]
    except KeyError as exc:
        raise PricingError(f"model {model!r} is not in the measured price table") from exc


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price = price_for(model)
    return (
        max(0, int(input_tokens)) * price.input_per_million
        + max(0, int(output_tokens)) * price.output_per_million
    ) / 1_000_000


def role_models_from_env(environ: Mapping[str, str]) -> dict[str, str]:
    """Resolve the model per role exactly as ``AdaptionClient`` does."""

    resolved: dict[str, str] = {}
    for role, env_name in ROLE_ENV_VARS.items():
        raw = environ.get(env_name)
        resolved[role] = (raw.strip() if isinstance(raw, str) and raw.strip() else "") or (
            DEFAULT_ROLE_MODELS[role]
        )
    return resolved


def role_models_for_stage(stage_id: str) -> dict[str, str]:
    if stage_id == "D":
        return dict(QUALIFICATION_ROLE_MODELS["deepseek_diagnosis"])
    return dict(QUALIFICATION_ROLE_MODELS["gemma_defaults"])
