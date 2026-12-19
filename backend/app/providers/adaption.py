"""Adaption model provider.

Implements the shared :class:`~app.interfaces.llm.LLMClient` protocol against
Adaption's OpenAI-compatible Responses API
(``POST {base_url}/responses``).

Design rules (see ``docs/w7/ADAPTION_INTEGRATION_PLAN.md``):

- Adaption is never a hard dependency: without a key, or after repeated
  transport failures, ``available`` is ``False`` and callers use the mock or a
  deterministic fallback.
- The Responses API documents no JSON-schema output mode, so structured output
  is instructed, parsed, validated locally and repaired once before failing.
- No prompt text, API key or response body is written to logs. The optional
  usage ledger records counts, cost and latency only.
"""

from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import ADAPTION_API_KEY_ENV, ADAPTION_BASE_URL
from app.domain.base import JsonValue
from app.interfaces.llm import (
    LLMError,
    LLMRequest,
    LLMResponse,
    LLMRole,
    LLMUsage,
)

#: Default model per role. Overridable through environment variables so no
#: shared config file has to change.
_MODEL_ENV_BY_ROLE: dict[LLMRole, str] = {
    LLMRole.EXTRACT_CLAIMS: "ADAPTION_MODEL_EXTRACT",
    LLMRole.DIAGNOSE: "ADAPTION_MODEL_DIAGNOSE",
    LLMRole.PROPOSE_ACTIONS: "ADAPTION_MODEL_PROPOSE",
    LLMRole.EXPLAIN: "ADAPTION_MODEL_EXPLAIN",
}
_DEFAULT_MODELS: dict[LLMRole, str] = {
    LLMRole.EXTRACT_CLAIMS: "gemma-4-31b-it",
    LLMRole.DIAGNOSE: "gemma-4-31b-it",
    LLMRole.PROPOSE_ACTIONS: "gemma-4-31b-it",
    LLMRole.EXPLAIN: "gemma-4-26b-a4b-it",
}

_JSON_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})

#: W7 Phase B finding: reasoning tokens count against ``max_output_tokens``.
#: These models failed with empty/truncated output at 700 tokens and produced
#: valid JSON at 3,000, so the provider never sends them a smaller budget.
_MIN_OUTPUT_TOKENS_BY_MODEL: dict[str, int] = {
    "deepseek-v4.1-flash-1017": 3000,
    "glm-5.3-flash": 3000,
    "nemotron-SEA-LION-v4.8-120b-a12b": 3000,
}

#: Phase 4B finding: the visible JSON on these roles needs more room than the
#: base floor because reasoning tokens count against the same ceiling. These
#: are bounded per-role floors, applied on top of the request budget.
_MIN_OUTPUT_TOKENS_BY_MODEL_ROLE: dict[tuple[str, LLMRole], int] = {
    ("deepseek-v4.1-flash-1017", LLMRole.EXTRACT_CLAIMS): 4500,
    ("deepseek-v4.1-flash-1017", LLMRole.DIAGNOSE): 4000,
    ("deepseek-v4.1-flash-1017", LLMRole.PROPOSE_ACTIONS): 5000,
}


def effective_max_output_tokens(request: LLMRequest, model: str) -> int:
    floor = max(
        _MIN_OUTPUT_TOKENS_BY_MODEL.get(model, 0),
        _MIN_OUTPUT_TOKENS_BY_MODEL_ROLE.get((model, request.role), 0),
    )
    return max(request.max_tokens, floor)


def model_for_role(role: LLMRole) -> str:
    """Resolve the configured model for a role, defaulting to the strong model."""
    env_name = _MODEL_ENV_BY_ROLE.get(role)
    value = os.environ.get(env_name) if env_name else None
    return value or _DEFAULT_MODELS.get(role, "gemma-4-31b-it")


class _TransportError(Exception):
    """Transport-level failure with an optional HTTP status."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class _ResponseError(LLMError):
    """A response that arrived but cannot be used, optionally carrying usage.

    Failed or truncated responses are often still billed, and the API may
    report usage for them. Carrying it lets the failure ledger distinguish a
    reported cost from an unknown one.
    """

    def __init__(
        self,
        message: str,
        usage: dict[str, Any] | None = None,
        model: str | None = None,
        response_id: str | None = None,
    ) -> None:
        super().__init__(message)
        self.usage = usage or {}
        self.model = model
        self.response_id = response_id


@dataclass
class AdaptionClient:
    """``LLMClient`` implementation for Adaption's Responses API.

    ``transport`` and ``sleep`` are injectable so tests run offline and fast.
    """

    api_key: str | None = None
    base_url: str = ADAPTION_BASE_URL
    timeout_s: float = 60.0
    max_retries: int = 2
    clock: Callable[[], float] = field(default=time.monotonic)
    sleep: Callable[[float], None] = field(default=time.sleep)
    transport: Callable[[str, dict[str, Any], dict[str, str], float], dict[str, Any]] | None = None
    usage_ledger: Path | None = None

    _consecutive_failures: int = 0
    _unavailable_until: float = 0.0
    _last_error: str | None = None
    _requests_made: int = 0

    def __post_init__(self) -> None:
        if self.api_key is None:
            self.api_key = os.environ.get(ADAPTION_API_KEY_ENV) or None

    # -- LLMClient protocol -------------------------------------------------

    @property
    def available(self) -> bool:
        if not self.api_key:
            return False
        return self.clock() >= self._unavailable_until

    @property
    def provider(self) -> str:
        return "adaption"

    def complete(self, request: LLMRequest) -> LLMResponse:
        if not self.available:
            raise LLMError(self._last_error or "adaption_unavailable")

        model = model_for_role(request.role)
        payload = self._build_payload(request, model)
        self._requests_made = 0
        started = self.clock()
        try:
            response = self._send(payload)
            text, usage_dict, response_model, response_id = self._read_response(response)
            parsed, usage_dict, response_model, response_id = self._parse_and_validate(
                text, request, usage_dict, response_model, response_id
            )
        except LLMError as exc:
            latency_ms = int((self.clock() - started) * 1000)
            self._fail(str(exc))
            self._record_failure(request, model, payload, latency_ms, exc)
            raise
        latency_ms = int((self.clock() - started) * 1000)

        usage = LLMUsage(
            prompt_tokens=_as_int(usage_dict.get("input_tokens")),
            completion_tokens=_as_int(usage_dict.get("output_tokens")),
            cost_usd=_as_float(usage_dict.get("cost")),
        )
        # Only a complete, validated call proves the provider is healthy. A
        # transport-level 200 with malformed JSON must still count as a failure
        # (W8 risk R8: repeated bad payloads must open the breaker).
        self._consecutive_failures = 0
        self._record_usage(
            request.role,
            response_model,
            response_id,
            latency_ms,
            usage,
            max_output_tokens=payload.get("max_output_tokens"),
        )
        return LLMResponse(
            text=text,
            parsed=parsed,
            model=response_model,
            provider=self.provider,
            latency_ms=latency_ms,
            usage=usage,
        )

    # -- request / response -------------------------------------------------

    def _build_payload(self, request: LLMRequest, model: str) -> dict[str, Any]:
        system_parts = [m.content for m in request.messages if m.role == "system"]
        conversation: list[dict[str, str]] = [
            {"role": m.role, "content": m.content} for m in request.messages if m.role != "system"
        ]
        instructions = "\n\n".join(system_parts) or None
        if not conversation:
            conversation = [{"role": "user", "content": instructions or ""}]
            instructions = None
        if request.response_schema is not None:
            schema_hint = (
                "Respond with one JSON object only, matching this JSON schema exactly. "
                "No prose, no markdown.\n" + json.dumps(request.response_schema)
            )
            instructions = f"{instructions}\n\n{schema_hint}" if instructions else schema_hint
        payload: dict[str, Any] = {
            "model": model,
            "input": conversation,
            "max_output_tokens": effective_max_output_tokens(request, model),
            "temperature": request.temperature,
        }
        if instructions:
            payload["instructions"] = instructions
        if request.metadata:
            payload["metadata"] = dict(request.metadata)
        if request.response_schema is not None:
            payload["_response_schema"] = request.response_schema  # local only; stripped below
        return payload

    def _send(self, payload: dict[str, Any]) -> dict[str, Any]:
        payload.pop("_response_schema", None)  # local marker only, never sent
        url = f"{self.base_url.rstrip('/')}/responses"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        attempt = 0
        while True:
            self._requests_made += 1
            try:
                return (self.transport or self._urllib_transport)(
                    url, payload, headers, self.timeout_s
                )
            except _TransportError as exc:
                retryable = exc.status is None or exc.status in _RETRYABLE_STATUS
                if not retryable or attempt >= self.max_retries:
                    raise LLMError(f"adaption_request_failed: {exc}") from exc
                self.sleep(0.5 * (2**attempt) + random.uniform(0.0, 0.3))
                attempt += 1

    @staticmethod
    def _urllib_transport(
        url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float
    ) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise _TransportError(f"http_{exc.code}", status=exc.code) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise _TransportError(f"transport: {exc.__class__.__name__}") from exc
        try:
            parsed = json.loads(data)
        except json.JSONDecodeError as exc:
            raise _TransportError("invalid_response_body") from exc
        if not isinstance(parsed, dict):
            raise _TransportError("unexpected_response_shape")
        return parsed

    @staticmethod
    def _read_response(
        response: Mapping[str, Any],
    ) -> tuple[str, dict[str, Any], str, str | None]:
        usage = response.get("usage")
        usage_dict = usage if isinstance(usage, dict) else {}
        model = str(response.get("model") or "")
        response_id = response.get("id")
        rid = str(response_id) if response_id else None
        error = response.get("error")
        if isinstance(error, dict) and error.get("message"):
            raise _ResponseError(
                f"adaption_error: {error.get('code')}: {error.get('message')}",
                usage_dict,
                model,
                rid,
            )
        incomplete = response.get("incomplete_details")
        if isinstance(incomplete, dict) and incomplete.get("reason") == "max_output_tokens":
            raise _ResponseError(
                "adaption_truncated_output: max_output_tokens reached; raise the token budget",
                usage_dict,
                model,
                rid,
            )
        text = response.get("output_text")
        if not isinstance(text, str) or not text.strip():
            # Fall back to assembling message output parts.
            parts: list[str] = []
            for item in response.get("output", []) or []:
                if isinstance(item, dict) and item.get("type") == "message":
                    for content in item.get("content", []) or []:
                        if isinstance(content, dict) and content.get("type") == "output_text":
                            parts.append(str(content.get("text", "")))
            text = "".join(parts)
        if not text.strip():
            raise _ResponseError("adaption_empty_output: no text", usage_dict, model, rid)
        return text, usage_dict, model, rid

    def _parse_and_validate(
        self,
        text: str,
        request: LLMRequest,
        usage_dict: dict[str, Any],
        model: str,
        response_id: str | None,
    ) -> tuple[dict[str, JsonValue] | None, dict[str, Any], str, str | None]:
        if request.response_schema is None:
            return _try_parse_json(text), usage_dict, model, response_id
        candidate = text
        for attempt in range(2):
            parsed = _try_parse_json(candidate)
            problem = _schema_problem(parsed, request.response_schema)
            if problem is None:
                return parsed, usage_dict, model, response_id
            if attempt == 0:
                repair_payload = self._build_payload(request, model_for_role(request.role))
                repair_payload["input"] = list(repair_payload["input"]) + [
                    {"role": "assistant", "content": candidate},
                    {
                        "role": "user",
                        "content": (
                            "Your previous answer was invalid: "
                            f"{problem}. Return only the corrected JSON object."
                        ),
                    },
                ]
                response = self._send(repair_payload)
                first_usage = usage_dict
                try:
                    candidate, repair_usage, model, response_id = self._read_response(response)
                except _ResponseError as exc:
                    # W8 reconciliation: keep the first attempt's reported usage on
                    # a failed repair instead of losing the billed first call.
                    exc.usage = _merge_usage(first_usage, exc.usage)
                    raise
                # A repaired call costs both attempts; never drop the first.
                usage_dict = _merge_usage(first_usage, repair_usage)
        raise _ResponseError("adaption_schema_mismatch", usage_dict, model, response_id)

    # -- bookkeeping --------------------------------------------------------

    def _fail(self, reason: str) -> None:
        self._consecutive_failures += 1
        self._last_error = f"adaption_unavailable: {reason}"
        if self._consecutive_failures >= 3:
            self._unavailable_until = self.clock() + 60.0

    def _record_usage(
        self,
        role: LLMRole,
        model: str,
        response_id: str | None,
        latency_ms: int,
        usage: LLMUsage,
        *,
        max_output_tokens: int | None = None,
    ) -> None:
        self._append_ledger(
            {
                "provider": self.provider,
                "role": role.value,
                "model": model,
                "response_id": response_id,
                "outcome": "success",
                "cost_usd": usage.cost_usd,
                "cost_status": "reported" if usage.cost_usd is not None else "unreported",
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "max_output_tokens": max_output_tokens,
                "latency_ms": latency_ms,
                "requests_made": self._requests_made,
            }
        )

    def _record_failure(
        self,
        request: LLMRequest,
        model: str,
        payload: Mapping[str, Any],
        latency_ms: int,
        error: LLMError,
    ) -> None:
        """Record a failed call without inventing a dollar cost.

        The API returns no usage for transport failures, so those costs are
        unknown. When the response did arrive (truncated, empty or in-body
        error) and reported usage, that reported cost is recorded instead.
        A labelled input-token estimate and the output ceiling are always
        stored so a worst-case bound can be computed from the price table.
        """
        usage = getattr(error, "usage", None) or {}
        reported_cost = _as_float(usage.get("cost"))
        self._append_ledger(
            {
                "provider": self.provider,
                "role": request.role.value,
                "model": getattr(error, "model", None) or model,
                "response_id": getattr(error, "response_id", None),
                "outcome": "error",
                "error_code": str(error)[:160],
                "cost_usd": reported_cost,
                "cost_status": "reported" if reported_cost is not None else "unknown",
                "prompt_tokens": _as_int(usage.get("input_tokens")),
                "completion_tokens": _as_int(usage.get("output_tokens")),
                "estimated_input_tokens": max(1, len(json.dumps(payload)) // 4),
                "max_output_tokens": payload.get("max_output_tokens", request.max_tokens),
                "latency_ms": latency_ms,
                "requests_made": self._requests_made,
            }
        )

    def _append_ledger(self, entry: dict[str, Any]) -> None:
        if self.usage_ledger is None:
            return
        entry = {"ts": datetime.now(timezone.utc).isoformat(), **entry}
        try:
            self.usage_ledger.parent.mkdir(parents=True, exist_ok=True)
            with self.usage_ledger.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry) + "\n")
        except OSError:
            # Observability must never break a model call.
            return


def _merge_usage(first: Mapping[str, Any], second: Mapping[str, Any]) -> dict[str, Any]:
    """Sum token and cost fields across attempts; unknown stays unknown only if both are."""
    merged: dict[str, Any] = {}
    for key in ("input_tokens", "output_tokens", "cost"):
        values = [v for v in (first.get(key), second.get(key)) if isinstance(v, (int, float))]
        if values:
            merged[key] = sum(values)
    return merged


def _try_parse_json(text: str) -> dict[str, JsonValue] | None:
    stripped = text.strip()
    match = _JSON_FENCE.search(stripped)
    if match:
        stripped = match.group(1).strip()
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError:
        start, end = stripped.find("{"), stripped.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            value = json.loads(stripped[start : end + 1])
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


def _schema_problem(value: Any, schema: Mapping[str, Any], path: str = "$") -> str | None:
    """Minimal JSON-schema check: type, required, properties, items, enums and bounds.

    Enough for our role contracts; the engine still performs full Pydantic
    validation afterwards. Enforcing enums/lengths/maxItems here lets the
    provider repair an invalid role payload once instead of returning it for
    the caller to drop.
    """
    expected = schema.get("type")
    if isinstance(expected, list):
        allowed = expected
        matched = False
        for option in allowed:
            if option == "null" and value is None or option == "string" and isinstance(value, str) or option == "integer" and isinstance(value, int) and not isinstance(value, bool) or option == "number" and isinstance(value, (int, float)) and not isinstance(value, bool) or option == "boolean" and isinstance(value, bool) or option == "array" and isinstance(value, list) or option == "object" and isinstance(value, dict):
                matched = True
        if not matched:
            return f"{path} must be one of types {allowed}"
        expected = None
    if expected == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        for key in schema.get("required", []) or []:
            if key not in value:
                return f"{path}.{key} is required"
        for key, subschema in (schema.get("properties") or {}).items():
            if key in value and isinstance(subschema, dict):
                problem = _schema_problem(value[key], subschema, f"{path}.{key}")
                if problem:
                    return problem
    elif expected == "array":
        if not isinstance(value, list):
            return f"{path} must be an array"
        if isinstance(schema.get("minItems"), int) and len(value) < schema["minItems"]:
            return f"{path} must have at least {schema['minItems']} items"
        if isinstance(schema.get("maxItems"), int) and len(value) > schema["maxItems"]:
            return f"{path} must have at most {schema['maxItems']} items"
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                problem = _schema_problem(item, item_schema, f"{path}[{index}]")
                if problem:
                    return problem
    elif expected == "string":
        if not isinstance(value, str):
            return f"{path} must be a string"
        if isinstance(schema.get("minLength"), int) and len(value) < schema["minLength"]:
            return f"{path} must have at least {schema['minLength']} characters"
        if isinstance(schema.get("maxLength"), int) and len(value) > schema["maxLength"]:
            return f"{path} must have at most {schema['maxLength']} characters"
        pattern = schema.get("pattern")
        if isinstance(pattern, str) and re.search(pattern, value) is None:
            return f"{path} does not match the required pattern"
    elif expected == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
        return f"{path} must be an integer"
    elif expected == "number" and (not isinstance(value, (int, float)) or isinstance(value, bool)):
        return f"{path} must be a number"
    elif expected == "boolean" and not isinstance(value, bool):
        return f"{path} must be a boolean"
    enum = schema.get("enum")
    if isinstance(enum, list) and value not in enum:
        return f"{path} must be one of {enum}"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        minimum = schema.get("minimum")
        maximum = schema.get("maximum")
        if isinstance(minimum, (int, float)) and value < minimum:
            return f"{path} must be >= {minimum}"
        if isinstance(maximum, (int, float)) and value > maximum:
            return f"{path} must be <= {maximum}"
    return None


def _as_int(value: Any) -> int | None:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _as_float(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def build_adaption_client(usage_ledger: Path | None = None) -> AdaptionClient:
    """Factory used by provider selection. Never raises when unconfigured.

    W8: refuses to build a live client unless ``TEMPO_INFERENCE_MODE`` explicitly
    allows model-assisted inference.  A credential alone is never enough.
    """

    from app.inference import provider_limits, require_model_assisted

    require_model_assisted("the Adaption provider")
    timeout_s, max_retries = provider_limits()
    return AdaptionClient(
        usage_ledger=usage_ledger
        or Path(os.environ.get("ADAPTION_USAGE_LEDGER", "data/adaption/usage.jsonl")),
        timeout_s=timeout_s,
        max_retries=max_retries,
    )
