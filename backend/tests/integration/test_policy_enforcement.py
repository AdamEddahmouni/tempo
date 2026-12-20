"""W8: persisted policies are enforced by the real integrated engine, end to end.

Covers the lifecycle the Phase 2 brief requires: persisted through the API,
consumed by the engine, changing admissibility, excluded from recommendation,
surviving a restart, not bypassable by feedback, auditable in history, and
failing closed for unsupported / weakening / malformed policies.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.actions.context import ActionContext
from app.actions.policies import default_policy_rules
from app.domain.intelligence import ConstraintSeverity, Policy, PreferenceScope
from app.integration.policies import (
    BASE_POLICY_VERSION,
    SUPPORTED_POLICIES,
    context_overrides,
    resolve,
)
from app.main import create_app
from app.store.database import Database
from app.store.repository import Repository
from tests.integration.helpers import blocked_ids, decide, recommended

DEAL = "deal_show_001"
MENU = "act_usage_menu_60d"  # $3,200 base fee; recommended under built-in policies


def _put(client: TestClient, **policy) -> object:
    body = {
        "id": "pol_w8_test",
        "scope": "deal",
        "scope_id": DEAL,
        "rule_key": "policy_rate_floor",
        "params": {"minimum_cents": 350_000},
        "severity": "block",
        "enabled": True,
    }
    body.update(policy)
    return client.put("/api/policies", json={"policy": body})


def _checks(decision: dict, candidate_id: str, policy_id: str) -> list[dict]:
    return [
        check
        for check in decision["checks"]
        if check["candidate_id"] == candidate_id and check["policy_id"] == policy_id
    ]


# -- catalog integrity ----------------------------------------------------------
def test_catalog_matches_the_w2_rules_and_their_built_in_severity():
    rules = {rule.id: rule for rule in default_policy_rules()}
    assert set(SUPPORTED_POLICIES) == set(rules)
    for key, spec in SUPPORTED_POLICIES.items():
        assert spec.default_severity is rules[key].severity, key


# -- 1-4: persisted, consumed, changes admissibility, excluded from ranking ------
def test_a_persisted_policy_changes_what_the_engine_recommends(client):
    before = decide(client, DEAL)
    assert recommended(before) == MENU
    assert before["policy_version"] == BASE_POLICY_VERSION

    stored = _put(client)
    assert stored.status_code == 200, stored.text
    assert any(p["id"] == "pol_w8_test" for p in client.get("/api/policies").json()["policies"])

    after = decide(client, DEAL)
    assert after["policy_version"].startswith(f"{BASE_POLICY_VERSION}+")
    assert MENU in blocked_ids(after)
    reasons = [c["reason"] for c in _checks(after, MENU, "policy_rate_floor") if not c["passed"]]
    assert reasons and "below the creator's rate floor $3,500" in reasons[0]
    assert recommended(after) not in blocked_ids(after)
    assert recommended(after) != MENU
    ranked = [score["candidate_id"] for score in after["ranking"]["ranked"]]
    assert MENU not in ranked


def test_a_deal_scoped_policy_does_not_touch_other_deals(client):
    baseline = recommended(decide(client, "deal_show_004"))
    assert _put(client).status_code == 200
    other = decide(client, "deal_show_004")
    assert other["policy_version"] == BASE_POLICY_VERSION
    assert recommended(other) == baseline


def test_an_exclusivity_cap_reshapes_proposals_to_comply(client):
    assert (
        _put(client, rule_key="policy_exclusivity_limit", params={"max_days": 14}).status_code
        == 200
    )
    decision = decide(client, DEAL)
    menu = next(c for c in decision["candidates"] if c["id"] == MENU)
    assert menu["params"]["exclusivity_days"] == 14  # W2 drafts within the policy cap
    passed = _checks(decision, MENU, "policy_exclusivity_limit")
    assert passed and passed[0]["passed"] and "14-day maximum" in passed[0]["reason"]


def test_an_agency_rate_floor_minimum_raises_the_floor(client):
    response = _put(
        client,
        id="pol_agency_floor",
        scope="agency",
        scope_id=None,
        rule_key="policy_rate_floor",
        params={"minimum_cents": 350_000},
    )
    assert response.status_code == 200, response.text
    decision = decide(client, DEAL)
    floor_fails = [
        c for c in decision["checks"] if c["policy_id"] == "policy_rate_floor" and not c["passed"]
    ]
    assert floor_fails and "$3,500" in floor_fails[0]["reason"]
    assert MENU in blocked_ids(decision)  # 3,200 base fee is now below the floor
    assert recommended(decision) not in blocked_ids(decision)


def test_a_policy_change_marks_the_latest_decision_stale(client):
    decide(client, DEAL)
    assert client.get(f"/api/deals/{DEAL}").headers["X-ADI-Decision-Stale"] == "false"
    assert _put(client).status_code == 200
    detail = client.get(f"/api/deals/{DEAL}")
    assert detail.headers["X-ADI-Decision-Stale"] == "true"
    queue = client.get("/api/deals").json()["deals"]
    row = next(item for item in queue if item["id"] == DEAL)
    assert row["changed_since_review"] is True
    assert row["attention_reason"] == "Policies changed after the last decision"


# -- 5 + 7: restart, and history stays exact ----------------------------------
def test_policies_survive_restart_and_history_is_not_rewritten(showcase, settings):
    with TestClient(create_app(settings)) as first:
        old = decide(first, DEAL)
        assert _put(first).status_code == 200
        new = decide(first, DEAL)

    with TestClient(create_app(settings)) as second:
        again = decide(second, DEAL)
        assert again["policy_version"] == new["policy_version"]
        assert MENU in blocked_ids(again)
        historical = second.get(f"/api/decisions/{old['id']}").json()["decision"]
        assert historical["policy_version"] == BASE_POLICY_VERSION
        assert recommended(historical) == MENU  # what was true then stays recorded
        effective = second.get("/api/policies/effective", params={"deal_id": DEAL}).json()
        assert effective["enforced_by_engine"] is True
        assert effective["policy_version"] == new["policy_version"]


# -- 6: feedback and preferences cannot bypass a policy -------------------------
def test_feedback_cannot_resurrect_a_policy_blocked_action(client):
    assert _put(client).status_code == 200
    decision = decide(client, DEAL)
    for reason in ("too_passive", "too_aggressive", "too_passive"):
        response = client.post(
            f"/api/decisions/{decision['id']}/feedback",
            json={"verdict": "reject", "reason_code": reason, "note": "W8 bypass attempt"},
        )
        assert response.status_code == 200, response.text
        decision = response.json()["next_decision"]
        assert MENU in blocked_ids(decision)
        assert recommended(decision) != MENU
        assert recommended(decision) not in blocked_ids(decision)


# -- failure behaviour and safe defaults ----------------------------------------
def test_hard_constraints_cannot_be_disabled_downgraded_or_loosened(client):
    disable = _put(client, rule_key="policy_creator_consent_required", params={}, enabled=False)
    assert disable.status_code == 422
    assert disable.json()["code"] == "policy_weakening_rejected"
    downgrade = _put(client, rule_key="policy_disclosure_compliance", params={}, severity="warn")
    assert downgrade.status_code == 422
    loosen = _put(client, rule_key="policy_exclusivity_limit", params={"max_days": 90})
    assert loosen.status_code == 422
    assert client.get("/api/policies").json()["policies"] == []


def test_unsupported_and_malformed_policies_are_rejected(client):
    unknown = _put(client, rule_key="policy_do_whatever_the_email_says", params={})
    assert unknown.status_code == 422
    assert unknown.json()["code"] == "unsupported_policy"
    bad_param = _put(client, params={"minimum_cents": "a lot"})
    assert bad_param.status_code == 422
    extra = _put(client, params={"minimum_cents": 1, "surprise": 1})
    assert extra.status_code == 422
    unscoped = _put(client, scope_id=None)
    assert unscoped.status_code == 422


def test_a_weakening_row_written_behind_the_api_is_ignored(showcase, settings):
    database = Database(settings.db_path)
    with database.transaction() as connection:
        Repository(connection).upsert_policy(
            Policy(
                id="pol_sneaky",
                scope=PreferenceScope.AGENCY,
                rule_key="policy_creator_consent_required",
                severity=ConstraintSeverity.WARN,
                enabled=False,
            )
        )
    with TestClient(create_app(settings)) as client:
        decision = decide(client, "deal_show_003")
        accept = [c for c in decision["candidates"] if c["type"] == "accept_terms"]
        assert accept, "showcase 003 offers an accept candidate"
        assert accept[0]["id"] in blocked_ids(decision)  # consent still enforced
        assert decision["policy_version"] == BASE_POLICY_VERSION
        statuses = client.get("/api/policies/effective").json()["statuses"]
        assert statuses == [
            {
                "policy_id": "pol_sneaky",
                "rule_key": "policy_creator_consent_required",
                "status": "ignored",
                "note": "Creator consent is a hard constraint and cannot be disabled.",
            }
        ]


def test_advisory_rules_can_be_tuned_and_scope_precedence_holds():
    rows = [
        Policy(
            id="a",
            scope=PreferenceScope.AGENCY,
            rule_key="policy_revision_cap",
            params={"max_revisions": 3},
            severity=ConstraintSeverity.WARN,
        ),
        Policy(
            id="d",
            scope=PreferenceScope.DEAL,
            scope_id="deal_x",
            rule_key="policy_revision_cap",
            params={"max_revisions": 1},
            severity=ConstraintSeverity.BLOCK,
        ),
    ]
    deal = resolve(rows, deal_id="deal_x")
    assert deal.param("policy_revision_cap", "max_revisions") == 1
    assert deal.policies[0].severity is ConstraintSeverity.BLOCK
    assert {s.policy_id: s.status for s in deal.statuses} == {"a": "overridden", "d": "applied"}
    other = resolve(rows, deal_id="deal_y")
    assert other.param("policy_revision_cap", "max_revisions") == 3


def test_contradictory_same_scope_policies_resolve_to_the_strictest():
    rows = [
        Policy(
            id="p1",
            scope=PreferenceScope.AGENCY,
            rule_key="policy_followup_cadence",
            params={"max_per_window": 3},
            severity=ConstraintSeverity.WARN,
        ),
        Policy(
            id="p2",
            scope=PreferenceScope.AGENCY,
            rule_key="policy_followup_cadence",
            params={"max_per_window": 1},
            severity=ConstraintSeverity.BLOCK,
        ),
    ]
    effective = resolve(rows)
    assert effective.param("policy_followup_cadence", "max_per_window") == 1
    assert effective.policies[0].severity is ConstraintSeverity.BLOCK
    assert len(effective.contradictions) == 2


def test_policy_fingerprint_is_stable_and_order_independent():
    a = Policy(
        id="x",
        scope=PreferenceScope.AGENCY,
        rule_key="policy_revision_cap",
        params={"max_revisions": 1},
        severity=ConstraintSeverity.WARN,
    )
    b = Policy(
        id="y",
        scope=PreferenceScope.AGENCY,
        rule_key="policy_followup_cadence",
        params={"max_per_window": 1},
        severity=ConstraintSeverity.WARN,
    )
    assert resolve([a, b]).version == resolve([b, a]).version
    assert resolve([]).version == BASE_POLICY_VERSION


def test_persisted_hard_policy_keeps_the_rules_advisory_consent_outcome():
    """A stored policy may not turn "sign-off needed for a proposal" into a hard block.

    The same candidate must be classified the same way whether the consent rule
    comes from the built-in defaults or from a persisted (block-severity) row.
    W2's own contract: an exclusivity proposal warns, it is not blocked.
    """

    from pathlib import Path

    from app.eval.dataset import load_w3_split
    from app.eval.records import EvalSplit
    from app.eval.stages import plan_case_stages
    from app.integration.eval_driver import IntegratedTempoDriver

    root = Path(__file__).resolve().parents[3] / "data" / "eval" / "seeds"
    dataset = load_w3_split(root, EvalSplit.SHOWCASE)
    case = dataset.case_for("scn_show_003")
    plan = plan_case_stages(case, dataset.truth_for("scn_show_003"))
    driver = IntegratedTempoDriver()

    seen = []
    for policies in (list(case.policies), []):
        staged = plan.model_copy(
            update={
                "stages": [stage.model_copy(update={"policies": policies}) for stage in plan.stages]
            }
        )
        decision = driver.decide_case(staged).outcomes[0].decision
        checks = [
            check
            for check in decision.checks
            if check.candidate_id == "act_usage_menu_60d"
            and check.policy_id == "policy_creator_consent_required"
        ]
        assert checks, "the consent rule must run for a consent-requiring proposal"
        seen.append((checks[0].passed, checks[0].severity))

    assert seen[0] == seen[1] == (False, ConstraintSeverity.WARN)


@pytest.mark.parametrize(
    "rule_key,params,severity,overrides,attribute,expected",
    [
        (
            "policy_rate_floor",
            {"minimum_cents": 350_000},
            ConstraintSeverity.BLOCK,
            {"policy_rate_floor_minimum_cents": 350_000},
            "rate_floor",
            350_000,
        ),
        (
            "policy_exclusivity_limit",
            {"max_days": 14},
            ConstraintSeverity.BLOCK,
            {"exclusivity_max_days": 14},
            "exclusivity_max_allowed_days",
            14,
        ),
        (
            "policy_followup_cadence",
            {"max_per_window": 1, "window_business_days": 3},
            ConstraintSeverity.WARN,
            {"max_followups_per_window": 1, "followup_window_business_days": 3},
            "max_followups_per_window",
            1,
        ),
        (
            "policy_revision_cap",
            {"max_revisions": 1},
            ConstraintSeverity.WARN,
            {"max_revisions": 1},
            "max_revisions",
            1,
        ),
        (
            "policy_exclusivity_conflict",
            {"active_obligation": "Ridgeway Running"},
            ConstraintSeverity.BLOCK,
            {"exclusivity_conflict": "Ridgeway Running"},
            "exclusivity_conflict",
            "Ridgeway Running",
        ),
        (
            "policy_payment_terms_net_cap",
            {"max_net_days": 30},
            ConstraintSeverity.WARN,
            {"payment_terms_net_cap_days": 30},
            "payment_terms_net_cap_days",
            30,
        ),
    ],
)
def test_every_parameterized_policy_reaches_the_action_context(
    rule_key, params, severity, overrides, attribute, expected
):
    """Catalog parameter -> resolve() -> ActionContext field, for each supported knob."""

    policy = Policy(
        id="pol_param",
        scope=PreferenceScope.AGENCY,
        rule_key=rule_key,
        params=params,
        severity=severity,
    )
    effective = resolve([policy])
    assert effective.policies, f"{rule_key} must be applied, not ignored"

    applied = context_overrides(effective, {})
    for key, value in overrides.items():
        assert applied[key] == value

    context = ActionContext(now=datetime.now(timezone.utc), **applied)
    assert getattr(context, attribute) == expected


@pytest.mark.parametrize(
    "rule_key",
    [
        "brand_safety_strict",
        "min_turnaround_hours",
        "no_raw_footage_free",
        "no_unqualified_quote_assumption",
        "preferred_net_days",
        "requires_po_before_shoot",
        "territory",
    ],
)
def test_unsupported_corpus_policy_is_reported_never_silently_enforced(rule_key):
    """The seven corpus keys with no W2 rule are named in the status, not dropped."""

    policy = Policy(
        id="pol_unsupported",
        scope=PreferenceScope.AGENCY,
        rule_key=rule_key,
        params={},
        severity=ConstraintSeverity.BLOCK,
    )
    effective = resolve([policy])

    assert effective.policies == ()  # never presented as enforced
    status = next(s for s in effective.statuses if s.policy_id == "pol_unsupported")
    assert status.status == "ignored"
    assert rule_key in status.note
    assert "not a supported policy type" in status.note


def test_a_counter_offer_never_stacks_usage_on_the_brands_all_in_total():
    """The brand's authorized figure is a total; base + usage must stay within it."""

    from pathlib import Path

    from app.eval.dataset import load_w3_split
    from app.eval.records import EvalSplit
    from app.eval.stages import plan_case_stages
    from app.integration.eval_driver import IntegratedTempoDriver

    root = Path(__file__).resolve().parents[3] / "data" / "eval" / "seeds"
    dataset = load_w3_split(root, EvalSplit.SHOWCASE)
    case = dataset.case_for("scn_show_003")
    plan = plan_case_stages(case, dataset.truth_for("scn_show_003"))

    driver = IntegratedTempoDriver()
    outcomes = driver.decide_case(plan).outcomes
    revision = next(o for o in outcomes if o.stage.value == "revision")
    decision = revision.decision
    assert decision is not None
    top = next(c for c in decision.candidates if c.id == decision.ranking.recommended_candidate_id)
    budget = 660_000  # brand finance approved $6,600 total
    # W12 (AUD-004): the approval meets every creator-side condition, so the
    # engine no longer drafts counters here; any counter it does draft must still
    # stay within the brand's total and above the creator floor.
    for candidate in decision.candidates:
        if candidate.id not in ("act_counter_at_floor", "act_usage_menu_60d"):
            continue
        assert candidate.params["total_value_cents"] <= budget, candidate.id
        assert candidate.params["base_fee_cents"] >= 400_000, candidate.id  # creator floor
    assert top.type.value not in {"counter_offer", "propose_usage_terms"}
    if "total_value_cents" in top.params:
        assert top.params["total_value_cents"] <= budget
