"""Dependency selection for the LLM provider and the deal-intelligence engine.

Selection never fails the whole application: an unavailable provider degrades to
the deterministic mock and an unavailable external engine is reported as an
explicit ``engine_unavailable`` condition instead of silently swapping in the
rules-only double (which would misrepresent the mode).

No provider secret is ever read into a value that could be logged.
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import threading
from dataclasses import dataclass, field
from typing import Any

from app.inference import InferenceMode
from app.interfaces.engine import DealIntelligenceEngine
from app.interfaces.llm import LLMClient
from app.providers.mock import MockLLMClient
from app.services.double_engine import DEGRADED_REASON, RulesOnlyEngineDouble
from app.services.reader import DatabaseReader
from app.settings import ENGINE_DOUBLE, ENGINE_INTEGRATED, Settings


@dataclass(frozen=True)
class ProviderRuntime:
    client: LLMClient
    requested: str
    mock_mode: bool
    degraded_reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class EngineRuntime:
    engine: DealIntelligenceEngine | None
    name: str
    available: bool
    mock_mode: bool
    degraded_reasons: list[str] = field(default_factory=list)
    detail: str | None = None
    mutation_lock: threading.RLock = field(
        default_factory=threading.RLock, repr=False, compare=False
    )


def build_provider(settings: Settings) -> ProviderRuntime:
    """Select the provider for the configured inference mode.

    ``TEMPO_INFERENCE_MODE`` is authoritative: in ``rules_only`` (the default) no
    provider is constructed at all, so a configured credential can never cause a
    paid request.  ``ADI_LLM_PROVIDER`` only chooses among providers once
    ``model_assisted`` was explicitly requested.
    """
    requested = settings.llm_provider
    mode = settings.inference
    if mode is InferenceMode.RULES_ONLY:
        reasons = [
            (
                "Rules-only inference mode (TEMPO_INFERENCE_MODE=rules_only): no model "
                "provider is constructed; nothing can be charged."
            )
        ]
        if requested != "mock":
            reasons.append(
                f"ADI_LLM_PROVIDER={requested!r} is inactive until model_assisted is "
                "enabled explicitly."
            )
        return ProviderRuntime(
            client=MockLLMClient(), requested=requested, mock_mode=True, degraded_reasons=reasons
        )
    if mode is InferenceMode.MOCK:
        return ProviderRuntime(
            client=MockLLMClient(),
            requested="mock",
            mock_mode=True,
            degraded_reasons=[
                (
                    "Mock inference mode (TEMPO_INFERENCE_MODE=mock): the deterministic test "
                    "double is used, never real AI inference."
                )
            ],
        )
    if requested != "adaption":
        # Settings.validate rejects this; keep the guard for hand-built settings.
        return ProviderRuntime(
            client=MockLLMClient(),
            requested=requested,
            mock_mode=True,
            degraded_reasons=[
                (
                    "Model-assisted mode requires ADI_LLM_PROVIDER=adaption; using the "
                    "deterministic mock instead of guessing a provider."
                )
            ],
        )
    if importlib.util.find_spec("app.providers.adaption") is None:
        return ProviderRuntime(
            client=MockLLMClient(),
            requested=requested,
            mock_mode=True,
            degraded_reasons=[
                (
                    "Adaption provider module is not present in this build; using the "
                    "deterministic mock provider."
                )
            ],
        )
    module = importlib.import_module("app.providers.adaption")
    factory = getattr(module, "build_adaption_client", None)
    if factory is None:
        return ProviderRuntime(
            client=MockLLMClient(),
            requested=requested,
            mock_mode=True,
            degraded_reasons=[
                "Adaption provider has no build_adaption_client(); using the mock provider."
            ],
        )
    try:
        client: LLMClient = factory()
    except Exception as exc:  # noqa: BLE001 - provider boundary; never break startup
        return ProviderRuntime(
            client=MockLLMClient(),
            requested=requested,
            mock_mode=True,
            degraded_reasons=[
                (
                    f"Adaption provider failed to initialize ({exc.__class__.__name__}); "
                    "using the deterministic mock provider."
                )
            ],
        )
    if client.available:
        return ProviderRuntime(client=client, requested=requested, mock_mode=False)
    return ProviderRuntime(
        client=client,
        requested=requested,
        mock_mode=True,
        degraded_reasons=[
            (
                "Adaption provider was requested in model_assisted mode but is "
                "unavailable (missing credential or circuit open); decisions fall "
                "back to the rules-only path."
            )
        ],
    )


def build_engine(
    settings: Settings, reader: DatabaseReader, provider: ProviderRuntime
) -> EngineRuntime:
    if settings.engine == ENGINE_DOUBLE:
        return EngineRuntime(
            engine=RulesOnlyEngineDouble(reader),
            name="w5-rules-only-double",
            available=True,
            mock_mode=True,
            degraded_reasons=[
                DEGRADED_REASON,
                *provider.degraded_reasons,
            ],
            detail="Deterministic W5 double implementing the W0 engine protocol.",
        )
    if settings.engine == ENGINE_INTEGRATED:
        try:
            from app.integration.factory import build_integrated_engine

            engine = build_integrated_engine(reader=reader, llm=provider.client, settings=settings)
        except Exception as exc:  # noqa: BLE001 - engine boundary; degrade explicitly
            return EngineRuntime(
                engine=None,
                name="tempo-integrated-w1w2",
                available=False,
                mock_mode=provider.mock_mode,
                degraded_reasons=[
                    *provider.degraded_reasons,
                    (
                        "The integrated engine failed to initialize; decision endpoints are "
                        "unavailable rather than silently mocked."
                    ),
                ],
                detail=f"{exc.__class__.__name__}: {exc}",
            )
        reasons = list(provider.degraded_reasons)
        if not engine.llm_available:
            reasons.append(
                "Rules-only intelligence: W1 reconstruction/diagnosis and W2 actions run "
                "deterministically; no external model is used."
            )
        return EngineRuntime(
            engine=engine,
            name=engine.name,
            available=True,
            mock_mode=not engine.llm_available,
            degraded_reasons=reasons,
            detail="Integrated W1 context/diagnosis + W2 constraints/ranking/adaptation (W8).",
        )
    spec = settings.engine_factory or ""
    module_name, _, attribute = spec.partition(":")
    try:
        if not module_name or not attribute:
            raise ValueError("ADI_ENGINE_FACTORY must be 'module:callable'")
        module = importlib.import_module(module_name)
        factory = getattr(module, attribute)
        engine = _invoke_factory(factory, settings=settings, reader=reader, llm=provider.client)
        if not isinstance(engine, DealIntelligenceEngine):
            raise TypeError("factory did not return a DealIntelligenceEngine")
        return EngineRuntime(
            engine=engine,
            name=spec,
            available=True,
            mock_mode=provider.mock_mode,
            degraded_reasons=list(provider.degraded_reasons),
            detail="External engine loaded through the documented factory.",
        )
    except Exception as exc:  # noqa: BLE001 - engine boundary; degrade explicitly
        return EngineRuntime(
            engine=None,
            name=spec or "external",
            available=False,
            mock_mode=provider.mock_mode,
            degraded_reasons=[
                *provider.degraded_reasons,
                (
                    "The configured external engine could not be loaded; decision "
                    "endpoints are unavailable rather than silently mocked."
                ),
            ],
            detail=f"{exc.__class__.__name__}: {exc}",
        )


def _invoke_factory(factory: Any, **available: Any) -> Any:
    signature = inspect.signature(factory)
    parameters = signature.parameters
    if any(
        parameter.kind in {inspect.Parameter.VAR_KEYWORD, inspect.Parameter.VAR_POSITIONAL}
        for parameter in parameters.values()
    ):
        return factory(**available)
    kwargs = {name: value for name, value in available.items() if name in parameters}
    return factory(**kwargs)
