"""Explicit inference-mode configuration (W8).

One authoritative switch decides whether a model may be called at all:

``TEMPO_INFERENCE_MODE``
    ``rules_only`` (default)
        Deterministic path only. No model provider is constructed, no credential
        is read, and nothing can be charged. The engine reports ``rules_only``
        with an honest degraded reason.
    ``mock``
        The deterministic W0 mock is used on purpose to exercise model code
        paths offline. It is a test double, never real AI inference, and every
        surface that can label it (``MethodDescriptor.is_mock``, the provider
        metadata, the engine mode) says so.
    ``model_assisted``
        The only mode in which a real provider may be constructed. It must be
        requested deliberately, it requires ``ADI_LLM_PROVIDER=adaption``, and
        a missing credential still degrades to the rules-only path with an
        explicit reason rather than pretending a model ran.

``ADI_LLM_PROVIDER`` selects *which* provider is used once inference is
allowed; it never enables inference by itself. ``ADI_ENGINE`` (and
``ADI_ENGINE_FACTORY``) select the engine, which is independent of inference:
every engine runs deterministically in ``rules_only`` mode.

The mere presence of ``ADAPTION_API_KEY`` is never consulted to choose a mode.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from enum import Enum

ENV_VAR = "TEMPO_INFERENCE_MODE"

#: Bounded provider behaviour for model-assisted runs (validated, never unbounded).
DEFAULT_MODEL_TIMEOUT_S = 60.0
MAX_MODEL_TIMEOUT_S = 120.0
DEFAULT_MAX_RETRIES = 2
MAX_RETRIES = 3


class InferenceMode(str, Enum):
    """How (and whether) a model may be used for this process."""

    RULES_ONLY = "rules_only"
    MOCK = "mock"
    MODEL_ASSISTED = "model_assisted"

    @property
    def allows_real_provider(self) -> bool:
        return self is InferenceMode.MODEL_ASSISTED

    @property
    def is_test_double(self) -> bool:
        return self is InferenceMode.MOCK


class InferenceConfigurationError(RuntimeError):
    """Raised when the inference configuration is invalid or a request is not allowed."""


def parse_mode(raw: str | None) -> InferenceMode:
    """Parse a raw mode string; unset means the safe default, anything unknown is an error."""

    if raw is None or not raw.strip():
        return InferenceMode.RULES_ONLY
    value = raw.strip().lower()
    try:
        return InferenceMode(value)
    except ValueError as exc:
        allowed = ", ".join(mode.value for mode in InferenceMode)
        raise InferenceConfigurationError(
            f"{ENV_VAR} must be one of: {allowed} (got {raw!r})"
        ) from exc


def configured_mode(environ: Mapping[str, str] | None = None) -> InferenceMode:
    """The mode for this process. Reads the environment only, never a credential."""

    source = os.environ if environ is None else environ
    return parse_mode(source.get(ENV_VAR))


def model_assisted_enabled(environ: Mapping[str, str] | None = None) -> bool:
    return configured_mode(environ).allows_real_provider


def require_model_assisted(purpose: str, environ: Mapping[str, str] | None = None) -> InferenceMode:
    """Return the mode, or refuse unless model-assisted was explicitly requested."""

    mode = configured_mode(environ)
    if not mode.allows_real_provider:
        raise InferenceConfigurationError(
            f"{purpose} is disabled in {mode.value!r} inference mode; set "
            f"{ENV_VAR}=model_assisted explicitly (a credential alone never enables it)"
        )
    return mode


def provider_limits(environ: Mapping[str, str] | None = None) -> tuple[float, int]:
    """Validated (timeout seconds, retry count) for a model-assisted provider."""

    source = os.environ if environ is None else environ
    raw_timeout = source.get("ADAPTION_TIMEOUT_S")
    timeout = DEFAULT_MODEL_TIMEOUT_S
    if raw_timeout is not None:
        try:
            timeout = float(raw_timeout)
        except ValueError as exc:
            raise InferenceConfigurationError(
                f"ADAPTION_TIMEOUT_S must be a number (got {raw_timeout!r})"
            ) from exc
        if not 0 < timeout <= MAX_MODEL_TIMEOUT_S:
            raise InferenceConfigurationError(
                f"ADAPTION_TIMEOUT_S must be in (0, {MAX_MODEL_TIMEOUT_S:g}] (got {timeout:g})"
            )
    raw_retries = source.get("ADAPTION_MAX_RETRIES")
    retries = DEFAULT_MAX_RETRIES
    if raw_retries is not None:
        try:
            retries = int(raw_retries)
        except ValueError as exc:
            raise InferenceConfigurationError(
                f"ADAPTION_MAX_RETRIES must be an integer (got {raw_retries!r})"
            ) from exc
        if not 0 <= retries <= MAX_RETRIES:
            raise InferenceConfigurationError(
                f"ADAPTION_MAX_RETRIES must be in [0, {MAX_RETRIES}] (got {retries})"
            )
    return timeout, retries
