"""W5 runtime settings.

W0 owns ``app/config.py`` (product naming and contract-level constants).  This
module adds the API/application settings W5 owns: database location, engine and
provider selection, CORS, request limits and development switches.

Rules:
- Secrets are never stored in a setting value.  Only the *name* of the
  environment variable holding a provider key is ever referenced.
- Invalid configuration fails fast with :class:`ConfigurationError`.
- Defaults are safe for local single-user development (loopback CORS, docs on,
  destructive demo administration off).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from app.config import ADAPTION_API_KEY_ENV, DEFAULT_DB_PATH, LLM_PROVIDER
from app.inference import InferenceMode, parse_mode

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)

ENGINE_DOUBLE = "double"
ENGINE_EXTERNAL = "external"
# W8: the real W1+W2 engine is the default. The W5 double stays available only
# as an explicitly selected, labelled test/fallback component (ADI_ENGINE=double).
ENGINE_INTEGRATED = "integrated"
ENGINE_CHOICES = (ENGINE_INTEGRATED, ENGINE_DOUBLE, ENGINE_EXTERNAL)


class ConfigurationError(RuntimeError):
    """Raised when the runtime configuration is invalid or unsafe."""


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ConfigurationError(f"{name} must be a boolean (got {raw!r})")


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer (got {raw!r})") from exc


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a number (got {raw!r})") from exc


def _resolve_db_path(raw: str) -> Path:
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    if raw is None or not raw.strip():
        return DEFAULT_CORS_ORIGINS
    return tuple(origin.strip() for origin in raw.split(",") if origin.strip())


@dataclass(frozen=True)
class Settings:
    """Validated runtime configuration for the W5 application."""

    db_path: Path
    environment: str = "local"
    engine: str = ENGINE_INTEGRATED
    engine_factory: str | None = None
    llm_provider: str = LLM_PROVIDER
    # W8: the one switch that decides whether a model may be called at all.
    inference_mode: str = InferenceMode.RULES_ONLY.value
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    max_request_bytes: int = 1_000_000
    provider_timeout_s: float = 30.0
    enable_docs: bool = True
    enable_demo_reset: bool = False
    reanalyze_on_event: bool = True
    log_level: str = "INFO"
    busy_timeout_ms: int = 5_000
    extra: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> Settings:
        settings = cls(
            db_path=_resolve_db_path(os.environ.get("ADI_DB_PATH", DEFAULT_DB_PATH)),
            environment=os.environ.get("ADI_ENV", "local").strip().lower(),
            engine=os.environ.get("ADI_ENGINE", ENGINE_INTEGRATED).strip().lower(),
            engine_factory=os.environ.get("ADI_ENGINE_FACTORY") or None,
            llm_provider=os.environ.get("ADI_LLM_PROVIDER", LLM_PROVIDER).strip().lower(),
            inference_mode=parse_mode(os.environ.get("TEMPO_INFERENCE_MODE")).value,
            cors_origins=_parse_origins(os.environ.get("ADI_CORS_ORIGINS")),
            max_request_bytes=_env_int("ADI_MAX_REQUEST_BYTES", 1_000_000),
            provider_timeout_s=_env_float("ADI_PROVIDER_TIMEOUT_S", 30.0),
            enable_docs=_env_bool("ADI_ENABLE_DOCS", True),
            enable_demo_reset=_env_bool("ADI_ENABLE_DEMO_RESET", False),
            reanalyze_on_event=_env_bool("ADI_REANALYZE_ON_EVENT", True),
            log_level=os.environ.get("ADI_LOG_LEVEL", "INFO").strip().upper(),
            busy_timeout_ms=_env_int("ADI_SQLITE_BUSY_TIMEOUT_MS", 5_000),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.environment not in {"local", "test", "production"}:
            raise ConfigurationError(
                f"ADI_ENV must be local, test or production (got {self.environment!r})"
            )
        if self.engine not in ENGINE_CHOICES:
            raise ConfigurationError(
                f"ADI_ENGINE must be one of {ENGINE_CHOICES!r} (got {self.engine!r})"
            )
        if self.engine == ENGINE_EXTERNAL and not self.engine_factory:
            raise ConfigurationError(
                "ADI_ENGINE=external requires ADI_ENGINE_FACTORY=module:callable"
            )
        mode = parse_mode(self.inference_mode)
        if mode is InferenceMode.MODEL_ASSISTED and self.llm_provider != "adaption":
            raise ConfigurationError(
                "TEMPO_INFERENCE_MODE=model_assisted requires ADI_LLM_PROVIDER=adaption "
                f"(got {self.llm_provider!r}); a provider name alone never enables inference"
            )
        if not 0 < self.max_request_bytes <= 64 * 1024 * 1024:
            raise ConfigurationError("ADI_MAX_REQUEST_BYTES must be between 1 and 64 MiB")
        if self.provider_timeout_s <= 0 or self.provider_timeout_s > 600:
            raise ConfigurationError("ADI_PROVIDER_TIMEOUT_S must be in (0, 600]")
        if not self.cors_origins:
            raise ConfigurationError("ADI_CORS_ORIGINS must contain at least one origin")
        for origin in self.cors_origins:
            if origin == "*":
                if self.environment == "production":
                    raise ConfigurationError(
                        "wildcard CORS is not allowed in production; list explicit origins"
                    )
                continue
            if not origin.startswith(("http://", "https://")):
                raise ConfigurationError(
                    f"CORS origin must be an http(s) origin or '*' (got {origin!r})"
                )
        if not self.db_path.name:
            raise ConfigurationError("ADI_DB_PATH must point to a database file")

    @property
    def adaption_key_configured(self) -> bool:
        """Whether a provider key is present, without ever reading its value."""
        return bool(os.environ.get(ADAPTION_API_KEY_ENV))

    @property
    def inference(self) -> InferenceMode:
        return parse_mode(self.inference_mode)

    @property
    def model_assisted_enabled(self) -> bool:
        """True only when model-assisted inference was explicitly requested."""

        return self.inference.allows_real_provider

    @property
    def is_demo_administration_allowed(self) -> bool:
        return self.enable_demo_reset and self.environment in {"local", "test"}


def get_settings() -> Settings:
    return Settings.from_env()
