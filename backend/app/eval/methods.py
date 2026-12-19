"""Method protocol and registry for W4 evaluation runners.

A method is anything that can consume the stage inputs of one case and return
one prediction per stage. Baselines and the integrated Tempo engine implement
the same protocol, so they are scored by exactly the same metric code.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.eval.records import (
    MethodCaseInput,
    MethodCaseOutput,
    MethodDescriptor,
)


@runtime_checkable
class EvaluationMethod(Protocol):
    """One registered system under evaluation."""

    def descriptor(self) -> MethodDescriptor:
        """Static metadata recorded in the report provenance."""

    def predict(self, case: MethodCaseInput) -> MethodCaseOutput:
        """Run every stage of one case. Must not raise for ordinary failures."""
        ...


_REGISTRY: dict[str, EvaluationMethod] = {}


def register_method(name: str, method: EvaluationMethod) -> None:
    if name in _REGISTRY:
        raise ValueError(f"method already registered: {name}")
    _REGISTRY[name] = method


def get_method(name: str) -> EvaluationMethod:
    try:
        return _REGISTRY[name]
    except KeyError as exc:
        raise KeyError(f"unknown method {name!r}; registered: {sorted(_REGISTRY)}") from exc


def registered_methods() -> dict[str, EvaluationMethod]:
    return dict(_REGISTRY)


def clear_registry() -> None:
    """Test helper: the registry is process-global by design."""

    _REGISTRY.clear()
