"""Domain package: pure, dependency-free contract models."""

from app.domain.base import SCHEMA_VERSION, ContractModel, JsonValue

__all__ = ["SCHEMA_VERSION", "ContractModel", "JsonValue"]
