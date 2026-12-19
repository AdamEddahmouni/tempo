"""Adaption provider behavior: offline, injected transport, graceful failure."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.interfaces.llm import LLMError, LLMMessage, LLMRequest, LLMRole
from app.providers.adaption import AdaptionClient, _TransportError

SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["hypotheses"],
    "properties": {"hypotheses": {"type": "array"}},
}


def make_request(
    role: LLMRole = LLMRole.DIAGNOSE, schema: dict[str, Any] | None = None
) -> LLMRequest:
    return LLMRequest(
        role=role,
        messages=[
            LLMMessage(role="system", content="You diagnose stalled deals."),
            LLMMessage(role="user", content="Thread: brand asked for perpetual usage."),
        ],
        response_schema=schema,
    )


def ok_response(text: str, model: str = "gemma-4-31b-it") -> dict[str, Any]:
    return {
        "id": "resp_test",
        "output_text": text,
        "model": model,
        "usage": {"input_tokens": 100, "output_tokens": 20, "cost": 0.001},
    }


class Recorder:
    """Transport double: records calls and replays queued results."""

    def __init__(self, results: list[Any]) -> None:
        self.results = list(results)
        self.calls: list[tuple[str, dict[str, Any], dict[str, str], float]] = []

    def __call__(
        self, url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float
    ) -> dict[str, Any]:
        self.calls.append((url, payload, headers, timeout))
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def make_client(
    transport: Recorder, ledger: Path | None = None, retries: int = 2
) -> AdaptionClient:
    return AdaptionClient(
        api_key="pt_test_key",
        transport=transport,
        sleep=lambda _seconds: None,
        usage_ledger=ledger,
        max_retries=retries,
    )


def test_unavailable_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    client = AdaptionClient()
    assert client.available is False
    with pytest.raises(LLMError):
        client.complete(make_request())


def test_available_with_key() -> None:
    assert AdaptionClient(api_key="pt_test_key").available is True
    assert AdaptionClient(api_key="pt_test_key").provider == "adaption"


def test_complete_maps_request_and_usage() -> None:
    transport = Recorder([ok_response('{"hypotheses": [{"code": "terms_usage_rights"}]}')])
    client = make_client(transport)

    response = client.complete(make_request())

    assert response.parsed == {"hypotheses": [{"code": "terms_usage_rights"}]}
    assert response.provider == "adaption"
    assert response.model == "gemma-4-31b-it"
    assert response.usage.prompt_tokens == 100
    assert response.usage.completion_tokens == 20
    assert response.usage.cost_usd == 0.001

    url, payload, headers, _timeout = transport.calls[0]
    assert url.endswith("/responses")
    assert headers["Authorization"] == "Bearer pt_test_key"
    assert payload["instructions"] == "You diagnose stalled deals."
    assert payload["input"] == [
        {"role": "user", "content": "Thread: brand asked for perpetual usage."}
    ]
    assert payload["max_output_tokens"] == 1200


def test_fenced_json_is_extracted() -> None:
    transport = Recorder([ok_response('```json\n{"hypotheses": []}\n```')])
    assert make_client(transport).complete(make_request()).parsed == {"hypotheses": []}


def test_retries_on_retryable_status_then_succeeds() -> None:
    transport = Recorder(
        [
            _TransportError("http_503", status=503),
            _TransportError("http_429", status=429),
            ok_response('{"hypotheses": []}'),
        ]
    )
    response = make_client(transport).complete(make_request())
    assert response.parsed == {"hypotheses": []}
    assert len(transport.calls) == 3


def test_auth_error_is_not_retried() -> None:
    transport = Recorder([_TransportError("http_401", status=401)])
    client = make_client(transport)
    with pytest.raises(LLMError):
        client.complete(make_request())
    assert len(transport.calls) == 1


def test_exhausted_retries_raise_llm_error() -> None:
    transport = Recorder([_TransportError("http_502", status=502)] * 3)
    with pytest.raises(LLMError):
        make_client(transport).complete(make_request())


def test_invalid_json_without_schema_returns_text_only() -> None:
    transport = Recorder([ok_response("not json at all")])
    response = make_client(transport).complete(make_request())
    assert response.parsed is None
    assert response.text == "not json at all"


def test_schema_mismatch_triggers_one_repair_attempt() -> None:
    transport = Recorder(
        [
            ok_response('{"wrong": true}'),
            ok_response('{"hypotheses": []}'),
        ]
    )
    response = make_client(transport).complete(make_request(schema=SCHEMA))
    assert response.parsed == {"hypotheses": []}
    assert len(transport.calls) == 2
    repair_input = transport.calls[1][1]["input"]
    assert repair_input[-1]["role"] == "user"
    assert "invalid" in repair_input[-1]["content"]


def test_schema_mismatch_twice_fails_closed() -> None:
    transport = Recorder([ok_response('{"wrong": true}'), ok_response('{"still": "wrong"}')])
    with pytest.raises(LLMError):
        make_client(transport).complete(make_request(schema=SCHEMA))


def test_usage_ledger_records_no_prompt_text(tmp_path: Path) -> None:
    ledger = tmp_path / "usage.jsonl"
    transport = Recorder([ok_response('{"hypotheses": []}')])
    make_client(transport, ledger=ledger).complete(make_request())

    entries = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
    assert len(entries) == 1
    entry = entries[0]
    assert entry["role"] == "diagnose"
    assert entry["cost_usd"] == 0.001
    assert entry["response_id"] == "resp_test"
    assert "Thread: brand asked" not in ledger.read_text(encoding="utf-8")


def test_circuit_breaker_opens_after_three_failures() -> None:
    now = {"value": 100.0}
    transport = Recorder([_TransportError("transport: URLError")] * 3)
    client = AdaptionClient(
        api_key="pt_test_key",
        transport=transport,
        sleep=lambda _seconds: None,
        max_retries=0,
        clock=lambda: now["value"],
    )
    for _ in range(3):
        with pytest.raises(LLMError):
            client.complete(make_request())
    assert client.available is False
    now["value"] += 61.0
    assert client.available is True


def read_ledger(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_failure_is_ledgered_with_unknown_cost(tmp_path: Path) -> None:
    ledger = tmp_path / "usage.jsonl"
    transport = Recorder([_TransportError("http_502", status=502)] * 3)
    with pytest.raises(LLMError):
        make_client(transport, ledger=ledger).complete(make_request())

    entry = read_ledger(ledger)[0]
    assert entry["outcome"] == "error"
    assert entry["cost_usd"] is None
    assert entry["cost_status"] == "unknown"
    assert entry["requests_made"] == 3
    assert entry["estimated_input_tokens"] > 0
    assert entry["max_output_tokens"] == 1200


def test_auth_failure_is_ledgered_once_and_not_retried(tmp_path: Path) -> None:
    ledger = tmp_path / "usage.jsonl"
    transport = Recorder([_TransportError("http_401", status=401)])
    with pytest.raises(LLMError):
        make_client(transport, ledger=ledger).complete(make_request())

    entry = read_ledger(ledger)[0]
    assert entry["outcome"] == "error"
    assert entry["requests_made"] == 1
    assert len(transport.calls) == 1


def test_retry_count_recorded_on_success(tmp_path: Path) -> None:
    ledger = tmp_path / "usage.jsonl"
    transport = Recorder(
        [_TransportError("http_503", status=503), ok_response('{"hypotheses": []}')]
    )
    make_client(transport, ledger=ledger).complete(make_request())

    entry = read_ledger(ledger)[0]
    assert entry["outcome"] == "success"
    assert entry["requests_made"] == 2
    assert entry["cost_status"] == "reported"


def test_in_body_error_raises() -> None:
    transport = Recorder(
        [
            {
                "error": {"code": "server_error", "message": "provider failed"},
                "output_text": "",
                "output": [],
            }
        ]
    )
    with pytest.raises(LLMError, match="adaption_error"):
        make_client(transport).complete(make_request())


def test_truncated_output_raises_and_records_reported_cost(tmp_path: Path) -> None:
    ledger = tmp_path / "usage.jsonl"
    transport = Recorder(
        [
            {
                "id": "resp_trunc",
                "output_text": "",
                "output": [],
                "model": "deepseek-v4.1-flash-1017",
                "incomplete_details": {"reason": "max_output_tokens"},
                "usage": {"input_tokens": 200, "output_tokens": 700, "cost": 0.0015},
            }
        ]
    )
    with pytest.raises(LLMError, match="adaption_truncated_output"):
        make_client(transport, ledger=ledger).complete(make_request())

    entry = read_ledger(ledger)[0]
    assert entry["outcome"] == "error"
    assert entry["cost_status"] == "reported"
    assert entry["cost_usd"] == 0.0015
    assert entry["response_id"] == "resp_trunc"


def test_empty_output_raises() -> None:
    transport = Recorder([{"output_text": "", "output": []}])
    with pytest.raises(LLMError, match="adaption_empty_output"):
        make_client(transport).complete(make_request())


def test_repair_success_records_summed_usage() -> None:
    # W8 reconciliation: a repaired call is billed for both attempts.
    first = ok_response('{"wrong": true}')
    first["usage"] = {"input_tokens": 100, "output_tokens": 20, "cost": 0.001}
    second = ok_response('{"hypotheses": []}')
    second["usage"] = {"input_tokens": 50, "output_tokens": 10, "cost": 0.0005}
    transport = Recorder([first, second])

    response = make_client(transport).complete(make_request(schema=SCHEMA))

    assert response.parsed == {"hypotheses": []}
    assert response.usage.prompt_tokens == 150
    assert response.usage.completion_tokens == 30
    assert response.usage.cost_usd == 0.0015


def test_failed_repair_keeps_first_attempt_usage(tmp_path: Path) -> None:
    ledger = tmp_path / "usage.jsonl"
    first = ok_response('{"wrong": true}')
    first["usage"] = {"input_tokens": 100, "output_tokens": 20, "cost": 0.001}
    second = {
        "id": "resp_bad",
        "output_text": "",
        "output": [],
        "model": "gemma-4-31b-it",
        "usage": {"input_tokens": 50, "output_tokens": 10, "cost": 0.0005},
    }
    transport = Recorder([first, second])
    client = make_client(transport, ledger=ledger)

    with pytest.raises(LLMError, match="adaption_empty_output"):
        client.complete(make_request(schema=SCHEMA))

    entry = read_ledger(ledger)[0]
    assert entry["outcome"] == "error"
    assert entry["cost_status"] == "reported"
    assert entry["cost_usd"] == 0.0015


def test_schema_failures_open_the_circuit_breaker() -> None:
    now = {"value": 100.0}
    # Each complete() call costs two requests (initial + repair).
    transport = Recorder([ok_response('{"wrong": true}')] * 6)
    client = AdaptionClient(
        api_key="pt_test_key",
        transport=transport,
        sleep=lambda _seconds: None,
        max_retries=0,
        clock=lambda: now["value"],
    )
    for _ in range(3):
        with pytest.raises(LLMError):
            client.complete(make_request(schema=SCHEMA))
    assert len(transport.calls) == 6
    assert client.available is False
    now["value"] += 61.0
    assert client.available is True


def test_truncated_outputs_open_the_circuit_breaker() -> None:
    now = {"value": 100.0}
    truncated = {
        "id": "resp_trunc",
        "output_text": "",
        "output": [],
        "model": "deepseek-v4.1-flash-1017",
        "incomplete_details": {"reason": "max_output_tokens"},
        "usage": {"input_tokens": 200, "output_tokens": 3000, "cost": 0.0037},
    }
    transport = Recorder([truncated] * 3)
    client = AdaptionClient(
        api_key="pt_test_key",
        transport=transport,
        sleep=lambda _seconds: None,
        max_retries=0,
        clock=lambda: now["value"],
    )
    for _ in range(3):
        with pytest.raises(LLMError):
            client.complete(make_request())
    assert client.available is False


def test_a_success_resets_the_failure_counter() -> None:
    now = {"value": 100.0}
    transport = Recorder(
        [
            _TransportError("transport: URLError"),
            _TransportError("transport: URLError"),
            ok_response('{"hypotheses": []}'),
            _TransportError("transport: URLError"),
            _TransportError("transport: URLError"),
        ]
    )
    client = AdaptionClient(
        api_key="pt_test_key",
        transport=transport,
        sleep=lambda _seconds: None,
        max_retries=0,
        clock=lambda: now["value"],
    )
    for _ in range(2):
        with pytest.raises(LLMError):
            client.complete(make_request())
    client.complete(make_request())
    for _ in range(2):
        with pytest.raises(LLMError):
            client.complete(make_request())
    assert client.available is True


def test_reasoning_model_gets_the_minimum_output_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transport = Recorder([ok_response('{"hypotheses": []}')])
    make_client(transport).complete(make_request())
    assert transport.calls[0][1]["max_output_tokens"] == 1200

    monkeypatch.setenv("ADAPTION_MODEL_DIAGNOSE", "deepseek-v4.1-flash-1017")
    transport2 = Recorder(
        [ok_response('{"hypotheses": []}', model="deepseek-v4.1-flash-1017")]
    )
    make_client(transport2).complete(make_request())
    # Phase 4B: diagnose role floor for DeepSeek is 4000 (reasoning + visible JSON).
    assert transport2.calls[0][1]["max_output_tokens"] == 4000
    assert transport2.calls[0][1]["model"] == "deepseek-v4.1-flash-1017"


def test_role_specific_reasoning_budgets_are_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADAPTION_MODEL_EXTRACT", "deepseek-v4.1-flash-1017")
    monkeypatch.setenv("ADAPTION_MODEL_DIAGNOSE", "deepseek-v4.1-flash-1017")
    monkeypatch.setenv("ADAPTION_MODEL_PROPOSE", "deepseek-v4.1-flash-1017")
    for role, floor in (
        (LLMRole.EXTRACT_CLAIMS, 4500),
        (LLMRole.DIAGNOSE, 4000),
        (LLMRole.PROPOSE_ACTIONS, 5000),
    ):
        transport = Recorder(
            [ok_response('{"claims": []}', model="deepseek-v4.1-flash-1017")]
        )
        request = LLMRequest(
            role=role,
            messages=[LLMMessage(role="user", content="Return JSON.")],
        )
        make_client(transport).complete(request)
        assert transport.calls[0][1]["max_output_tokens"] == floor


def test_failure_ledger_uses_the_effective_output_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = tmp_path / "usage.jsonl"
    truncated = {
        "id": "resp_trunc",
        "output_text": "",
        "output": [],
        "model": "deepseek-v4.1-flash-1017",
        "incomplete_details": {"reason": "max_output_tokens"},
        "usage": {"input_tokens": 200, "output_tokens": 3000, "cost": 0.0037},
    }
    transport = Recorder([truncated])
    monkeypatch.setenv("ADAPTION_MODEL_DIAGNOSE", "deepseek-v4.1-flash-1017")
    client = make_client(transport, ledger=ledger)
    with pytest.raises(LLMError):
        client.complete(make_request())
    entry = read_ledger(ledger)[0]
    assert entry["max_output_tokens"] == 4000
