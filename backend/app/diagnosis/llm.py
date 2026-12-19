"""Optional model-suggested blocker hypotheses.

The model sees only the reconstructed claims (never raw email text), its output
is schema-validated against the fixed taxonomy, every cited claim id must exist
in the state, and the confidence is capped so a model suggestion can never be
the primary blocker on its own. Any failure degrades silently to rules-only.
"""

from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.diagnosis.view import StateView
from app.domain.context import Claim, DealState
from app.domain.intelligence import BlockerCode
from app.interfaces.llm import LLMClient, LLMError, LLMMessage, LLMRequest, LLMRole
from app.observability import (
    ROLE_DIAGNOSE,
    mark_provider_error,
    mark_provider_success,
    new_stage,
    record_rejection,
)

MAX_LLM_HYPOTHESES = 5
_CODES = {c.value for c in BlockerCode}
RESPONSE_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "hypotheses": {
            "type": "array",
            "maxItems": MAX_LLM_HYPOTHESES,
            "items": {
                "type": "object",
                "required": ["code", "confidence", "rationale", "claim_ids"],
                "properties": {
                    "code": {"type": "string", "enum": sorted(_CODES)},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "rationale": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 400,
                    },
                    "claim_ids": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 6,
                        "items": {"type": "string"},
                    },
                },
            },
        },
        "insufficient_evidence": {"type": "boolean"},
    },
    "required": ["hypotheses"],
}


class _LLMHypothesis(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str
    confidence: float = Field(ge=0, le=1)
    rationale: str = Field(min_length=1, max_length=400)
    claim_ids: list[str] = Field(min_length=1, max_length=6)


def _request(state: DealState, existing_codes: set[str] | None = None) -> LLMRequest:
    facts = [
        {
            "id": c.id,
            "fact": f"{c.subject}.{c.predicate}",
            "value": c.value,
            "status": c.status.value,
            "party": c.party.value if c.party else None,
            "modality": c.modality.value if c.modality else None,
            "has_evidence": bool(c.evidence),
        }
        for c in state.claims
        if c.valid_to is None and c.subject != "security"
    ][:120]
    existing = sorted(existing_codes or set())
    system = (
        "Suggest ONLY additional blockers for a stalled creator-brand deal, using ONLY the listed "
        "verified active facts. Deterministic rules are authoritative and already ran. "
        f"Existing rule-covered blocker codes: {existing}. Never repeat those codes. "
        f"Allowed blocker codes: {sorted(_CODES)}. Cite claim ids that directly establish the "
        "blocker. Rules for new hypotheses: (1) Never suggest communication_silence or any "
        "symptom/contributing code as an additional blocker. (2) Suggest terms_compensation only "
        "when a listed fact explicitly states a rejected, below-floor, or uncompensated fee demand; "
        "a fee amount alone is not a compensation blocker. (3) Suggest terms_usage_rights or "
        "terms_exclusivity only when the cited facts show an actual usage-rights or exclusivity "
        "conflict or violation, not merely a mention of those words. (4) Suggest contract_legal only "
        "for a cited legal/contract clause that is disputed or non-compliant. (5) Suggest "
        "conflicting_information only when two listed opposing active positions exist for the same "
        "subject.predicate. (6) Suggest budget_mismatch only when a stated budget ceiling is below a "
        "stated floor or rejected offer. (7) Return at most 2 hypotheses, each with confidence >= "
        "0.8. If no additional blocker is clearly supported, return hypotheses=[]; do not invent "
        "extras. Return JSON "
        '{"hypotheses":[{"code","confidence","rationale","claim_ids"}],"insufficient_evidence":bool}.'
    )
    return LLMRequest(
        role=LLMRole.DIAGNOSE,
        messages=[
            LLMMessage(role="system", content=system),
            LLMMessage(
                role="user",
                content=json.dumps(
                    {
                        "deal_id": state.deal_id,
                        "existing_rule_blockers": existing,
                        "verified_active_facts": facts,
                    },
                    sort_keys=True,
                    default=str,
                ),
            ),
        ],
        response_schema=RESPONSE_SCHEMA,
        temperature=0.0,
        max_tokens=900,
        metadata={"deal_id": state.deal_id, "stage": "w1.diagnose"},
    )


def llm_hypotheses_with_diagnostics(
    client: LLMClient,
    state: DealState,
    view: StateView,
    *,
    cap: float,
    existing_codes: set[str] | None = None,
) -> tuple[list[tuple[str, float, str, list[Claim]]], list[str], dict]:
    reasons: list[str] = []
    diag = new_stage(ROLE_DIAGNOSE, requested=True)
    if not client.available:
        diag["fallback"] = True
        diag["degraded_reason"] = "llm_unavailable"
        return [], ["llm_unavailable"], diag
    try:
        response = client.complete(_request(state, existing_codes))
    except LLMError as exc:
        stable = mark_provider_error(diag, exc, attempted=True)
        diag["degraded_reason"] = stable
        return [], [f"llm_error:{type(exc).__name__}", stable], diag
    except Exception as exc:  # noqa: BLE001
        diag["provider_attempted"] = True
        diag["fallback"] = True
        diag["degraded_reason"] = "llm_provider_error"
        return [], [f"llm_exception:{type(exc).__name__}"], diag

    mark_provider_success(diag, response)
    payload = response.parsed
    if not isinstance(payload, dict) or not isinstance(payload.get("hypotheses", []), list):
        diag["malformed"] = True
        diag["fallback"] = True
        diag["degraded_reason"] = "llm_malformed_output"
        return [], ["llm_malformed_output"], diag
    raw_items = payload.get("hypotheses", [])
    diag["candidates_produced"] = len(raw_items)
    out: list[tuple[str, float, str, list[Claim]]] = []
    dropped = 0
    existing = existing_codes or set()
    for item in raw_items[:MAX_LLM_HYPOTHESES]:
        try:
            hyp = _LLMHypothesis.model_validate(item)
        except ValidationError as exc:
            dropped += 1
            diag["schema_validation_failed"] = True
            diag["schema_dropped"] += 1
            fields = sorted({str(err.get("loc", ("item",))[0]) for err in exc.errors()})
            record_rejection(
                diag, "schema_invalid_" + (fields[0] if fields else "item")
            )
            continue
        claims = [
            view.by_id[cid]
            for cid in hyp.claim_ids
            if cid in view.by_id and view.by_id[cid].evidence
        ]
        if hyp.code not in _CODES or not claims:
            dropped += 1
            code = "unknown_code" if hyp.code not in _CODES else "no_evidence_linked_claim"
            record_rejection(diag, code, unsupported=True)
            continue
        if hyp.code in existing:
            diag["duplicates"] = int(diag.get("duplicates", 0)) + 1
            continue
        out.append((hyp.code, round(min(cap, hyp.confidence), 3), hyp.rationale, claims))
    diag["accepted"] = len(out)
    if dropped:
        reason = f"llm_hypotheses_dropped:{dropped}"
        reasons.append(reason)
        diag["degraded_reason"] = reason
        diag["fallback"] = not out
    return out, reasons, diag


def llm_hypotheses(
    client: LLMClient,
    state: DealState,
    view: StateView,
    *,
    cap: float,
    existing_codes: set[str] | None = None,
) -> tuple[list[tuple[str, float, str, list[Claim]]], list[str]]:
    """Backward-compatible wrapper returning only hypotheses and degrade reasons."""

    out, reasons, _ = llm_hypotheses_with_diagnostics(
        client, state, view, cap=cap, existing_codes=existing_codes
    )
    return out, reasons
