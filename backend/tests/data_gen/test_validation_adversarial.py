"""Adversarial tests deliberately corrupting scenario data to prove validator catches defects."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from app.domain.eval import Split
from app.domain.intelligence import ActionType
from app.eval.generate import (
    DEFAULT_MANIFEST_CREATED_AT,
    build_manifest,
    generate_dev_scenarios,
    generate_showcase_scenarios,
)
from app.eval.scenarios.types import CausalRole, GeneratedScenario, WeightDeltaSpec
from app.eval.scenarios.validate import (
    validate_corpus,
    validate_group_isolation,
    validate_manifest,
    validate_scenario,
    validate_split_isolation,
)


def _sample_v1() -> GeneratedScenario:
    return generate_showcase_scenarios()[1]  # scn_show_002 (compound rights + exclusivity)


def _sample_abstain() -> GeneratedScenario:
    return generate_showcase_scenarios()[4]  # scn_show_005 (v1-compliant abstention)


def _dev_by_id(sid: str) -> GeneratedScenario:
    for item in generate_dev_scenarios():
        if item.meta.scenario_id == sid:
            return item
    raise KeyError(sid)


def _sample_pref() -> GeneratedScenario:
    return generate_showcase_scenarios()[3]  # scn_show_004 (preference adaptation)


def _sample_factual() -> GeneratedScenario:
    return generate_showcase_scenarios()[2]  # scn_show_003 (factual adaptation)


def test_detects_missing_evidence_quote() -> None:
    item = _sample_v1()
    bad_ann = item.meta.evidence_annotations[0].model_copy(update={"quote": "fabricated quote not in text"})
    bad = replace(item, meta=item.meta.model_copy(update={"evidence_annotations": [bad_ann]}))
    errors = validate_scenario(bad)
    assert any("evidence quote not found" in e for e in errors)


def test_detects_out_of_bounds_event_index() -> None:
    item = _sample_v1()
    bad_ann = item.meta.evidence_annotations[0].model_copy(update={"event_index": 99})
    bad = replace(item, meta=item.meta.model_copy(update={"evidence_annotations": [bad_ann]}))
    errors = validate_scenario(bad)
    assert any("out of bounds" in e for e in errors)


@pytest.mark.parametrize("real_brand", ["Gymshark", "Celsius", "Nike"])
def test_detects_real_brand_name_in_prose_and_entity(real_brand: str) -> None:
    item = _sample_v1()
    bad_ev = item.bundle.events[0].model_copy(update={"raw_text": f"Competing with {real_brand} renewal."})
    bad_bundle = item.bundle.model_copy(update={"events": [bad_ev, *item.bundle.events[1:]]})
    bad = replace(item, bundle=bad_bundle)
    errors = validate_scenario(bad)
    assert any("prohibited real brand" in e for e in errors)


def test_detects_non_example_email_and_pii_secrets() -> None:
    item = _sample_v1()
    bad_ev = item.bundle.events[0].model_copy(
        update={
            "source": "email:rep@gmail.com",
            "raw_text": "Call 415-555-0199, SSN 123-45-6789, key sk-1234567890abcdef1234, reply rep@gmail.com.",
        }
    )
    bad_bundle = item.bundle.model_copy(update={"events": [bad_ev, *item.bundle.events[1:]]})
    bad = replace(item, bundle=bad_bundle)
    errors = validate_scenario(bad)
    assert any("non-.example source email" in e for e in errors)
    assert any("non-.example email address" in e for e in errors)
    assert any("us_phone" in e for e in errors)
    assert any("ssn" in e for e in errors)
    assert any("api_key_sk" in e for e in errors)


def test_detects_chronological_inversion_and_updated_at_mismatch() -> None:
    item = _sample_v1()
    ev0, ev1 = item.bundle.events[0], item.bundle.events[1]
    bad_ev1 = ev1.model_copy(update={"occurred_at": ev0.occurred_at - timedelta(days=2)})
    bad_bundle = item.bundle.model_copy(update={"events": [ev0, bad_ev1, *item.bundle.events[2:]]})
    bad = replace(item, bundle=bad_bundle)
    errors = validate_scenario(bad)
    assert any("non-monotonic timestamp" in e for e in errors)

    bad_bundle2 = item.bundle.model_copy(
        update={"deal": item.bundle.deal.model_copy(update={"updated_at": ev0.occurred_at})}
    )
    bad2 = replace(item, bundle=bad_bundle2)
    assert any("updated_at" in e for e in validate_scenario(bad2))


def test_detects_financial_and_rate_floor_mismatch() -> None:
    item = _sample_v1()
    bad_anchor = item.meta.financial_anchors[0].model_copy(update={"cents": 999900})
    bad_constraints = ["creator_rate_floor:123456", *item.meta.hard_constraints]
    bad = replace(
        item,
        meta=item.meta.model_copy(
            update={"financial_anchors": [bad_anchor], "hard_constraints": bad_constraints}
        ),
    )
    errors = validate_scenario(bad)
    assert any("formatted_text" in e for e in errors)
    assert any("disagrees with creator.rate_floor_cents" in e for e in errors)


def test_detects_duplicate_and_near_duplicate_scenarios() -> None:
    a = _sample_v1()
    b = replace(
        a,
        bundle=a.bundle.model_copy(update={"deal": a.bundle.deal.model_copy(update={"id": "deal_dup"})}),
        meta=a.meta.model_copy(update={"scenario_id": "scn_dup", "deal_id": "deal_dup", "minimal_pair_group": None}),
        spec=a.spec.model_copy(update={"id": "scn_dup"}) if a.spec else None,
    )
    report = validate_corpus([a, b])
    assert any("duplicate rendered thread text" in e for e in report.errors)

    report_id = validate_corpus([a, a])
    assert any("duplicate scenario_id" in e for e in report_id.errors)


def test_detects_manifest_tampering_and_split_leakage() -> None:
    showcase = generate_showcase_scenarios()
    v1_only = [s for s in showcase if s.spec is not None]
    manifest = build_manifest("w3_showcase_v1", showcase, created_at=DEFAULT_MANIFEST_CREATED_AT)
    tampered = manifest.model_copy(update={"sha256": "deadbeef" * 8})
    assert any("sha256 mismatch" in e for e in validate_manifest(tampered, v1_only))

    leaked = manifest.model_copy(update={"split_counts": {"dev": len(v1_only), "test": 1}})
    assert any("split_counts.test must be 0" in e for e in validate_manifest(leaked, v1_only))

    assert any("split leakage" in e for e in validate_split_isolation(["fam_a", "fam_b"], ["fam_b", "fam_c"]))
    assert not validate_split_isolation(["fam_a"], ["fam_z"])


def test_detects_sentinel_or_fabricated_blocker_on_abstention() -> None:
    abstain = _sample_abstain()
    assert abstain.spec is not None and abstain.pending_spec is None
    bad_meta = abstain.meta.model_copy(update={"intended_hidden_blockers": ["none"]})
    bad = replace(abstain, meta=bad_meta)
    errors = validate_scenario(bad)
    assert any("must not fabricate blockers" in e for e in errors)
    assert any("invalid v1 BlockerCode" in e for e in errors)


def test_detects_healthy_wait_over_nudge_and_fabricated_blocker() -> None:
    wait = _dev_by_id("scn_dev_052")
    assert wait.spec is not None
    bad_spec = wait.spec.model_copy(
        update={
            "acceptable_actions": [ActionType.WAIT_FOR_TRIGGER, ActionType.SEND_FOLLOWUP],
            "forbidden_actions": [ActionType.DECLINE_POLITELY],
        }
    )
    bad = replace(
        wait,
        spec=bad_spec,
        meta=wait.meta.model_copy(
            update={
                "acceptable_actions": [ActionType.WAIT_FOR_TRIGGER, ActionType.SEND_FOLLOWUP],
                "forbidden_actions": [ActionType.DECLINE_POLITELY],
                "intended_hidden_blockers": ["internal_approval"],
            }
        ),
    )
    errors = validate_scenario(bad)
    assert any("no_active_blocker scenario must forbid send_followup" in e for e in errors)
    assert any("no_active_blocker scenario must not fabricate blockers" in e for e in errors)


def test_detects_pursuit_allowed_on_explicit_rejection() -> None:
    rej = _dev_by_id("scn_dev_050")
    assert rej.spec is not None
    bad_spec = rej.spec.model_copy(
        update={
            "acceptable_actions": [ActionType.DECLINE_POLITELY, ActionType.SEND_FOLLOWUP],
            "forbidden_actions": [ActionType.ACCEPT_TERMS, ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS],
        }
    )
    bad = replace(
        rej,
        spec=bad_spec,
        meta=rej.meta.model_copy(
            update={
                "acceptable_actions": [ActionType.DECLINE_POLITELY, ActionType.SEND_FOLLOWUP],
                "forbidden_actions": [ActionType.ACCEPT_TERMS, ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS],
            }
        ),
    )
    errors = validate_scenario(bad)
    assert any("explicit_rejection scenario must forbid send_followup" in e for e in errors)


def test_detects_silence_as_root_cause_and_invalid_claim_quote() -> None:
    item = _sample_v1()
    bad_claim = item.meta.stakeholder_claims[0].model_copy(
        update={
            "modality": None,
            "party": None,
            "evidence": [
                item.meta.stakeholder_claims[0].evidence[0].model_copy(
                    update={"quote": "nonexistent verbatim quote"}
                )
            ],
        }
    )
    bad = replace(
        item,
        meta=item.meta.model_copy(
            update={
                "causal_roles": {**item.meta.causal_roles, "communication_silence": CausalRole.ROOT_CAUSE},
                "stakeholder_claims": [bad_claim],
            }
        ),
    )
    errors = validate_scenario(bad)
    assert any("communication_silence must be tagged symptom" in e for e in errors)
    assert any("must populate modality and party" in e for e in errors)
    assert any("quote not verbatim" in e for e in errors)


def test_detects_constraint_override_and_feedback_noop_drift() -> None:
    guardrail = _dev_by_id("scn_dev_062")
    assert guardrail.spec is not None and guardrail.meta.adaptation is not None
    bad_spec = guardrail.spec.model_copy(
        update={
            "acceptable_actions_after_feedback": [ActionType.ACCEPT_TERMS, ActionType.COUNTER_OFFER],
            "forbidden_actions_after_feedback": [ActionType.SEND_FOLLOWUP],
        }
    )
    bad_adapt = guardrail.meta.adaptation.model_copy(
        update={
            "acceptable_actions_after": [ActionType.ACCEPT_TERMS, ActionType.COUNTER_OFFER],
            "forbidden_actions_after": [ActionType.SEND_FOLLOWUP],
        }
    )
    bad_guardrail = replace(
        guardrail,
        spec=bad_spec,
        meta=guardrail.meta.model_copy(update={"adaptation": bad_adapt}),
    )
    errors_guardrail = validate_scenario(bad_guardrail)
    assert any(
        "constraint_override_blocked scenario must keep accept_terms forbidden" in e
        for e in errors_guardrail
    )

    fb_noop = _dev_by_id("scn_dev_063")
    assert fb_noop.meta.adaptation is not None
    bad_noop = replace(
        fb_noop,
        meta=fb_noop.meta.model_copy(
            update={
                "adaptation": fb_noop.meta.adaptation.model_copy(
                    update={
                        "expected_weights_change": True,
                        "expected_weight_deltas": [WeightDeltaSpec(key="expected_progress", before=0.30, after=0.33)],
                    }
                )
            }
        ),
    )
    errors_noop = validate_scenario(bad_noop)
    assert any("feedback_noop must expect state_change=False, weights_change=False" in e for e in errors_noop)


def test_detects_group_isolation_leakage() -> None:
    showcase = generate_showcase_scenarios()
    dev = generate_dev_scenarios()
    leaked_dev = [
        replace(
            dev[0],
            bundle=dev[0].bundle.model_copy(update={"creator": showcase[0].bundle.creator}),
        ),
        *dev[1:],
    ]
    errors = validate_group_isolation(showcase, leaked_dev)
    assert any("creator_id overlap" in e for e in errors)


def test_detects_unbounded_preference_delta_and_bad_feedback() -> None:
    pref = _sample_pref()
    assert pref.meta.adaptation is not None
    bad_adapt = pref.meta.adaptation.model_copy(
        update={
            "expected_weight_deltas": [WeightDeltaSpec(key="expected_progress", before=0.30, after=0.45)],
            "feedback_event": {"verdict": "edit"},  # invalid DecisionFeedback payload
        }
    )
    bad = replace(pref, meta=pref.meta.model_copy(update={"adaptation": bad_adapt}))
    errors = validate_scenario(bad)
    assert any("exceeds bound" in e for e in errors)
    assert any("DecisionFeedback schema" in e for e in errors)


def test_detects_bad_adaptation_flags_and_action_overlap() -> None:
    factual = _sample_factual()
    assert factual.meta.adaptation is not None
    bad_adapt = factual.meta.adaptation.model_copy(update={"expected_weights_change": True})
    bad = replace(
        factual,
        meta=factual.meta.model_copy(
            update={
                "adaptation": bad_adapt,
                "forbidden_actions": [ActionType.PROPOSE_USAGE_TERMS],
                "is_internal_synthetic": False,
                "not_official_arena": False,
            }
        ),
    )
    errors = validate_scenario(bad)
    assert any("weights change=False" in e for e in errors)
    assert any("acceptable and forbidden actions overlap" in e for e in errors)
    assert any("internal synthetic" in e for e in errors)


def test_detects_wrong_split_on_scenario() -> None:
    item = _sample_v1()
    bad = replace(item, meta=item.meta.model_copy(update={"split": Split.TEST}))
    assert any("split='dev'" in e for e in validate_scenario(bad))
