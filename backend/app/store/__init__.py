"""Persistence package: W0 owns the canonical DDL; W5 owns repositories."""

from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

__all__ = ["SCHEMA_PATH"]
