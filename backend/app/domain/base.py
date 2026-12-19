"""Shared primitives for every cross-workstream contract.

These models are the source of truth. JSON Schemas are exported from them by
``backend/scripts/export_schemas.py`` into ``contracts/schemas``.
"""

from __future__ import annotations

from typing import Any, TypeAlias

from pydantic import BaseModel, ConfigDict

SCHEMA_VERSION = 1

JsonScalar: TypeAlias = str | int | float | bool | None
JsonValue: TypeAlias = JsonScalar | list[Any] | dict[str, Any]


class ContractModel(BaseModel):
    """Base class for contracts shared between workstreams.

    Unknown fields are rejected on purpose: an unannounced interface change
    fails loudly instead of being silently ignored.
    """

    model_config = ConfigDict(extra="forbid")
