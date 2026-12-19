"""Application service orchestration for the W5 API.

The workflow owns sequencing and persistence, not intelligence:

    events -> engine.reconstruct_state -> engine.diagnose/propose/validate/rank
           -> engine.decide -> persist atomically -> API response

Every intelligence step is delegated to the injected ``DealIntelligenceEngine``.
This module validates engine output against W0 contracts and evidence, keeps
history immutable, and records provenance (state revisions, decision diffs,
engine mode, weights version).
"""

from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Callable
from contextlib import ExitStack
from datetime import datetime
from typing import TypeVar

from pydantic import ValidationError

from app.api.contracts import (
    CreateDecisionRequest,
    CreateEventRequest,
    CreateEventResponse,
    DealDetailResponse,
    DealSummary,
    DecisionDiffResponse,
    DecisionResponse,
    EvalSummaryResponse,
    FeedbackRequest,
    FeedbackResponse,
    OperationsQueueResponse,
    PolicyListResponse,
    PolicyUpdateRequest,
    PreferenceResponse,
    TimelineResponse,
)
from app.canonical import canonical_sha256, resolved_state_hash
from app.domain.base import JsonValue
from app.domain.context import Deal, DealState, Event, EvidenceRef
from app.domain.intelligence import (
    ActionCandidate,
    ActionType,
    ApprovalTier,
    ConstraintCheck,
    ConstraintSeverity,
    Decision,
    DecisionDiff,
    DecisionFeedback,
    DecisionOptions,
    DecisionStatus,
    FeedbackVerdict,
    PreferenceScope,
    PreferenceSnapshot,
)
from app.interfaces.engine import DealIntelligenceEngine
from app.interfaces.llm import LLMError
from app.services.diff import build_decision_diff
from app.services.engine import EngineRuntime, ProviderRuntime
from app.settings import Settings
from app.store.repository import (
    DuplicateError,
    Repository,
    utc_now,
)

T = TypeVar("T")


class WorkflowError(RuntimeError):
    status_code = 400
    code = "workflow_error"

    def __init__(
        self,
        message: str,
        *,
        details: dict[str, JsonValue] | None = None,
        code: str | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details: dict[str, JsonValue] = details or {}
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class InvalidRequestError(WorkflowError):
    status_code = 400
    code = "invalid_request"


class DealNotFoundError(WorkflowError):
    status_code = 404
    code = "deal_not_found"

    def __init__(self, deal_id: str) -> None:
        super().__init__(f"Deal {deal_id!r} was not found.", details={"deal_id": deal_id})


class DecisionNotFoundError(WorkflowError):
    status_code = 404
    code = "decision_not_found"

    def __init__(self, decision_id: str) -> None:
        super().__init__(
            f"Decision {decision_id!r} was not found.", details={"decision_id": decision_id}
        )


class DiffNotFoundError(WorkflowError):
    status_code = 404
    code = "diff_not_found"

    def __init__(self, decision_id: str) -> None:
        super().__init__(
            f"No decision diff is stored for decision {decision_id!r}.",
            details={"decision_id": decision_id},
        )


class PreferencesNotFoundError(WorkflowError):
    status_code = 404
    code = "preferences_not_found"

    def __init__(self) -> None:
        super().__init__(
            "No learned preference snapshot exists yet; default weights apply.",
            details={"hint": "Submit manager feedback to create a preference snapshot."},
        )


class PolicyRejectedError(WorkflowError):
    status_code = 422
    code = "invalid_policy"


class ActionPolicyViolationError(PolicyRejectedError):
    status_code = 422
    code = "policy_violation"


class CreatorConsentRequiredError(WorkflowError):
    status_code = 422
    code = "creator_consent_required"


class InvalidPreferenceScopeError(WorkflowError):
    status_code = 422
    code = "invalid_preference_scope"


class DecisionStaleError(WorkflowError):
    status_code = 409
    code = "decision_stale"


class DecisionAlreadyFinalizedError(WorkflowError):
    status_code = 409
    code = "decision_already_finalized"


class IdempotencyConflictError(WorkflowError):
    status_code = 409
    code = "idempotency_conflict"


class UnsupportedStateError(WorkflowError):
    status_code = 409
    code = "unsupported_state"


_INTERNAL_ACTION_TYPES = frozenset(
    {
        ActionType.ABSTAIN_GATHER_EVIDENCE,
        ActionType.VERIFY_INTERNAL_CONFLICT,
        ActionType.ESCALATE_INTERNAL,
        ActionType.WAIT_FOR_TRIGGER,
    }
)
_COMMERCIAL_ACTION_TYPES = frozenset(
    {
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.ACCEPT_TERMS,
        ActionType.PREPARE_REDLINE,
        ActionType.DECLINE_POLITELY,
    }
)
_EXTERNAL_INFO_ACTION_TYPES = frozenset(
    {
        ActionType.SEND_FOLLOWUP,
        ActionType.REQUEST_CLARIFICATION,
        ActionType.SCHEDULE_CALL,
        ActionType.INVOICE_FOLLOWUP,
    }
)
_TIER_RANK: dict[ApprovalTier, int] = {
    ApprovalTier.TIER_A_INTERNAL: 0,
    ApprovalTier.TIER_B_EXTERNAL_INFO: 1,
    ApprovalTier.TIER_C_COMMERCIAL_LEGAL: 2,
}
_RIGHTS_COMMITMENT_PARAM_KEYS = (
    "whitelisting_level",
    "account_level_access",
    "perpetual",
    "perpetual_usage",
    "paid_media",
    "raw_footage",
    "raw_footage_included",
    "ai_training",
    "likeness_generation",
    "commits_date",
)
_CONSENT_VERIFIED_REASON = "Creator consent is verified and on record."


class EngineUnavailableError(WorkflowError):
    status_code = 503
    code = "engine_unavailable"


class ProviderUnavailableError(EngineUnavailableError):
    code = "provider_unavailable"


class EngineOutputError(WorkflowError):
    status_code = 502
    code = "invalid_engine_output"


class Workflow:
    """One request-scoped service over a repository connection."""

    def __init__(
        self,
        repository: Repository,
        *,
        engine_runtime: EngineRuntime,
        provider_runtime: ProviderRuntime,
        settings: Settings,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.repository = repository
        self.engine_runtime = engine_runtime
        self.provider_runtime = provider_runtime
        self.settings = settings
        self._clock = clock or utc_now

    def _now(self) -> datetime:
        return self._clock()

    # ------------------------------------------------------------------
    # engine helpers
    # ------------------------------------------------------------------

    def _require_engine(self) -> DealIntelligenceEngine:
        engine = self.engine_runtime.engine
        if engine is None:
            raise EngineUnavailableError(
                "The decision engine is unavailable; no rules-only fallback is "
                "substituted for a configured external engine.",
                details={"engine": self.engine_runtime.name},
            )
        return engine

    def _run_engine(self, operation: Callable[[], T]) -> T:
        try:
            return operation()
        except sqlite3.Error:
            raise
        except LookupError as exc:
            raise DealNotFoundError(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001 - classified immediately
            self._raise_engine_failure(exc)

    def _raise_engine_failure(self, exc: Exception) -> None:
        details: dict[str, JsonValue] = {"reason": exc.__class__.__name__}
        if isinstance(exc, LLMError):
            raise ProviderUnavailableError(
                "The model provider is unavailable or returned an invalid response.",
                details=details,
            ) from exc
        if isinstance(exc, ValidationError):
            raise EngineOutputError(
                "The engine produced a payload that violates the W0 contracts.",
                details=details,
            ) from exc
        raise EngineUnavailableError(
            "The decision engine failed to complete the request.", details=details
        ) from exc

    def _build_diff(
        self,
        previous: Decision,
        current: Decision,
        state_before: DealState | None,
        state_after: DealState | None,
    ) -> DecisionDiff:
        """One canonical diff: the engine's (W2 fact-level) when offered, else W5's mechanical one."""
        engine = self.engine_runtime.engine
        if engine is not None and getattr(engine, "provides_diff", False):
            return self._run_engine(
                lambda: engine.build_diff(previous, current, state_before, state_after)
            )
        return build_decision_diff(previous, current, state_before, state_after)

    def _check_decision(self, decision: Decision, state: DealState, deal_id: str) -> None:
        if decision.deal_id != deal_id:
            raise EngineOutputError(
                "The engine returned a decision for a different deal.",
                details={"expected": deal_id, "actual": decision.deal_id},
            )
        if (
            decision.state_hash is not None
            and state.state_hash is not None
            and decision.state_hash != state.state_hash
        ):
            raise EngineOutputError(
                "The engine decision does not match the reconstructed state.",
                details={
                    "state_hash": state.state_hash,
                    "decision_state_hash": decision.state_hash,
                },
            )

    def _validate_state(self, state: DealState, deal_id: str) -> None:
        if state.deal_id != deal_id:
            raise EngineOutputError(
                "The engine returned a state for a different deal.",
                details={"expected": deal_id, "actual": state.deal_id},
            )
        events = {event.id: event for event in self.repository.list_events(deal_id)}
        claim_ids: set[str] = set()
        for claim in state.claims:
            if claim.deal_id != deal_id:
                raise EngineOutputError(
                    "A claim belongs to a different deal.",
                    details={"claim_id": claim.id, "deal_id": claim.deal_id},
                )
            if claim.id in claim_ids:
                raise EngineOutputError(
                    "The engine returned duplicate claim ids.",
                    details={"claim_id": claim.id},
                )
            claim_ids.add(claim.id)
            self._validate_refs(claim.evidence, events, owner=f"claim:{claim.id}")
        for dependency in state.dependencies:
            if dependency.deal_id != deal_id:
                raise EngineOutputError(
                    "A dependency belongs to a different deal.",
                    details={"dependency_id": dependency.id},
                )
            self._validate_refs(dependency.evidence, events, owner=f"dependency:{dependency.id}")
        for commitment in state.commitments:
            if commitment.deal_id != deal_id:
                raise EngineOutputError(
                    "A commitment belongs to a different deal.",
                    details={"commitment_id": commitment.id},
                )
            self._validate_refs(commitment.evidence, events, owner=f"commitment:{commitment.id}")

    @staticmethod
    def _validate_refs(refs: list[EvidenceRef], events: dict[str, Event], *, owner: str) -> None:
        for ref in refs:
            event = events.get(ref.event_id)
            if event is None:
                raise EngineOutputError(
                    "The engine cited an evidence event that does not exist.",
                    details={"owner": owner, "event_id": ref.event_id},
                )
            if ref.quote not in event.raw_text:
                raise EngineOutputError(
                    "The engine cited a quote that is not present in the referenced event.",
                    details={
                        "owner": owner,
                        "event_id": ref.event_id,
                        "reason": "quote_not_grounded",
                    },
                )

    # ------------------------------------------------------------------
    # reads
    # ------------------------------------------------------------------

    def _state_for_deal(self, deal_id: str) -> DealState | None:
        revision = self.repository.latest_state_revision(deal_id)
        if revision is not None:
            return revision.state
        engine = self.engine_runtime.engine
        if engine is None:
            return None
        state = self._run_engine(lambda: engine.reconstruct_state(deal_id))
        self._validate_state(state, deal_id)
        return state

    def get_deal(self, deal_id: str) -> tuple[DealDetailResponse, dict[str, str]]:
        parties = self.repository.get_deal_with_parties(deal_id)
        if parties is None:
            raise DealNotFoundError(deal_id)
        deal, creator, brand = parties
        state = self._state_for_deal(deal_id)
        if state is None:
            raise EngineUnavailableError(
                "No reconstructed state is stored and the engine is unavailable.",
                details={"deal_id": deal_id},
            )
        latest = self.repository.latest_decision(deal_id)
        if latest is None:
            stale: bool | None = False
        elif self._policies_changed(latest):
            stale = True  # W8: the policy set changed since this decision was made
        elif latest.state_hash and state.state_hash:
            stale = latest.state_hash != state.state_hash
        else:
            stale = None  # a missing hash means staleness cannot be proven
        response = DealDetailResponse(
            deal=deal,
            creator=creator,
            brand=brand,
            state=state,
            latest_decision_id=(latest.id if latest else None),
        )
        headers = {
            "X-ADI-Decision-Stale": (
                "unknown" if stale is None else ("true" if stale else "false")
            ),
            "X-ADI-Latest-Decision": latest.id if latest else "none",
        }
        return response, headers

    def get_state(self, deal_id: str) -> DealState:
        if self.repository.get_deal(deal_id) is None:
            raise DealNotFoundError(deal_id)
        state = self._state_for_deal(deal_id)
        if state is None:
            raise EngineUnavailableError(
                "No reconstructed state is stored and the engine is unavailable.",
                details={"deal_id": deal_id},
            )
        return state

    def get_timeline(self, deal_id: str) -> TimelineResponse:
        if self.repository.get_deal(deal_id) is None:
            raise DealNotFoundError(deal_id)
        return TimelineResponse(
            deal_id=deal_id,
            events=self.repository.list_events(deal_id),
            claims=self.repository.list_claims(deal_id),
        )

    def list_decisions(self, deal_id: str) -> list[Decision]:
        if self.repository.get_deal(deal_id) is None:
            raise DealNotFoundError(deal_id)
        return self.repository.list_decisions(deal_id, newest_first=True)

    def get_decision(self, decision_id: str) -> DecisionResponse:
        decision = self.repository.get_decision(decision_id)
        if decision is None:
            raise DecisionNotFoundError(decision_id)
        return DecisionResponse(decision=decision)

    def get_decision_diff(self, decision_id: str) -> DecisionDiffResponse:
        if self.repository.get_decision(decision_id) is None:
            raise DecisionNotFoundError(decision_id)
        diff = self.repository.get_decision_diff(decision_id)
        if diff is None:
            raise DiffNotFoundError(decision_id)
        return DecisionDiffResponse(diff=diff)

    def get_feedback(self, decision_id: str) -> list[DecisionFeedback]:
        if self.repository.get_decision(decision_id) is None:
            raise DecisionNotFoundError(decision_id)
        return self.repository.list_feedback(decision_id)

    def get_preferences(
        self,
        *,
        deal_id: str | None = None,
        creator_id: str | None = None,
        brand_id: str | None = None,
    ) -> PreferenceResponse:
        if deal_id is not None and self.repository.get_deal(deal_id) is None:
            raise DealNotFoundError(deal_id)
        engine = self.engine_runtime.engine
        effective = getattr(engine, "effective_preferences", None)
        if callable(effective):
            snapshot = self._run_engine(
                lambda: effective(deal_id=deal_id, creator_id=creator_id, brand_id=brand_id)
            )
            return PreferenceResponse(snapshot=snapshot)
        snapshot = self.repository.latest_preference_snapshot()
        if snapshot is None:
            raise PreferencesNotFoundError()
        return PreferenceResponse(snapshot=snapshot)

    def list_policies(self) -> PolicyListResponse:
        return PolicyListResponse(policies=self.repository.list_policies())

    def update_policy(self, request: PolicyUpdateRequest) -> PolicyListResponse:
        # W8: only policies the engine can actually enforce are stored, and a hard
        # constraint can never be disabled, downgraded or loosened through the API.
        from app.integration.policies import PolicyValidationError, validate_policy

        try:
            validate_policy(request.policy)
        except PolicyValidationError as exc:
            raise PolicyRejectedError(exc.message, code=exc.code, details=exc.details) from exc
        with self.engine_runtime.mutation_lock:
            self.repository.upsert_policy(request.policy)
            return self.list_policies()

    def effective_policies(self, deal_id: str | None = None) -> dict[str, JsonValue]:
        """What the running engine enforces (W8). Read-only; never changes a policy."""
        from app.integration.policies import BASE_POLICY_VERSION, catalog, resolve

        if deal_id is not None and self.repository.get_deal(deal_id) is None:
            raise DealNotFoundError(deal_id)
        engine = self.engine_runtime.engine
        enforces = engine is not None and hasattr(engine, "effective_policies")
        if enforces:
            effective = engine.effective_policies(deal_id)  # type: ignore[union-attr]
        else:
            effective = resolve(self.repository.list_policies(), deal_id=deal_id)
        return {
            "deal_id": deal_id,
            "engine": self.engine_runtime.name,
            "enforced_by_engine": enforces,
            "policy_version": effective.version if enforces else BASE_POLICY_VERSION,
            "catalog": catalog(),
            "effective": [policy.model_dump(mode="json") for policy in effective.policies],
            "statuses": [
                {
                    "policy_id": status.policy_id,
                    "rule_key": status.rule_key,
                    "status": status.status,
                    "note": status.note,
                }
                for status in effective.statuses
            ],
        }

    def _current_policy_version(self, deal_id: str) -> str | None:
        engine = self.engine_runtime.engine
        if engine is None or not hasattr(engine, "policy_version_for"):
            return None
        try:
            return engine.policy_version_for(deal_id)  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001 - staleness must never break a read
            return None

    def _policies_changed(self, decision: Decision) -> bool:
        current = self._current_policy_version(decision.deal_id)
        return current is not None and current != decision.policy_version

    def eval_summary(self) -> tuple[EvalSummaryResponse, dict[str, str]]:
        report = self.repository.latest_eval_report()
        return (
            EvalSummaryResponse(report=report),
            {"X-ADI-Eval-Source": "internal" if report else "unavailable"},
        )

    def list_queue(
        self,
        *,
        view: str = "attention",
        stage: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[OperationsQueueResponse, dict[str, str]]:
        if view not in {"attention", "all"}:
            raise InvalidRequestError("view must be 'attention' or 'all'.")
        if limit < 1 or limit > 200:
            raise InvalidRequestError("limit must be between 1 and 200.")
        if offset < 0:
            raise InvalidRequestError("offset must be non-negative.")
        deals = self.repository.list_deals(stage=stage, status=status, exclude_archived=True)
        summaries = [self._summary(deal) for deal in deals]
        if view == "attention":
            summaries = [summary for summary in summaries if self._needs_attention(summary)]
        summaries.sort(key=lambda item: (-item.urgency, -(item.value_cents or 0), item.id))
        total = len(summaries)
        page = summaries[offset : offset + limit]
        return (
            OperationsQueueResponse(deals=page, generated_at=self._now()),
            {"X-Total-Count": str(total)},
        )

    @staticmethod
    def _needs_attention(summary: DealSummary) -> bool:
        if summary.status.value in {"stalled", "at_risk"}:
            return True
        if summary.changed_since_review:
            return True
        if summary.primary_blocker is not None:
            return True
        return summary.next_action is None

    def _summary(self, deal: Deal) -> DealSummary:
        parties = self.repository.get_deal_with_parties(deal.id)
        if parties is None:
            raise DealNotFoundError(deal.id)
        _deal, creator, brand = parties
        revision = self.repository.latest_state_revision(deal.id)
        state = revision.state if revision else None
        decision = self.repository.latest_decision(deal.id)
        facts_changed = bool(
            decision is not None
            and state is not None
            and decision.state_hash
            and state.state_hash
            and decision.state_hash != state.state_hash
        )
        policies_changed = decision is not None and self._policies_changed(decision)
        stale = facts_changed or policies_changed
        primary = decision.diagnosis.primary_code if decision else None
        next_action = None
        if decision and decision.ranking.recommended_candidate_id:
            candidate = next(
                (
                    item
                    for item in decision.candidates
                    if item.id == decision.ranking.recommended_candidate_id
                ),
                None,
            )
            next_action = candidate.type if candidate else None
        due_dates = []
        if state is not None:
            due_dates.extend(
                dependency.due_at
                for dependency in state.dependencies
                if dependency.due_at is not None
            )
            due_dates.extend(
                commitment.due_at
                for commitment in state.commitments
                if commitment.due_at is not None
            )
        next_due_at = min(due_dates) if due_dates else None

        if decision is None:
            attention_reason = "No decision yet - analyze this deal"
        elif facts_changed:
            attention_reason = "New evidence arrived after the last decision"
        elif policies_changed:
            attention_reason = "Policies changed after the last decision"
        elif decision.diagnosis.status.value == "insufficient_evidence":
            attention_reason = "Needs more evidence before acting"
        elif decision.diagnosis.status.value == "no_active_blocker":
            attention_reason = "Healthy wait - no active blocker"
        elif primary is not None:
            attention_reason = primary.value.replace("_", " ").capitalize()
        else:
            attention_reason = "Review the recommended action"

        urgency = 0.35
        if deal.status.value == "stalled":
            urgency += 0.25
        elif deal.status.value == "at_risk":
            urgency += 0.3
        if stale:
            urgency += 0.15
        if decision is None:
            urgency += 0.1
        if primary is not None:
            urgency += 0.05
        urgency = round(min(1.0, urgency), 2)
        confidence = decision.confidence if decision else (state.confidence if state else 0.0)
        return DealSummary(
            id=deal.id,
            creator_name=creator.name,
            brand_name=brand.name,
            stage=deal.stage,
            status=deal.status,
            value_cents=deal.value_cents,
            attention_reason=attention_reason,
            primary_blocker=primary,
            next_action=next_action,
            next_due_at=next_due_at,
            changed_since_review=stale,
            urgency=urgency,
            confidence=confidence,
        )

    # ------------------------------------------------------------------
    # mutations
    # ------------------------------------------------------------------

    def create_event(
        self,
        deal_id: str,
        request: CreateEventRequest,
        *,
        idempotency_key: str | None = None,
    ) -> tuple[CreateEventResponse, dict[str, str]]:
        with self.engine_runtime.mutation_lock:
            if self.repository.get_deal(deal_id) is None:
                raise DealNotFoundError(deal_id)
            request_hash = canonical_sha256(
                {"deal_id": deal_id, "request": request.model_dump(mode="json")}
            )
            scope = "event"
            key = idempotency_key or f"auto:{request_hash}"
            record = self.repository.get_idempotency(scope, key)
            headers: dict[str, str] = {}
            if record is not None:
                if record.request_hash != request_hash:
                    raise IdempotencyConflictError(
                        "This idempotency key was already used with a different payload.",
                        details={"scope": scope},
                    )
                if record.response is not None:
                    headers["X-ADI-Replayed"] = "true"
                    return CreateEventResponse.model_validate(record.response), headers
            event = (
                self.repository.get_event(record.resource_id)
                if record is not None and record.resource_id
                else None
            )
            if event is None:
                event = Event(
                    id=f"evt_{uuid.uuid4().hex}",
                    deal_id=deal_id,
                    occurred_at=request.occurred_at,
                    kind=request.kind,
                    source=request.source,
                    actor=request.actor,
                    raw_text=request.raw_text,
                    metadata=request.metadata,
                )
                try:
                    with self.repository.transaction():
                        self.repository.insert_event(event)
                        self.repository.touch_deal(deal_id, event.occurred_at)
                        claimed = self.repository.begin_idempotency(
                            scope=scope,
                            key=key,
                            request_hash=request_hash,
                            resource_id=event.id,
                        )
                        if not claimed:
                            raise IdempotencyConflictError(
                                "A concurrent request is already processing this key; retry.",
                                details={"scope": scope},
                            )
                except DuplicateError as exc:
                    raise UnsupportedStateError(f"Event conflict: {exc}") from exc

            if not self.settings.reanalyze_on_event:
                # W8: without a fresh state revision the latest decision would still match
                # the stored (pre-event) state and be reported as current. Record the
                # reconstructed state, without re-deciding, so staleness is visible, and
                # complete the idempotency record atomically so retries do not duplicate work.
                engine = self.engine_runtime.engine
                if engine is not None:
                    fresh = self._run_engine(lambda: engine.reconstruct_state(deal_id))
                    self._validate_state(fresh, deal_id)
                    response = CreateEventResponse(event=event, state=fresh, diff=None)
                    with self.repository.transaction():
                        self.repository.insert_state_revision(
                            deal_id=deal_id,
                            state=fresh,
                            trigger="event_unanalyzed",
                            event_id=event.id,
                        )
                        self.repository.sync_state_projection(fresh)
                        self.repository.complete_idempotency(
                            scope, key, response.model_dump(mode="json")
                        )
                else:
                    state = self._state_for_deal(deal_id)
                    if state is None:
                        raise EngineUnavailableError(
                            "The event was stored, but no state exists and the engine is unavailable.",
                            details={"event_id": event.id, "event_persisted": True},
                        )
                    response = CreateEventResponse(event=event, state=state, diff=None)
                    with self.repository.transaction():
                        self.repository.complete_idempotency(
                            scope, key, response.model_dump(mode="json")
                        )
                headers["X-ADI-Reanalysis"] = "disabled"
                return response, headers

            try:
                response = self._analyze_event(deal_id, event, scope, key)
            except WorkflowError as exc:
                exc.details.setdefault("event_id", event.id)
                exc.details.setdefault("event_persisted", True)
                raise
            headers["X-ADI-Reanalysis"] = "complete"
            return response, headers

    def _analyze_event(
        self, deal_id: str, event: Event, scope: str, key: str
    ) -> CreateEventResponse:
        engine = self._require_engine()
        previous = self.repository.latest_decision(deal_id)
        previous_revision = self.repository.latest_state_revision(deal_id)
        state = self._run_engine(lambda: engine.reconstruct_state(deal_id))
        self._validate_state(state, deal_id)
        decision = self._run_engine(
            lambda: engine.decide(
                deal_id,
                DecisionOptions(
                    use_llm=self.settings.model_assisted_enabled
                    and not self.provider_runtime.mock_mode
                ),
            )
        )
        self._check_decision(decision, state, deal_id)
        diff = (
            self._build_diff(
                previous, decision, previous_revision.state if previous_revision else None, state
            )
            if previous is not None
            else None
        )
        response = CreateEventResponse(event=event, state=state, diff=diff)
        with self.repository.transaction():
            revision_id = self.repository.insert_state_revision(
                deal_id=deal_id, state=state, trigger="event", event_id=event.id
            )
            self.repository.sync_state_projection(state)
            self.repository.insert_decision(decision)
            self.repository.supersede_proposed_decisions(deal_id, exclude_decision_id=decision.id)
            self.repository.attach_decision_to_revision(revision_id, decision.id)
            if diff is not None:
                self.repository.insert_decision_diff(diff)
            self.repository.complete_idempotency(scope, key, response.model_dump(mode="json"))
        return response

    def create_decision(
        self,
        deal_id: str,
        request: CreateDecisionRequest,
        *,
        idempotency_key: str | None = None,
    ) -> tuple[DecisionResponse, dict[str, str]]:
        with self.engine_runtime.mutation_lock:
            if self.repository.get_deal(deal_id) is None:
                raise DealNotFoundError(deal_id)
            request_hash = canonical_sha256(
                {"deal_id": deal_id, "request": request.model_dump(mode="json")}
            )
            scope = "decision"
            key = idempotency_key
            headers: dict[str, str] = {}
            if key is not None:
                record = self.repository.get_idempotency(scope, key)
                if record is not None:
                    if record.request_hash != request_hash:
                        raise IdempotencyConflictError(
                            "This idempotency key was already used with a different payload.",
                            details={"scope": scope},
                        )
                    if record.response is not None:
                        headers["X-ADI-Replayed"] = "true"
                        return DecisionResponse.model_validate(record.response), headers

            engine = self._require_engine()
            state = self._run_engine(lambda: engine.reconstruct_state(deal_id))
            self._validate_state(state, deal_id)
            decision = self._run_engine(
                lambda: engine.decide(
                    deal_id,
                    DecisionOptions(
                        # W8: a request cannot opt into a model in a mode that forbids it.
                        use_llm=self.settings.model_assisted_enabled and request.use_llm,
                        weights_override=request.weights_override,
                    ),
                )
            )
            self._check_decision(decision, state, deal_id)
            previous = self.repository.latest_decision(deal_id)
            previous_revision = self.repository.latest_state_revision(deal_id)
            diff = (
                self._build_diff(
                    previous,
                    decision,
                    previous_revision.state if previous_revision else None,
                    state,
                )
                if previous is not None
                else None
            )
            response = DecisionResponse(decision=decision)
            with self.repository.transaction():
                if key is not None:
                    claimed = self.repository.begin_idempotency(
                        scope=scope, key=key, request_hash=request_hash, resource_id=decision.id
                    )
                    if not claimed:
                        raise IdempotencyConflictError(
                            "A concurrent request is already processing this key; retry.",
                            details={"scope": scope},
                        )
                revision_id = self.repository.insert_state_revision(
                    deal_id=deal_id, state=state, trigger="decision"
                )
                self.repository.sync_state_projection(state)
                self.repository.insert_decision(decision)
                self.repository.supersede_proposed_decisions(
                    deal_id, exclude_decision_id=decision.id
                )
                self.repository.attach_decision_to_revision(revision_id, decision.id)
                if diff is not None:
                    self.repository.insert_decision_diff(diff)
                if key is not None:
                    self.repository.complete_idempotency(
                        scope, key, response.model_dump(mode="json")
                    )
            headers["X-ADI-Engine-Mode"] = decision.engine_mode.value
            return response, headers

    def submit_feedback(
        self,
        decision_id: str,
        request: FeedbackRequest,
        *,
        idempotency_key: str | None = None,
    ) -> tuple[FeedbackResponse, dict[str, str]]:
        engine = self._require_engine()
        with ExitStack() as locks:
            locks.enter_context(self.engine_runtime.mutation_lock)
            pref_lock = getattr(engine, "preference_lock", None)
            if pref_lock is not None:
                locks.enter_context(pref_lock)

            decision = self.repository.get_decision(decision_id)
            if decision is None:
                raise DecisionNotFoundError(decision_id)

            request_hash = canonical_sha256(
                {"decision_id": decision_id, "request": request.model_dump(mode="json")}
            )
            scope = "feedback"
            key = idempotency_key or f"auto:{request_hash}"
            record = self.repository.get_idempotency(scope, key)
            headers: dict[str, str] = {}
            if record is not None:
                if record.request_hash != request_hash:
                    raise IdempotencyConflictError(
                        "This idempotency key was already used with a different payload.",
                        details={"scope": scope},
                    )
                if record.response is not None:
                    headers["X-ADI-Replayed"] = "true"
                    return FeedbackResponse.model_validate(record.response), headers

            if decision.status is not DecisionStatus.PROPOSED:
                raise DecisionAlreadyFinalizedError(
                    f"Decision {decision_id!r} is already marked {decision.status.value!r} and "
                    "cannot be disposed of again.",
                    details={"decision_id": decision_id, "status": decision.status.value},
                )

            if request.verdict is FeedbackVerdict.APPROVE and request.edited_action is not None:
                raise InvalidRequestError(
                    "Approval cannot include an edited_action; use verdict='edit' to modify an action.",
                    status_code=422,
                    details={"decision_id": decision_id},
                )
            if request.verdict is FeedbackVerdict.EDIT and request.edited_action is None:
                raise InvalidRequestError(
                    "An edit verdict requires an edited_action payload.",
                    status_code=422,
                    details={"decision_id": decision_id},
                )

            deal = self.repository.get_deal(decision.deal_id)
            if deal is None:
                raise DealNotFoundError(decision.deal_id)

            feedback_context = self._build_feedback_context(decision, deal, request)

            normalized_candidate: ActionCandidate | None = None
            current_state: DealState | None = None
            if request.verdict in {FeedbackVerdict.APPROVE, FeedbackVerdict.EDIT}:
                current_state = self._ensure_decision_not_stale(decision, engine)
                normalized_candidate = self._revalidate_disposition_candidate(
                    decision=decision,
                    request=request,
                    current_state=current_state,
                    engine=engine,
                )

            feedback = DecisionFeedback(
                id=f"fb_{uuid.uuid4().hex[:12]}",
                decision_id=decision_id,
                verdict=request.verdict,
                reason_code=request.reason_code,
                note=request.note,
                edited_action=(
                    normalized_candidate
                    if request.verdict is FeedbackVerdict.EDIT
                    else request.edited_action
                ),
                created_at=self._now(),
                context=feedback_context,
            )

            if request.verdict is FeedbackVerdict.APPROVE:
                snapshot = self._current_preference_snapshot(engine, decision.deal_id)
                response = FeedbackResponse(
                    feedback=feedback,
                    preferences=snapshot,
                    next_decision=None,
                    diff=None,
                )
                with self.repository.transaction():
                    claimed = self.repository.begin_idempotency(
                        scope=scope, key=key, request_hash=request_hash, resource_id=feedback.id
                    )
                    if not claimed:
                        raise IdempotencyConflictError(
                            "A concurrent request is already processing this key; retry.",
                            details={"scope": scope},
                        )
                    self.repository.insert_feedback(feedback)
                    self.repository.update_decision_status(decision.id, DecisionStatus.APPROVED)
                    self._record_simulated_disposition(
                        decision, request, feedback, resolved_candidate=normalized_candidate
                    )
                    self.repository.complete_idempotency(
                        scope, key, response.model_dump(mode="json")
                    )
                headers["X-ADI-Engine-Mode"] = decision.engine_mode.value
                headers["X-ADI-Change-Kind"] = "noop"
                headers["X-ADI-Decision-Status"] = DecisionStatus.APPROVED.value
                return response, headers

            previous_revision = (
                self.repository.find_state_revision_by_hash(decision.deal_id, decision.state_hash)
                if decision.state_hash
                else self.repository.latest_state_revision(decision.deal_id)
            )
            capture_state = getattr(engine, "capture_preference_state", None)
            restore_state = getattr(engine, "restore_preference_state", None)
            saved_engine_state = capture_state() if callable(capture_state) else None

            try:
                if getattr(engine, "provides_feedback_cycle", False):
                    cycle = self._run_engine(
                        lambda: engine.record_feedback_cycle(decision_id, feedback)
                    )
                    snapshot = cycle.snapshot
                    applied = bool(cycle.applied)
                    if current_state is not None:
                        state = current_state
                    elif previous_revision is not None:
                        state = previous_revision.state
                    else:
                        state = self._run_engine(lambda: engine.reconstruct_state(decision.deal_id))
                    self._validate_state(state, decision.deal_id)
                    if request.verdict is FeedbackVerdict.EDIT and not applied:
                        next_decision = None
                        diff = None
                        if saved_engine_state is not None and callable(restore_state):
                            restore_state(saved_engine_state)
                    else:
                        next_decision = cycle.decision_after
                        self._check_decision(next_decision, state, decision.deal_id)
                        diff = cycle.diff
                else:
                    snapshot = self._run_engine(
                        lambda: engine.record_feedback(decision_id, feedback)
                    )
                    applied = bool(snapshot.updates)
                    state = current_state or self._run_engine(
                        lambda: engine.reconstruct_state(decision.deal_id)
                    )
                    self._validate_state(state, decision.deal_id)
                    if request.verdict is FeedbackVerdict.EDIT and not applied:
                        next_decision = None
                        diff = None
                    else:
                        next_decision = self._run_engine(
                            lambda: engine.decide(
                                decision.deal_id,
                                DecisionOptions(use_llm=False, weights_override=snapshot.weights),
                            )
                        )
                        self._check_decision(next_decision, state, decision.deal_id)
                        next_decision = next_decision.model_copy(
                            update={
                                "weights_version": snapshot.version,
                                "ranking": next_decision.ranking.model_copy(
                                    update={"weights_version": snapshot.version}
                                ),
                            }
                        )
                        diff = self._build_diff(
                            decision,
                            next_decision,
                            previous_revision.state if previous_revision else None,
                            state,
                        )

                target_status = (
                    DecisionStatus.EDITED
                    if request.verdict is FeedbackVerdict.EDIT
                    else DecisionStatus.REJECTED
                )
                response = FeedbackResponse(
                    feedback=feedback,
                    preferences=snapshot,
                    next_decision=next_decision,
                    diff=diff,
                )
                with self.repository.transaction():
                    claimed = self.repository.begin_idempotency(
                        scope=scope, key=key, request_hash=request_hash, resource_id=feedback.id
                    )
                    if not claimed:
                        raise IdempotencyConflictError(
                            "A concurrent request is already processing this key; retry.",
                            details={"scope": scope},
                        )
                    self.repository.insert_feedback(feedback)
                    if request.verdict is FeedbackVerdict.REJECT or applied:
                        self.repository.insert_preference_snapshot(snapshot)
                        for update in snapshot.updates:
                            self.repository.upsert_preference(
                                scope=update.scope.value,
                                scope_id=update.scope_id,
                                key=update.key,
                                value=update.after,
                                source="learned",
                                confidence=0.6,
                                updated_at=snapshot.updated_at,
                            )
                    self.repository.update_decision_status(decision.id, target_status)
                    if next_decision is not None and diff is not None:
                        revision_id = self.repository.insert_state_revision(
                            deal_id=decision.deal_id, state=state, trigger="feedback"
                        )
                        self.repository.sync_state_projection(state)
                        self.repository.insert_decision(next_decision)
                        self.repository.attach_decision_to_revision(revision_id, next_decision.id)
                        self.repository.insert_decision_diff(diff)
                    self._record_simulated_disposition(
                        decision, request, feedback, resolved_candidate=normalized_candidate
                    )
                    self.repository.complete_idempotency(
                        scope, key, response.model_dump(mode="json")
                    )
            except BaseException:
                if saved_engine_state is not None and callable(restore_state):
                    restore_state(saved_engine_state)
                raise

            headers["X-ADI-Engine-Mode"] = (
                next_decision.engine_mode.value
                if next_decision is not None
                else decision.engine_mode.value
            )
            headers["X-ADI-Change-Kind"] = (
                diff.change_kind.value if diff is not None and diff.change_kind else "noop"
            )
            headers["X-ADI-Decision-Status"] = target_status.value
            return response, headers

    def _build_feedback_context(
        self, decision: Decision, deal: Deal, request: FeedbackRequest
    ) -> dict[str, JsonValue]:
        candidate_id = (
            request.edited_action.id
            if request.edited_action is not None
            else decision.ranking.recommended_candidate_id
        )
        context: dict[str, JsonValue] = {}
        if candidate_id:
            context["candidate_id"] = candidate_id
        if request.creator_consent_confirmed:
            context["creator_consent_confirmed"] = True

        if request.scope is None and request.scope_id is not None:
            raise InvalidPreferenceScopeError(
                "'scope' is required when 'scope_id' is provided.",
                details={"scope_id": request.scope_id},
            )
        if request.scope is not None:
            resolved_scope_id = self._resolve_scope_id(deal, request.scope, request.scope_id)
            context["scope"] = request.scope.value
            if resolved_scope_id is not None:
                context["scope_id"] = resolved_scope_id

        if request.preference_direction is not None:
            direction = request.preference_direction
            if direction.prefer is not None and direction.over is not None:
                context["prefer"] = direction.prefer
                context["over"] = direction.over
            if direction.weight_deltas is not None:
                context["weight_deltas"] = dict(direction.weight_deltas)
            if direction.step is not None:
                context["step"] = direction.step

        if request.valid_to is not None:
            context["valid_to"] = request.valid_to.isoformat()

        return context

    @staticmethod
    def _resolve_scope_id(
        deal: Deal, scope: PreferenceScope, requested_scope_id: str | None
    ) -> str | None:
        if scope is PreferenceScope.CREATOR:
            if requested_scope_id is not None and requested_scope_id != deal.creator_id:
                raise InvalidPreferenceScopeError(
                    "Creator scope_id must match this deal's creator.",
                    details={"expected": deal.creator_id, "actual": requested_scope_id},
                )
            return deal.creator_id
        if scope is PreferenceScope.BRAND:
            if requested_scope_id is not None and requested_scope_id != deal.brand_id:
                raise InvalidPreferenceScopeError(
                    "Brand scope_id must match this deal's brand.",
                    details={"expected": deal.brand_id, "actual": requested_scope_id},
                )
            return deal.brand_id
        if scope is PreferenceScope.DEAL:
            if requested_scope_id is not None and requested_scope_id != deal.id:
                raise InvalidPreferenceScopeError(
                    "Deal scope_id must match this decision's deal.",
                    details={"expected": deal.id, "actual": requested_scope_id},
                )
            return deal.id
        return requested_scope_id

    def _ensure_decision_not_stale(
        self, decision: Decision, engine: DealIntelligenceEngine
    ) -> DealState:
        latest = self.repository.latest_decision(decision.deal_id)
        if latest is not None and latest.id != decision.id:
            raise DecisionStaleError(
                "A newer decision exists for this deal; re-review the latest decision before acting.",
                details={
                    "decision_id": decision.id,
                    "latest_decision_id": latest.id,
                    "reason": "superseded_by_newer_decision",
                },
            )
        if self._policies_changed(decision):
            raise DecisionStaleError(
                "Active policies changed after this decision was created; re-analyze before acting.",
                details={
                    "decision_id": decision.id,
                    "decision_policy_version": decision.policy_version,
                    "current_policy_version": self._current_policy_version(decision.deal_id),
                    "reason": "policy_changed",
                },
            )
        current_state = self._run_engine(lambda: engine.reconstruct_state(decision.deal_id))
        self._validate_state(current_state, decision.deal_id)
        current_hash = resolved_state_hash(current_state)
        latest_revision = self.repository.latest_state_revision(decision.deal_id)
        if decision.state_hash is not None and (
            current_hash != decision.state_hash
            or (latest_revision is not None and latest_revision.state_hash != decision.state_hash)
        ):
            raise DecisionStaleError(
                "Deal state changed after this decision was created; re-analyze before acting.",
                details={
                    "decision_id": decision.id,
                    "decision_state_hash": decision.state_hash,
                    "current_state_hash": (
                        latest_revision.state_hash
                        if latest_revision is not None
                        and latest_revision.state_hash != decision.state_hash
                        else current_hash
                    ),
                    "reason": "state_changed",
                },
            )
        return current_state

    @staticmethod
    def _minimum_approval_tier(
        candidate: ActionCandidate, original: ActionCandidate | None
    ) -> ApprovalTier:
        if candidate.type in _COMMERCIAL_ACTION_TYPES:
            required = ApprovalTier.TIER_C_COMMERCIAL_LEGAL
        elif candidate.type in _EXTERNAL_INFO_ACTION_TYPES:
            required = ApprovalTier.TIER_B_EXTERNAL_INFO
        else:
            required = ApprovalTier.TIER_A_INTERNAL
        if (
            original is not None
            and original.approval_tier is not None
            and _TIER_RANK[original.approval_tier] > _TIER_RANK[required]
        ):
            required = original.approval_tier
        return required

    @staticmethod
    def _recompute_requires_creator_consent(
        candidate: ActionCandidate,
        original: ActionCandidate | None,
        checks: list[ConstraintCheck],
    ) -> bool:
        if candidate.type in {ActionType.ACCEPT_TERMS, ActionType.DECLINE_POLITELY}:
            return True
        if candidate.requires_creator_consent:
            return True
        if original is not None and original.requires_creator_consent:
            return True
        params = candidate.params
        exclusivity = params.get("exclusivity_days")
        if (
            isinstance(exclusivity, (int, float))
            and not isinstance(exclusivity, bool)
            and exclusivity > 0
        ):
            return True
        if any(bool(params.get(key)) for key in _RIGHTS_COMMITMENT_PARAM_KEYS):
            return True
        return any(
            check.policy_id in {"policy_creator_consent_required", "policy_creator_consent"}
            and not check.passed
            for check in checks
        )

    def _revalidate_disposition_candidate(
        self,
        *,
        decision: Decision,
        request: FeedbackRequest,
        current_state: DealState,
        engine: DealIntelligenceEngine,
    ) -> ActionCandidate:
        if request.verdict is FeedbackVerdict.EDIT:
            assert request.edited_action is not None
            candidate = request.edited_action
            original = next((item for item in decision.candidates if item.id == candidate.id), None)
        else:
            recommended_id = decision.ranking.recommended_candidate_id
            candidate = (
                next((item for item in decision.candidates if item.id == recommended_id), None)
                if recommended_id
                else None
            )
            if candidate is None:
                raise UnsupportedStateError(
                    "This decision has no admissible recommended action to approve.",
                    details={"decision_id": decision.id},
                )
            original = candidate

        required_tier = self._minimum_approval_tier(candidate, original)
        is_external = candidate.type not in _INTERNAL_ACTION_TYPES
        if is_external and candidate.approval_tier is None:
            raise ActionPolicyViolationError(
                "External action has no approval tier and cannot be approved or persisted.",
                details={
                    "decision_id": decision.id,
                    "candidate_id": candidate.id,
                    "violations": [
                        {
                            "policy_id": "policy_no_external_send_unapproved",
                            "reason": "External action has no approval tier; client cannot bypass approval governance.",
                            "severity": ConstraintSeverity.BLOCK.value,
                        }
                    ],
                },
            )
        if (
            candidate.approval_tier is not None
            and _TIER_RANK[candidate.approval_tier] < _TIER_RANK[required_tier]
        ):
            raise ActionPolicyViolationError(
                "Client-supplied approval_tier cannot downgrade server-required approval governance.",
                details={
                    "decision_id": decision.id,
                    "candidate_id": candidate.id,
                    "required_approval_tier": required_tier.value,
                    "supplied_approval_tier": candidate.approval_tier.value,
                    "violations": [
                        {
                            "policy_id": "policy_no_external_send_unapproved",
                            "reason": (
                                f"Action requires {required_tier.value} approval, not "
                                f"{candidate.approval_tier.value}."
                            ),
                            "severity": ConstraintSeverity.BLOCK.value,
                        }
                    ],
                },
            )

        effective_tier = (
            candidate.approval_tier
            if candidate.approval_tier is not None
            and _TIER_RANK[candidate.approval_tier] >= _TIER_RANK[required_tier]
            else required_tier
        )
        initial_consent = self._recompute_requires_creator_consent(candidate, original, [])
        candidate_for_checks = candidate.model_copy(
            update={
                "approval_tier": effective_tier,
                "requires_creator_consent": initial_consent,
            }
        )

        # Ensure fresh diagnosis is computed against authoritative current state before validation.
        self._run_engine(lambda: engine.diagnose(current_state))
        checks = self._run_engine(
            lambda: engine.validate_candidates(current_state, [candidate_for_checks])
        )
        blocked = [
            check
            for check in checks
            if not check.passed and check.severity is ConstraintSeverity.BLOCK
        ]
        if blocked:
            raise ActionPolicyViolationError(
                "The action violates one or more hard policies and cannot be approved or persisted.",
                details={
                    "decision_id": decision.id,
                    "candidate_id": candidate.id,
                    "verdict": request.verdict.value,
                    "violations": [
                        {
                            "policy_id": check.policy_id,
                            "reason": check.reason,
                            "severity": check.severity.value,
                        }
                        for check in blocked
                    ],
                },
            )

        requires_consent = self._recompute_requires_creator_consent(
            candidate_for_checks, original, checks
        )
        consent_verified_in_state = any(
            check.policy_id == "policy_creator_consent_required"
            and check.passed
            and check.reason == _CONSENT_VERIFIED_REASON
            for check in checks
        )
        if requires_consent and not consent_verified_in_state and not request.creator_consent_confirmed:
            raise CreatorConsentRequiredError(
                "Creator consent is required before approving or persisting this action; confirm "
                "creator consent explicitly via creator_consent_confirmed=true.",
                details={
                    "decision_id": decision.id,
                    "candidate_id": candidate.id,
                    "approval_tier": effective_tier.value,
                    "requires_creator_consent": True,
                },
            )

        return candidate_for_checks.model_copy(
            update={"requires_creator_consent": requires_consent}
        )

    def _current_preference_snapshot(
        self, engine: DealIntelligenceEngine, deal_id: str
    ) -> PreferenceSnapshot:
        effective = getattr(engine, "effective_preferences", None)
        if callable(effective):
            return self._run_engine(lambda: effective(deal_id=deal_id))
        snapshot = self.repository.latest_preference_snapshot()
        if snapshot is not None:
            return snapshot
        from app.services.double_engine import DEFAULT_WEIGHTS

        return PreferenceSnapshot(
            version="weights_v1",
            weights=DEFAULT_WEIGHTS,
            updates=[],
            updated_at=self._now(),
        )

    def _record_simulated_disposition(
        self,
        decision: Decision,
        request: FeedbackRequest,
        feedback: DecisionFeedback,
        *,
        resolved_candidate: ActionCandidate | None = None,
    ) -> None:
        candidate: ActionCandidate | None = resolved_candidate or request.edited_action
        if candidate is None and decision.ranking.recommended_candidate_id:
            candidate = next(
                (
                    item
                    for item in decision.candidates
                    if item.id == decision.ranking.recommended_candidate_id
                ),
                None,
            )
        if candidate is None:
            return
        status = {
            FeedbackVerdict.APPROVE: "approved_simulated",
            FeedbackVerdict.REJECT: "rejected",
            FeedbackVerdict.EDIT: "edited_simulated",
        }[request.verdict]
        now = self._now()
        params: dict[str, JsonValue] = dict(candidate.params)
        params["feedback_id"] = feedback.id
        params["simulated"] = True
        params["execution"] = "simulated_proposal_only"
        params["executed"] = False
        if request.creator_consent_confirmed:
            params["creator_consent_confirmed"] = True
        self.repository.insert_action(
            action_id=f"act_{uuid.uuid4().hex[:12]}",
            deal_id=decision.deal_id,
            decision_id=decision.id,
            action_type=candidate.type.value,
            params=params,
            status=status,
            created_at=now,
            approved_at=now if request.verdict is FeedbackVerdict.APPROVE else None,
        )

    # ------------------------------------------------------------------
    # meta
    # ------------------------------------------------------------------

    def meta(self) -> dict[str, JsonValue]:
        from app.config import API_VERSION, PRODUCT_NAME, PRODUCT_SHORT_NAME, PRODUCT_TAGLINE
        from app.domain.base import SCHEMA_VERSION

        engine = self.engine_runtime
        provider = self.provider_runtime
        return {
            "product": {
                "name": PRODUCT_NAME,
                "short_name": PRODUCT_SHORT_NAME,
                "tagline": PRODUCT_TAGLINE,
            },
            "api_version": API_VERSION,
            "schema_version": SCHEMA_VERSION,
            "environment": self.settings.environment,
            "engine": {
                "name": engine.name,
                "available": engine.available,
                "mock_mode": engine.mock_mode,
                "degraded_reasons": list(engine.degraded_reasons),
            },
            "provider": {
                "name": provider.client.provider,
                "requested": provider.requested,
                "mock_mode": provider.mock_mode,
                "available": provider.client.available,
            },
            "capabilities": {
                "deal_history": True,
                "decision_history": True,
                "decision_diff": True,
                "state_revisions": True,
                "feedback_adaptation": True,
                "evaluation_summary": True,
                "approval_simulation": True,
                "real_outbound_actions": False,
                "authentication": False,
            },
            "simulation": {
                "outbound_actions": "simulated_only",
                "auth_model": "none - local single-user demonstration",
            },
        }
