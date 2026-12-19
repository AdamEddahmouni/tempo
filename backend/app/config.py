"""Central runtime configuration.

Product naming and branding live here (and in the frontend brand module) so a
rename never requires widespread code changes. Secrets are never read into
values that could be logged: only their environment-variable names appear.
"""

from __future__ import annotations

import os

PRODUCT_NAME = os.environ.get("PRODUCT_NAME", "Tempo")
PRODUCT_SHORT_NAME = os.environ.get("PRODUCT_SHORT_NAME", "Tempo")
PRODUCT_TAGLINE = "The right move, at the right time."

API_PREFIX = "/api"
API_VERSION = "v1"

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "mock")
ADAPTION_API_KEY_ENV = "ADAPTION_API_KEY"
ADAPTION_BASE_URL = os.environ.get("ADAPTION_BASE_URL", "https://api.prod.adaptionlabs.ai/api/v1")

DEFAULT_DB_PATH = os.environ.get("ADI_DB_PATH", "backend/adi.db")


def adaption_configured() -> bool:
    """True when an Adaption key is present, without exposing its value."""
    return bool(os.environ.get(ADAPTION_API_KEY_ENV))
