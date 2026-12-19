"""Deterministic renderer turning hidden ScenarioBlueprints into W0 contracts."""

from __future__ import annotations

from app.domain.context import Claim, Deal, DealBundle, Event, EvidenceRef
from app.domain.eval import (
    ScenarioEvent,
    ScenarioFeedbackEvent,
    ScenarioParties,
    ScenarioSpec,
    Split,
)
from app.domain.intelligence import (
    ActionType,
    ApprovalTier,
    DecisionFeedback,
    DiagnosisStatus,
    FeedbackReason,
    FeedbackVerdict,
)
from app.eval.scenarios.helpers import DEFAULT_APPROVAL_TIERS
from app.eval.scenarios.types import (
    AdaptationKind,
    ContractStatus,
    DeterministicNoopPolisher,
    EvidenceAnnotation,
    GeneratedScenario,
    PendingContractSpec,
    ScenarioBlueprint,
    ScenarioMetadata,
    TextPolisher,
)


def verify_text_polish_survival(
    original_text: str,
    polished_text: str,
    required_substrings: tuple[str, ...],
) -> None:
    """Ensure an optional future text polisher did not drop facts or quotes."""
    del original_text
    for required in required_substrings:
        if required not in polished_text:
            raise ValueError(f"Polished text dropped required evidence/fact substring: {required!r}")


def _project_feedback_event(blueprint: ScenarioBlueprint) -> ScenarioFeedbackEvent | None:
    """Project sidecar DecisionFeedback dict into W0 ScenarioFeedbackEvent."""
    adapt = blueprint.adaptation
    if adapt is None or adapt.feedback_event is None:
        return None
    fb = DecisionFeedback.model_validate(adapt.feedback_event)
    target_action = adapt.target_action
    return ScenarioFeedbackEvent(
        verdict=FeedbackVerdict(fb.verdict.value),
        reason_code=FeedbackReason(fb.reason_code.value),
        note=fb.note,
        target_action=target_action,
    )


def _resolve_approval_tiers(
    blueprint: ScenarioBlueprint,
    post_revision_actions: list[ActionType],
    post_feedback_actions: list[ActionType],
) -> dict[str, ApprovalTier]:
    resolved: dict[str, ApprovalTier] = {}
    all_actions = list(blueprint.acceptable_actions) + post_revision_actions + post_feedback_actions
    for action in all_actions:
        if action.value not in resolved:
            resolved[action.value] = DEFAULT_APPROVAL_TIERS[action]
    for key, tier in blueprint.approval_tiers.items():
        resolved[key] = ApprovalTier(tier)
    return resolved


def render_scenario(
    blueprint: ScenarioBlueprint,
    polisher: TextPolisher | None = None,
) -> GeneratedScenario:
    """Compile a hidden ScenarioBlueprint into validated W0 artifacts + sidecar meta.

    Ground truth is authored inside ``blueprint`` first; surface text cannot
    silently mutate structured facts, constraints, or acceptable actions.
    """
    active_polisher = polisher or DeterministicNoopPolisher()
    events_bundle: list[Event] = []
    events_spec: list[ScenarioEvent] = []
    all_annotations: list[EvidenceAnnotation] = []
    all_anchors = []

    for idx, ev_bp in enumerate(blueprint.events):
        required_quotes = tuple(ann.quote for ann in ev_bp.annotations)
        required_dollars = tuple(anc.formatted_text for anc in ev_bp.financial_anchors)
        required_claim_quotes = tuple(
            cs.quote for cs in blueprint.stakeholder_claims if cs.event_index == idx
        )
        required_all = required_quotes + required_dollars + required_claim_quotes
        rendered_text = active_polisher.polish(
            ev_bp.text,
            required_all,
            seed=blueprint.seed + idx,
        )
        verify_text_polish_survival(ev_bp.text, rendered_text, required_all)

        event_id = f"evt_{blueprint.scenario_id}_{idx:02d}"
        events_bundle.append(
            Event(
                id=event_id,
                deal_id=blueprint.deal_id,
                occurred_at=ev_bp.occurred_at,
                kind=ev_bp.kind,
                source=ev_bp.source,
                actor=ev_bp.actor,
                raw_text=rendered_text,
                metadata=dict(ev_bp.metadata),
            )
        )
        events_spec.append(
            ScenarioEvent(
                index=idx,
                occurred_at=ev_bp.occurred_at,
                kind=ev_bp.kind,
                actor=ev_bp.actor,
                text=rendered_text,
            )
        )
        for ann in ev_bp.annotations:
            all_annotations.append(
                EvidenceAnnotation(
                    event_index=idx,
                    quote=ann.quote,
                    supports=ann.supports,
                    target=ann.target,
                    rationale=ann.rationale,
                )
            )
        for anc in ev_bp.financial_anchors:
            all_anchors.append(anc.model_copy(update={"event_index": idx}))

    updated_at = max(event.occurred_at for event in events_bundle)
    deal = Deal(
        id=blueprint.deal_id,
        creator_id=blueprint.creator.id,
        brand_id=blueprint.brand.id,
        title=blueprint.deal_title,
        stage=blueprint.stage,
        status=blueprint.status,
        value_cents=blueprint.value_cents,
        currency="USD",
        terms=blueprint.terms,
        opened_at=blueprint.opened_at,
        updated_at=updated_at,
    )
    bundle = DealBundle(
        creator=blueprint.creator,
        brand=blueprint.brand,
        deal=deal,
        events=events_bundle,
    )

    compiled_claims: list[Claim] = []
    for c_idx, cs in enumerate(blueprint.stakeholder_claims):
        if not (0 <= cs.event_index < len(events_bundle)):
            raise ValueError(
                f"{blueprint.scenario_id}: stakeholder claim event_index {cs.event_index} out of bounds"
            )
        ev_obj = events_bundle[cs.event_index]
        compiled_claims.append(
            Claim(
                id=cs.claim_id or f"clm_{blueprint.scenario_id}_{c_idx:02d}",
                deal_id=blueprint.deal_id,
                subject=cs.subject,
                predicate=cs.predicate,
                value=cs.value,
                status=cs.status,
                modality=cs.modality,
                party=cs.party,
                confidence=cs.confidence,
                evidence=[
                    EvidenceRef(
                        event_id=ev_obj.id,
                        quote=cs.quote,
                        supports=cs.supports,
                        rationale=cs.authority,
                    )
                ],
                authority=cs.authority,
                valid_from=ev_obj.occurred_at,
                note=cs.note,
            )
        )

    expected_status = blueprint.expected_status or DiagnosisStatus(
        blueprint.expected_diagnosis_status
    )

    adapt = blueprint.adaptation
    acceptable_after_revision: list[ActionType] = []
    forbidden_after_revision: list[ActionType] = []
    feedback_event: ScenarioFeedbackEvent | None = None
    acceptable_after_feedback: list[ActionType] = []
    forbidden_after_feedback: list[ActionType] = []

    if adapt is not None:
        if adapt.kind in (AdaptationKind.FACTUAL, AdaptationKind.NOOP):
            acceptable_after_revision = list(adapt.acceptable_actions_after)
            forbidden_after_revision = list(adapt.forbidden_actions_after)
        elif adapt.kind in (AdaptationKind.PREFERENCE, AdaptationKind.FEEDBACK_NOOP):
            feedback_event = _project_feedback_event(blueprint)
            acceptable_after_feedback = list(adapt.acceptable_actions_after)
            forbidden_after_feedback = list(adapt.forbidden_actions_after)

    spec: ScenarioSpec | None = None
    pending_spec: PendingContractSpec | None = None

    if blueprint.contract_status is ContractStatus.V1_COMPLIANT:
        spec = ScenarioSpec(
            id=blueprint.scenario_id,
            seed=blueprint.seed,
            split=Split.DEV,
            template_family=blueprint.template_family,
            difficulty=blueprint.difficulty,
            hidden_blockers=list(blueprint.v1_hidden_blockers),
            expected_status=expected_status,
            ambiguous=blueprint.ambiguous,
            parties=ScenarioParties(
                creator_id=blueprint.creator.id,
                creator_name=blueprint.creator.name,
                brand_id=blueprint.brand.id,
                brand_name=blueprint.brand.name,
                manager_id=blueprint.manager_id,
            ),
            facts=list(blueprint.facts),
            constraints=list(blueprint.constraints),
            events=events_spec,
            acceptable_actions=list(blueprint.acceptable_actions),
            forbidden_actions=list(blueprint.forbidden_actions),
            revision_event_index=blueprint.revision_event_index,
            acceptable_actions_after_revision=acceptable_after_revision,
            forbidden_actions_after_revision=forbidden_after_revision,
            feedback_event=feedback_event,
            acceptable_actions_after_feedback=acceptable_after_feedback,
            forbidden_actions_after_feedback=forbidden_after_feedback,
        )
    else:
        if not blueprint.contract_blockers or not blueprint.reconciliation_note:
            raise ValueError(
                f"{blueprint.scenario_id}: pending_w0_contract requires contract_blockers and reconciliation_note"
            )
        pending_spec = PendingContractSpec(
            id=blueprint.scenario_id,
            seed=blueprint.seed,
            split=Split.DEV,
            template_family=blueprint.template_family,
            difficulty=blueprint.difficulty,
            contract_blockers=list(blueprint.contract_blockers),
            expected_diagnosis_status=expected_status.value,
            expected_abstain=blueprint.expected_abstain,
            intended_hidden_blockers=list(blueprint.intended_hidden_blockers),
            blocker_sub_codes=list(blueprint.blocker_sub_codes),
            facts=list(blueprint.facts),
            constraints=list(blueprint.constraints),
            acceptable_actions=list(blueprint.acceptable_actions),
            forbidden_actions=list(blueprint.forbidden_actions),
            revision_event_index=blueprint.revision_event_index,
            reconciliation_note=blueprint.reconciliation_note,
        )

    approval_tiers = _resolve_approval_tiers(
        blueprint,
        post_revision_actions=acceptable_after_revision,
        post_feedback_actions=acceptable_after_feedback,
    )

    meta = ScenarioMetadata(
        scenario_id=blueprint.scenario_id,
        deal_id=blueprint.deal_id,
        seed=blueprint.seed,
        split=Split.DEV,
        is_showcase=blueprint.is_showcase,
        showcase_order=blueprint.showcase_order,
        title=blueprint.title,
        summary=blueprint.summary,
        archetype_id=blueprint.archetype_id,
        template_family=blueprint.template_family,
        template_version=blueprint.template_version,
        categories=list(blueprint.categories),
        difficulty=blueprint.difficulty,
        contract_status=blueprint.contract_status,
        contract_blockers=list(blueprint.contract_blockers),
        expected_status=expected_status,
        expected_diagnosis_status=expected_status.value,
        expected_abstain=blueprint.expected_abstain,
        intended_hidden_blockers=list(blueprint.intended_hidden_blockers),
        blocker_sub_codes=list(blueprint.blocker_sub_codes),
        causal_roles=dict(blueprint.causal_roles),
        symptoms=list(blueprint.symptoms),
        uncertain_info=list(blueprint.uncertain_info),
        stakeholder_claims=compiled_claims,
        stated_preferences=dict(blueprint.stated_preferences),
        inferred_preferences=list(blueprint.inferred_preferences),
        hard_constraints=list(blueprint.constraints),
        soft_preferences=list(blueprint.soft_preferences),
        stakeholder_objectives=dict(blueprint.stakeholder_objectives),
        acceptable_actions=list(blueprint.acceptable_actions),
        forbidden_actions=list(blueprint.forbidden_actions),
        approval_tiers=approval_tiers,
        requires_creator_consent=blueprint.requires_creator_consent,
        deferred_notes=list(blueprint.deferred_notes),
        evidence_annotations=all_annotations,
        financial_anchors=all_anchors,
        adaptation=blueprint.adaptation,
        chronology_mode=blueprint.chronology_mode,
        contains_prompt_injection=blueprint.contains_prompt_injection,
        anti_shortcut_tags=list(blueprint.anti_shortcut_tags),
        minimal_pair_group=blueprint.minimal_pair_group,
        text_polisher=active_polisher.name,
    )

    return GeneratedScenario(
        bundle=bundle,
        spec=spec,
        pending_spec=pending_spec,
        meta=meta,
    )
