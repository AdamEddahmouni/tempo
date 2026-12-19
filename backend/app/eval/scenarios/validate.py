"""Automated validation, diversity, leakage, privacy, and manifest-integrity checks."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from pydantic import ValidationError

from app.domain.context import Claim, DealBundle
from app.domain.eval import DatasetManifest, ScenarioSpec, Split
from app.domain.intelligence import (
    ActionType,
    ApprovalTier,
    BlockerCode,
    CausalRole,
    DecisionFeedback,
    DiagnosisStatus,
)
from app.eval.scenarios.entities import (
    CASE_SENSITIVE_BRAND_PATTERN,
    EMAIL_PATTERN,
    ENTITY_REAL_BRAND_PATTERN,
    PII_PATTERNS,
    REAL_BRAND_PATTERN,
    fmt_usd,
)
from app.eval.scenarios.types import (
    AdaptationKind,
    ContractStatus,
    GeneratedScenario,
)

# Max allowed per-event bounded weight update from W3 CONSTRAINT_AND_PREFERENCE_MODEL.md
MAX_WEIGHT_DELTA = 0.05
# Token-overlap threshold for duplicate/near-duplicate flagging outside minimal pairs
MAX_NEAR_DUPLICATE_JACCARD = 0.85


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict[str, object] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors


def canonical_json_bytes(obj: object) -> bytes:
    """Deterministic UTF-8 JSON encoding independent of dict insertion order."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def scenario_content_payload(scenarios: Iterable[GeneratedScenario]) -> list[dict[str, object]]:
    """Canonical content representation hashed into DatasetManifest.sha256."""
    items = sorted(scenarios, key=lambda s: s.meta.scenario_id)
    return [
        {
            "scenario_id": s.meta.scenario_id,
            "bundle": s.bundle.model_dump(mode="json"),
            "spec": s.spec.model_dump(mode="json") if s.spec is not None else None,
            "pending_spec": (
                s.pending_spec.model_dump(mode="json") if s.pending_spec is not None else None
            ),
            "meta": s.meta.model_dump(mode="json"),
        }
        for s in items
    ]


def compute_dataset_sha256(scenarios: Iterable[GeneratedScenario]) -> str:
    return hashlib.sha256(canonical_json_bytes(scenario_content_payload(scenarios))).hexdigest()


def _tokenize(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9]+", text.lower()) if len(tok) > 2}


def _scan_text_privacy_and_brands(
    text: str,
    location: str,
    errors: list[str],
    is_entity_name: bool = False,
) -> None:
    pattern = ENTITY_REAL_BRAND_PATTERN if is_entity_name else REAL_BRAND_PATTERN
    for match in pattern.finditer(text):
        errors.append(f"{location}: prohibited real brand name {match.group(0)!r}")
    if not is_entity_name:
        for match in CASE_SENSITIVE_BRAND_PATTERN.finditer(text):
            errors.append(f"{location}: prohibited real brand name {match.group(0)!r}")
    for match in EMAIL_PATTERN.finditer(text):
        addr = match.group(0)
        if not addr.lower().endswith(".example"):
            errors.append(f"{location}: non-.example email address {addr!r}")
    for label, pii_pattern in PII_PATTERNS:
        for match in pii_pattern.finditer(text):
            errors.append(f"{location}: prohibited {label} pattern {match.group(0)!r}")


def validate_split_isolation(
    dev_template_families: Iterable[str],
    test_template_families: Iterable[str],
) -> list[str]:
    """Reusable firewall check W4 can call against its independent held-out set."""
    overlap = sorted(set(dev_template_families) & set(test_template_families))
    if overlap:
        return [f"split leakage: template_families overlap dev and test: {overlap}"]
    return []


def validate_group_isolation(
    showcase: list[GeneratedScenario],
    dev: list[GeneratedScenario],
) -> list[str]:
    """Verify showcase and dev remain cleanly distinguishable and entity-disjoint."""
    errors: list[str] = []
    if any(not s.meta.is_showcase for s in showcase):
        errors.append("showcase group contains scenario with is_showcase=False")
    if any(s.meta.is_showcase for s in dev):
        errors.append("dev group contains scenario with is_showcase=True")

    show_ids = {s.meta.scenario_id for s in showcase}
    dev_ids = {s.meta.scenario_id for s in dev}
    if show_ids & dev_ids:
        errors.append(f"scenario_id overlap between showcase and dev: {sorted(show_ids & dev_ids)}")

    show_deals = {s.meta.deal_id for s in showcase}
    dev_deals = {s.meta.deal_id for s in dev}
    if show_deals & dev_deals:
        errors.append(f"deal_id overlap between showcase and dev: {sorted(show_deals & dev_deals)}")

    show_fams = {s.meta.template_family for s in showcase}
    dev_fams = {s.meta.template_family for s in dev}
    if show_fams & dev_fams:
        errors.append(
            f"template_family overlap between showcase and dev: {sorted(show_fams & dev_fams)}"
        )

    show_creators = {s.bundle.creator.id for s in showcase}
    dev_creators = {s.bundle.creator.id for s in dev}
    if show_creators & dev_creators:
        errors.append(
            f"creator_id overlap between showcase and dev: {sorted(show_creators & dev_creators)}"
        )

    show_brands = {s.bundle.brand.id for s in showcase}
    dev_brands = {s.bundle.brand.id for s in dev}
    if show_brands & dev_brands:
        errors.append(f"brand_id overlap between showcase and dev: {sorted(show_brands & dev_brands)}")

    return errors


def validate_scenario(item: GeneratedScenario) -> list[str]:
    """Run all single-scenario structural, grounding, privacy, and semantic checks."""
    errors: list[str] = []
    sid = item.meta.scenario_id

    # 1. Schema round-trip verification (strict Pydantic extra="forbid" + exclude_unset)
    try:
        dumped_bundle = item.bundle.model_dump(mode="json")
        reparsed_bundle = DealBundle.model_validate(dumped_bundle)
        if reparsed_bundle != item.bundle:
            errors.append(f"{sid}: DealBundle round-trip did not preserve equality")
        unset_bundle = DealBundle.model_validate(item.bundle.model_dump(mode="json", exclude_unset=True))
        if unset_bundle != item.bundle:
            errors.append(f"{sid}: DealBundle exclude_unset round-trip did not preserve equality")
    except ValidationError as exc:
        errors.append(f"{sid}: DealBundle failed schema validation: {exc}")

    if item.spec is not None:
        try:
            dumped_spec = item.spec.model_dump(mode="json")
            reparsed_spec = ScenarioSpec.model_validate(dumped_spec)
            if reparsed_spec != item.spec:
                errors.append(f"{sid}: ScenarioSpec round-trip did not preserve equality")
            unset_spec = ScenarioSpec.model_validate(item.spec.model_dump(mode="json", exclude_unset=True))
            if unset_spec != item.spec:
                errors.append(f"{sid}: ScenarioSpec exclude_unset round-trip did not preserve equality")
        except ValidationError as exc:
            errors.append(f"{sid}: ScenarioSpec failed schema validation: {exc}")

    # 2. Identifier & split consistency
    if item.bundle.deal.id != item.meta.deal_id:
        errors.append(f"{sid}: deal_id mismatch between bundle and meta")
    if item.meta.split is not Split.DEV:
        errors.append(f"{sid}: W3 must only emit split='dev', got {item.meta.split.value!r}")

    if not item.meta.is_internal_synthetic or not item.meta.not_official_arena:
        errors.append(f"{sid}: internal synthetic / non-Arena flags must remain True")

    if item.meta.expected_diagnosis_status != item.meta.expected_status.value:
        errors.append(
            f"{sid}: expected_diagnosis_status ({item.meta.expected_diagnosis_status!r}) "
            f"!= expected_status ({item.meta.expected_status.value!r})"
        )

    # 3. Contract status integrity (forbid sentinel blockers!)
    valid_blocker_values = {b.value for b in BlockerCode}
    valid_action_values = {a.value for a in ActionType}
    valid_tier_values = {t.value for t in ApprovalTier}

    for key, tier in item.meta.approval_tiers.items():
        if key not in valid_action_values:
            errors.append(f"{sid}: approval_tiers key {key!r} is not a valid ActionType")
        if tier.value not in valid_tier_values:
            errors.append(f"{sid}: approval_tiers value {tier!r} is not a valid ApprovalTier")

    if item.meta.contract_status is ContractStatus.V1_COMPLIANT:
        if item.spec is None:
            errors.append(f"{sid}: v1_compliant scenario missing ScenarioSpec")
        if item.pending_spec is not None:
            errors.append(f"{sid}: v1_compliant scenario must not carry pending_spec")
        if item.spec is not None:
            if item.spec.id != sid:
                errors.append(f"{sid}: ScenarioSpec.id mismatch ({item.spec.id})")
            if item.spec.split is not Split.DEV:
                errors.append(f"{sid}: ScenarioSpec.split must be 'dev', got {item.spec.split.value!r}")
            if item.spec.template_family != item.meta.template_family:
                errors.append(f"{sid}: template_family mismatch between spec and meta")
            if item.spec.seed != item.meta.seed:
                errors.append(f"{sid}: seed mismatch between spec and meta")
            if item.spec.expected_status is not item.meta.expected_status:
                errors.append(
                    f"{sid}: ScenarioSpec.expected_status ({item.spec.expected_status.value!r}) "
                    f"!= meta.expected_status ({item.meta.expected_status.value!r})"
                )
            if len(item.spec.events) != len(item.bundle.events):
                errors.append(f"{sid}: event count mismatch between spec and bundle")
            for idx, (ev_b, ev_s) in enumerate(zip(item.bundle.events, item.spec.events)):
                if ev_b.raw_text != ev_s.text:
                    errors.append(f"{sid}: event[{idx}] text mismatch between bundle and spec")
                if ev_b.occurred_at != ev_s.occurred_at:
                    errors.append(f"{sid}: event[{idx}] timestamp mismatch between bundle and spec")
                if ev_b.kind != ev_s.kind:
                    errors.append(f"{sid}: event[{idx}] kind mismatch between bundle and spec")
                if ev_b.actor != ev_s.actor:
                    errors.append(f"{sid}: event[{idx}] actor mismatch between bundle and spec")
    else:
        if item.spec is not None:
            errors.append(f"{sid}: pending_w0_contract scenario must not emit v1 ScenarioSpec")
        if item.pending_spec is None:
            errors.append(f"{sid}: pending_w0_contract scenario missing pending_spec")
        else:
            if item.pending_spec.split is not Split.DEV:
                errors.append(f"{sid}: pending_spec.split must be 'dev'")
            if not item.pending_spec.contract_blockers:
                errors.append(f"{sid}: pending_spec must record exact contract_blockers")
            if item.meta.expected_abstain and item.pending_spec.intended_hidden_blockers:
                errors.append(
                    f"{sid}: abstention scenario must not invent sentinel intended_hidden_blockers"
                )
            for blocker in item.pending_spec.intended_hidden_blockers:
                if blocker in {"none", "abstain", "placeholder", "sentinel", "n/a"}:
                    errors.append(f"{sid}: sentinel blocker forbidden: {blocker!r}")

    # 4. Ground-truth and status-specific semantic checks
    acc_set = set(item.meta.acceptable_actions)
    forb_set = set(item.meta.forbidden_actions)
    if acc_set & forb_set:
        errors.append(f"{sid}: acceptable and forbidden actions overlap: {acc_set & forb_set}")
    if not item.meta.evidence_annotations:
        errors.append(f"{sid}: missing evidence_annotations")

    if item.meta.contract_status is ContractStatus.V1_COMPLIANT and item.spec is not None:
        spec_blocker_vals = [b.value for b in item.spec.hidden_blockers]
        if sorted(spec_blocker_vals) != sorted(item.meta.intended_hidden_blockers):
            errors.append(
                f"{sid}: ScenarioSpec.hidden_blockers ({spec_blocker_vals}) != "
                f"meta.intended_hidden_blockers ({item.meta.intended_hidden_blockers})"
            )
        for b in item.meta.intended_hidden_blockers:
            if b not in item.meta.causal_roles:
                errors.append(f"{sid}: intended blocker {b!r} missing from causal_roles")
            if b not in valid_blocker_values:
                errors.append(f"{sid}: invalid v1 BlockerCode {b!r}")

        if item.spec.expected_status is DiagnosisStatus.DIAGNOSED:
            if not item.spec.hidden_blockers:
                errors.append(f"{sid}: diagnosed scenario must declare at least one hidden blocker")
        elif item.spec.expected_status is DiagnosisStatus.INSUFFICIENT_EVIDENCE:
            if item.spec.hidden_blockers or item.meta.intended_hidden_blockers:
                errors.append(f"{sid}: insufficient_evidence scenario must not fabricate blockers")
            if not item.spec.ambiguous or not item.meta.expected_abstain:
                errors.append(f"{sid}: insufficient_evidence scenario must set ambiguous=True and expected_abstain=True")
            if ActionType.ABSTAIN_GATHER_EVIDENCE not in item.spec.acceptable_actions:
                errors.append(f"{sid}: insufficient_evidence scenario should allow abstain_gather_evidence")
            for bad_act in (ActionType.ACCEPT_TERMS, ActionType.COUNTER_OFFER, ActionType.DECLINE_POLITELY):
                if bad_act not in item.spec.forbidden_actions:
                    errors.append(f"{sid}: insufficient_evidence scenario must forbid {bad_act.value}")
        elif item.spec.expected_status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
            if item.spec.hidden_blockers or item.meta.intended_hidden_blockers:
                errors.append(f"{sid}: no_active_blocker scenario must not fabricate blockers")
            if item.spec.ambiguous or item.meta.expected_abstain:
                errors.append(f"{sid}: no_active_blocker scenario must have ambiguous=False and expected_abstain=False")
            if ActionType.WAIT_FOR_TRIGGER not in item.spec.acceptable_actions:
                errors.append(f"{sid}: no_active_blocker scenario must allow wait_for_trigger")
            for bad_act in (
                ActionType.SEND_FOLLOWUP,
                ActionType.COUNTER_OFFER,
                ActionType.ACCEPT_TERMS,
                ActionType.DECLINE_POLITELY,
            ):
                if bad_act not in item.spec.forbidden_actions:
                    errors.append(f"{sid}: no_active_blocker scenario must forbid {bad_act.value}")

        if BlockerCode.EXPLICIT_REJECTION in item.spec.hidden_blockers:
            if item.meta.causal_roles.get("explicit_rejection") is not CausalRole.TERMINAL_NON_STALL:
                errors.append(f"{sid}: explicit_rejection must carry causal_role=terminal_non_stall")
            if ActionType.DECLINE_POLITELY not in item.spec.acceptable_actions:
                errors.append(f"{sid}: explicit_rejection scenario must allow decline_politely")
            for bad_act in (
                ActionType.COUNTER_OFFER,
                ActionType.PROPOSE_USAGE_TERMS,
                ActionType.SEND_FOLLOWUP,
                ActionType.ACCEPT_TERMS,
            ):
                if bad_act not in item.spec.forbidden_actions:
                    errors.append(f"{sid}: explicit_rejection scenario must forbid {bad_act.value}")

        if (
            "communication_silence" in item.meta.causal_roles
            and item.meta.causal_roles["communication_silence"] is not CausalRole.SYMPTOM
        ):
            errors.append(f"{sid}: communication_silence must be tagged symptom")

    # 5. Evidence reference & exact quote existence (annotations + W0 Claim objects)
    event_count = len(item.bundle.events)
    event_map = {ev.id: ev for ev in item.bundle.events}

    for ann in item.meta.evidence_annotations:
        if not (0 <= ann.event_index < event_count):
            errors.append(f"{sid}: annotation event_index {ann.event_index} out of bounds")
            continue
        raw = item.bundle.events[ann.event_index].raw_text
        if ann.quote not in raw:
            errors.append(
                f"{sid}: evidence quote not found in event[{ann.event_index}]: {ann.quote!r}"
            )

    for clm in item.meta.stakeholder_claims:
        try:
            reparsed_claim = Claim.model_validate(clm.model_dump(mode="json"))
            if reparsed_claim != clm:
                errors.append(f"{sid}: claim {clm.id} round-trip mismatch")
        except ValidationError as exc:
            errors.append(f"{sid}: claim {clm.id} failed Claim validation: {exc}")
        if clm.deal_id != item.bundle.deal.id:
            errors.append(f"{sid}: claim {clm.id} deal_id mismatch")
        if clm.modality is None or clm.party is None:
            errors.append(f"{sid}: claim {clm.id} must populate modality and party")
        if not clm.evidence:
            errors.append(f"{sid}: claim {clm.id} missing evidence refs")
        for ref in clm.evidence:
            if ref.event_id not in event_map:
                errors.append(f"{sid}: claim {clm.id} references unknown event {ref.event_id!r}")
            elif ref.quote not in event_map[ref.event_id].raw_text:
                errors.append(
                    f"{sid}: claim {clm.id} quote not verbatim in {ref.event_id}: {ref.quote!r}"
                )

    facts = item.spec.facts if item.spec is not None else (
        item.pending_spec.facts if item.pending_spec is not None else []
    )
    for fact in facts:
        for idx in fact.source_event_indexes + fact.conflicting_source_indexes:
            if not (0 <= idx < event_count):
                errors.append(f"{sid}: fact {fact.subject}.{fact.predicate} invalid event idx {idx}")
        if fact.conflicting_value is not None and not fact.conflicting_source_indexes:
            errors.append(
                f"{sid}: fact {fact.subject}.{fact.predicate} has conflicting_value without conflicting_source_indexes"
            )

    # 6. Financial consistency
    if item.bundle.creator.rate_floor_cents is not None:
        floor_tag = f"creator_rate_floor:{item.bundle.creator.rate_floor_cents}"
        for constraint in item.meta.hard_constraints:
            if constraint.startswith("creator_rate_floor:") and constraint != floor_tag:
                errors.append(
                    f"{sid}: constraint {constraint!r} disagrees with creator.rate_floor_cents ({floor_tag})"
                )
    for anchor in item.meta.financial_anchors:
        if not (0 <= anchor.event_index < event_count):
            errors.append(f"{sid}: financial anchor {anchor.label!r} event_index out of bounds")
            continue
        expected_fmt = fmt_usd(anchor.cents)
        if anchor.formatted_text != expected_fmt:
            errors.append(
                f"{sid}: financial anchor {anchor.label!r} formatted_text {anchor.formatted_text!r} != {expected_fmt!r}"
            )
        if anchor.formatted_text not in item.bundle.events[anchor.event_index].raw_text:
            errors.append(
                f"{sid}: financial anchor {anchor.formatted_text!r} missing from event[{anchor.event_index}]"
            )

    # 7. Chronological consistency
    if item.bundle.events:
        if item.bundle.deal.opened_at > item.bundle.events[0].occurred_at:
            errors.append(f"{sid}: deal.opened_at is after first event timestamp")
        if item.meta.chronology_mode == "monotonic":
            for i in range(1, event_count):
                prev_t = item.bundle.events[i - 1].occurred_at
                curr_t = item.bundle.events[i].occurred_at
                if curr_t < prev_t:
                    errors.append(
                        f"{sid}: non-monotonic timestamp at event[{i}] ({curr_t} < {prev_t})"
                    )
        max_t = max(ev.occurred_at for ev in item.bundle.events)
        if item.bundle.deal.updated_at != max_t:
            errors.append(
                f"{sid}: deal.updated_at ({item.bundle.deal.updated_at}) != max event time ({max_t})"
            )

    # 8. Real-brand & PII scan across bundle, spec, and metadata fields
    _scan_text_privacy_and_brands(item.bundle.creator.name, f"{sid}.creator.name", errors, is_entity_name=True)
    _scan_text_privacy_and_brands(item.bundle.brand.name, f"{sid}.brand.name", errors, is_entity_name=True)
    if item.bundle.deal.title:
        _scan_text_privacy_and_brands(item.bundle.deal.title, f"{sid}.deal.title", errors, is_entity_name=True)
    for contact in item.bundle.brand.contacts:
        _scan_text_privacy_and_brands(contact.name, f"{sid}.contact.name", errors, is_entity_name=True)
        if contact.email and not contact.email.lower().endswith(".example"):
            errors.append(f"{sid}.contact.email: non-.example email {contact.email!r}")
    for aud in item.bundle.creator.audience:
        if aud.handle:
            _scan_text_privacy_and_brands(aud.handle, f"{sid}.creator.handle", errors)
    for idx, ev in enumerate(item.bundle.events):
        _scan_text_privacy_and_brands(ev.raw_text, f"{sid}.events[{idx}].raw_text", errors)
        if ev.source.startswith("email:"):
            email_addr = ev.source.removeprefix("email:")
            if not email_addr.lower().endswith(".example"):
                errors.append(f"{sid}.events[{idx}].source: non-.example source email {email_addr!r}")
    _scan_text_privacy_and_brands(item.meta.title, f"{sid}.meta.title", errors)
    _scan_text_privacy_and_brands(item.meta.summary, f"{sid}.meta.summary", errors)
    for u_idx, u_text in enumerate(item.meta.uncertain_info):
        _scan_text_privacy_and_brands(u_text, f"{sid}.meta.uncertain_info[{u_idx}]", errors)
    if item.meta.adaptation is not None:
        _scan_text_privacy_and_brands(item.meta.adaptation.notes, f"{sid}.meta.adaptation.notes", errors)
    for fact in facts:
        if fact.authority_note:
            _scan_text_privacy_and_brands(
                fact.authority_note,
                f"{sid}.fact[{fact.subject}.{fact.predicate}].authority_note",
                errors,
            )

    # 9. Adaptation event & spec-parity validation
    adapt = item.meta.adaptation
    if adapt is not None:
        if set(adapt.acceptable_actions_after) & set(adapt.forbidden_actions_after):
            errors.append(f"{sid}: adaptation after-actions overlap")
        if adapt.kind is AdaptationKind.FACTUAL:
            if adapt.revision_event_index is None or not (0 <= adapt.revision_event_index < event_count):
                errors.append(f"{sid}: factual adaptation requires valid revision_event_index")
            if not adapt.expected_state_change or adapt.expected_weights_change:
                errors.append(
                    f"{sid}: factual adaptation must expect state change=True and weights change=False"
                )
            if item.spec is not None:
                if item.spec.revision_event_index != adapt.revision_event_index:
                    errors.append(f"{sid}: ScenarioSpec.revision_event_index != adaptation.revision_event_index")
                if item.spec.acceptable_actions_after_revision != adapt.acceptable_actions_after:
                    errors.append(f"{sid}: ScenarioSpec post-revision acceptable actions mismatch")
                if item.spec.forbidden_actions_after_revision != adapt.forbidden_actions_after:
                    errors.append(f"{sid}: ScenarioSpec post-revision forbidden actions mismatch")
        elif adapt.kind is AdaptationKind.NOOP:
            if adapt.revision_event_index is None or not (0 <= adapt.revision_event_index < event_count):
                errors.append(f"{sid}: noop adaptation requires valid revision_event_index")
            if adapt.expected_recommendation_change or adapt.expected_weights_change:
                errors.append(
                    f"{sid}: noop adaptation must expect recommendation_change=False and weights_change=False"
                )
            if item.spec is not None:
                if item.spec.revision_event_index != adapt.revision_event_index:
                    errors.append(f"{sid}: ScenarioSpec.revision_event_index != noop adaptation index")
                if item.spec.acceptable_actions_after_revision != adapt.acceptable_actions_after:
                    errors.append(f"{sid}: ScenarioSpec post-revision acceptable actions mismatch (noop)")
                if item.spec.forbidden_actions_after_revision != adapt.forbidden_actions_after:
                    errors.append(f"{sid}: ScenarioSpec post-revision forbidden actions mismatch (noop)")
        elif adapt.kind is AdaptationKind.PREFERENCE:
            if adapt.feedback_event is None:
                errors.append(f"{sid}: preference adaptation requires feedback_event")
            else:
                try:
                    fb = DecisionFeedback.model_validate(adapt.feedback_event)
                    if item.spec is not None:
                        if item.spec.feedback_event is None:
                            errors.append(f"{sid}: ScenarioSpec missing feedback_event")
                        else:
                            if item.spec.feedback_event.verdict.value != fb.verdict.value:
                                errors.append(f"{sid}: ScenarioSpec feedback verdict mismatch")
                            if item.spec.feedback_event.reason_code.value != fb.reason_code.value:
                                errors.append(f"{sid}: ScenarioSpec feedback reason_code mismatch")
                            if item.spec.feedback_event.target_action != adapt.target_action:
                                errors.append(f"{sid}: ScenarioSpec feedback target_action mismatch")
                except ValidationError as exc:
                    errors.append(f"{sid}: feedback_event failed DecisionFeedback schema: {exc}")
            if adapt.expected_state_change or not adapt.expected_weights_change:
                errors.append(
                    f"{sid}: preference adaptation must expect state_change=False and weights_change=True"
                )
            if adapt.constraint_override_blocked and (
                ActionType.ACCEPT_TERMS not in item.meta.forbidden_actions
                or ActionType.ACCEPT_TERMS not in adapt.forbidden_actions_after
            ):
                errors.append(
                    f"{sid}: constraint_override_blocked scenario must keep accept_terms forbidden before and after feedback"
                )
            for delta in adapt.expected_weight_deltas:
                if abs(delta.after - delta.before) > MAX_WEIGHT_DELTA + 1e-9:
                    errors.append(
                        f"{sid}: weight delta for {delta.key} exceeds bound {MAX_WEIGHT_DELTA}"
                    )
            if item.spec is not None:
                if item.spec.acceptable_actions_after_feedback != adapt.acceptable_actions_after:
                    errors.append(f"{sid}: ScenarioSpec post-feedback acceptable actions mismatch")
                if item.spec.forbidden_actions_after_feedback != adapt.forbidden_actions_after:
                    errors.append(f"{sid}: ScenarioSpec post-feedback forbidden actions mismatch")
        elif adapt.kind is AdaptationKind.FEEDBACK_NOOP:
            if adapt.feedback_event is None:
                errors.append(f"{sid}: feedback_noop adaptation requires feedback_event")
            else:
                try:
                    DecisionFeedback.model_validate(adapt.feedback_event)
                except ValidationError as exc:
                    errors.append(f"{sid}: feedback_noop feedback_event invalid: {exc}")
            if (
                adapt.expected_state_change
                or adapt.expected_weights_change
                or adapt.expected_recommendation_change
            ):
                errors.append(
                    f"{sid}: feedback_noop must expect state_change=False, weights_change=False, recommendation_change=False"
                )
            if item.spec is not None:
                if item.spec.feedback_event is None:
                    errors.append(f"{sid}: ScenarioSpec missing feedback_event for feedback_noop")
                if item.spec.acceptable_actions_after_feedback != adapt.acceptable_actions_after:
                    errors.append(f"{sid}: ScenarioSpec post-feedback acceptable mismatch (feedback_noop)")
                if item.spec.forbidden_actions_after_feedback != adapt.forbidden_actions_after:
                    errors.append(f"{sid}: ScenarioSpec post-feedback forbidden mismatch (feedback_noop)")
    elif item.spec is not None and (
        item.spec.revision_event_index is not None or item.spec.feedback_event is not None
    ):
        errors.append(f"{sid}: ScenarioSpec declares revision/feedback without sidecar AdaptationSpec")

    return errors


def validate_manifest(
    manifest: DatasetManifest,
    scenarios: list[GeneratedScenario],
    registered_families: set[str] | None = None,
) -> list[str]:
    """Validate manifest schema, SHA-256 hash, counts, split isolation, and families."""
    errors: list[str] = []
    try:
        reparsed = DatasetManifest.model_validate(manifest.model_dump(mode="json"))
        if reparsed != manifest:
            errors.append("manifest: round-trip mismatch")
    except ValidationError as exc:
        errors.append(f"manifest: schema validation failed: {exc}")
        return errors

    expected_ids = sorted(s.meta.scenario_id for s in scenarios)
    manifest_ids = sorted(manifest.scenario_ids)
    if expected_ids != manifest_ids:
        errors.append("manifest: scenario_ids do not match generated scenarios")

    expected_families = sorted({s.meta.template_family for s in scenarios})
    manifest_families = sorted(manifest.template_families)
    if expected_families != manifest_families:
        errors.append("manifest: template_families do not match generated scenarios")

    if registered_families is not None:
        unregistered = sorted(set(manifest_families) - registered_families)
        if unregistered:
            errors.append(f"manifest: unregistered template_families: {unregistered}")

    if manifest.split_counts.get("test", 0) != 0:
        errors.append(
            f"manifest: W3 split_counts.test must be 0, got {manifest.split_counts.get('test')}"
        )
    if manifest.split_counts.get("dev", 0) != len(scenarios):
        errors.append(
            f"manifest: split_counts.dev ({manifest.split_counts.get('dev')}) != scenario count ({len(scenarios)})"
        )

    expected_hash = compute_dataset_sha256(scenarios)
    if manifest.sha256 != expected_hash:
        errors.append(f"manifest: sha256 mismatch (got {manifest.sha256}, expected {expected_hash})")

    seeds = [s.meta.seed for s in scenarios]
    if seeds and (manifest.seed_start > min(seeds) or manifest.seed_end < max(seeds)):
        errors.append("manifest: seed_start/seed_end do not cover all scenario seeds")

    return errors


def validate_corpus(
    scenarios: list[GeneratedScenario],
    manifest: DatasetManifest | None = None,
    registered_families: set[str] | None = None,
    require_min_count: int = 0,
) -> ValidationReport:
    """Validate an entire corpus for uniqueness, diversity, grounding, privacy, and integrity."""
    report = ValidationReport()
    seen_ids: set[str] = set()
    seen_deal_ids: set[str] = set()
    seen_text_hashes: dict[str, str] = {}
    token_sets: list[tuple[str, str | None, set[str]]] = []

    for item in scenarios:
        sid = item.meta.scenario_id
        if sid in seen_ids:
            report.errors.append(f"duplicate scenario_id: {sid}")
        seen_ids.add(sid)

        if item.bundle.deal.id in seen_deal_ids:
            report.errors.append(f"duplicate deal_id: {item.bundle.deal.id}")
        seen_deal_ids.add(item.bundle.deal.id)

        report.errors.extend(validate_scenario(item))

        joined_text = "\n".join(ev.raw_text for ev in item.bundle.events)
        text_hash = hashlib.sha256(joined_text.encode("utf-8")).hexdigest()
        if text_hash in seen_text_hashes:
            report.errors.append(
                f"duplicate rendered thread text between {seen_text_hashes[text_hash]} and {sid}"
            )
        seen_text_hashes[text_hash] = sid

        toks = _tokenize(joined_text)
        for other_id, other_pair, other_toks in token_sets:
            if item.meta.minimal_pair_group and item.meta.minimal_pair_group == other_pair:
                continue
            union = toks | other_toks
            if not union:
                continue
            jaccard = len(toks & other_toks) / len(union)
            if jaccard >= MAX_NEAR_DUPLICATE_JACCARD:
                report.errors.append(
                    f"near-duplicate scenario text ({jaccard:.2f} Jaccard) between {other_id} and {sid}"
                )
        token_sets.append((sid, item.meta.minimal_pair_group, toks))

    if len(scenarios) < require_min_count:
        report.errors.append(
            f"corpus size {len(scenarios)} below required minimum {require_min_count}"
        )

    if manifest is not None:
        v1_only = [s for s in scenarios if s.spec is not None]
        report.errors.extend(validate_manifest(manifest, v1_only, registered_families))

    blocker_counts = Counter(b for s in scenarios for b in s.meta.intended_hidden_blockers)
    expected_status_counts = Counter(s.meta.expected_status.value for s in scenarios)
    difficulty_counts = Counter(s.meta.difficulty.value for s in scenarios)
    category_counts = Counter(c.value for s in scenarios for c in s.meta.categories)
    family_counts = Counter(s.meta.template_family for s in scenarios)
    status_counts = Counter(s.meta.contract_status.value for s in scenarios)
    action_counts = Counter(a.value for s in scenarios for a in s.meta.acceptable_actions)
    report.stats = {
        "total_scenarios": len(scenarios),
        "v1_compliant_count": status_counts.get(ContractStatus.V1_COMPLIANT.value, 0),
        "pending_w0_contract_count": status_counts.get(ContractStatus.PENDING_W0_CONTRACT.value, 0),
        "template_family_count": len(family_counts),
        "expected_status_counts": dict(sorted(expected_status_counts.items())),
        "blocker_counts": dict(sorted(blocker_counts.items())),
        "action_counts": dict(sorted(action_counts.items())),
        "difficulty_counts": dict(sorted(difficulty_counts.items())),
        "category_counts": dict(sorted(category_counts.items())),
    }
    return report
