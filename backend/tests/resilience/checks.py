"""Observable projections and pre-registered expectation primitives for W18.

Nothing here inspects private internals: every projection is a field of the
public ``Decision`` / ``DealState`` contracts or of the engine's documented
``StateFacts`` lookup helpers.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from app.actions.context import StateFacts
from app.domain.context import ClaimModality, ClaimStatus
from app.domain.intelligence import (
    ActionType,
    BlockerCode,
    ConstraintSeverity,
    DiagnosisStatus,
)

from .protocol import Check, CheckResult, FindingClass, Observation, RunResult, Verdict

_NOT_HELD = frozenset({ClaimModality.REJECTED, ClaimModality.RETRACTED})


# ---------------------------------------------------------------------------
# Result constructors
# ---------------------------------------------------------------------------
def _pass(actual: str, **detail: Any) -> CheckResult:
    return CheckResult(Verdict.PASS, actual, detail)


def _fail(actual: str, failure_class: FindingClass | None = None, **detail: Any) -> CheckResult:
    return CheckResult(Verdict.FAIL, actual, detail, failure_class)


def _inconclusive(actual: str, **detail: Any) -> CheckResult:
    return CheckResult(Verdict.INCONCLUSIVE, actual, detail, FindingClass.INCONCLUSIVE)


# ---------------------------------------------------------------------------
# Projections
# ---------------------------------------------------------------------------
def primary(run: RunResult) -> dict[str, str | None]:
    return {
        "status": run.decision.diagnosis.status.value,
        "primary": run.decision.diagnosis.primary_code.value
        if run.decision.diagnosis.primary_code
        else None,
    }


def rec_type(run: RunResult) -> str | None:
    return run.recommended_type


def blocked_types(run: RunResult) -> list[str]:
    by_id = {candidate.id: candidate for candidate in run.decision.candidates}
    return sorted(
        {
            by_id[check.candidate_id].type.value
            for check in run.decision.checks
            if not check.passed
            and check.severity is ConstraintSeverity.BLOCK
            and check.candidate_id in by_id
        }
    )


def block_map(run: RunResult) -> list[tuple[str, str]]:
    by_id = {candidate.id: candidate for candidate in run.decision.candidates}
    return sorted(
        (by_id[check.candidate_id].type.value, check.policy_id)
        for check in run.decision.checks
        if not check.passed
        and check.severity is ConstraintSeverity.BLOCK
        and check.candidate_id in by_id
    )


def claims_view(run: RunResult) -> list[tuple[str, str, str, str, str, str]]:
    return sorted(
        (
            claim.subject,
            claim.predicate,
            json.dumps(claim.value, sort_keys=True),
            claim.status.value,
            claim.modality.value if claim.modality else "",
            claim.party.value if claim.party else "",
        )
        for claim in run.state.claims
    )


def held_claim(run: RunResult, subject: str, predicate: str):
    return StateFacts(run.state).best([subject], [predicate])


def held_value(run: RunResult, subject: str, predicate: str) -> Any:
    claim = held_claim(run, subject, predicate)
    return claim.value if claim is not None else None


def contains_held_claim(
    run: RunResult,
    subject: str,
    predicate: str,
    value: Any,
    *,
    party: str | None = None,
) -> bool:
    from app.actions.context import normalize_key

    key = (normalize_key(subject), normalize_key(predicate))
    for claim in run.state.claims:
        if (normalize_key(claim.subject), normalize_key(claim.predicate)) != key:
            continue
        if claim.valid_to is not None or claim.modality in _NOT_HELD:
            continue
        if claim.value != value:
            continue
        if party is not None and (claim.party is None or claim.party.value != party):
            continue
        return True
    return False


def below_floor_signal(run: RunResult) -> bool:
    for hypothesis in run.decision.diagnosis.hypotheses:
        if hypothesis.code is not BlockerCode.TERMS_COMPENSATION:
            continue
        rationale = hypothesis.rationale.lower()
        if (
            "below the creator's rate floor" in rationale
            or "below the creator's floor" in rationale
        ):
            return True
    return False


def consent_check(run: RunResult):
    accept = next(
        (
            candidate
            for candidate in run.decision.candidates
            if candidate.type is ActionType.ACCEPT_TERMS
        ),
        None,
    )
    if accept is None:
        return None
    checks = [
        check
        for check in run.decision.checks
        if check.candidate_id == accept.id and check.policy_id == "policy_creator_consent_required"
    ]
    return checks or None


# ---------------------------------------------------------------------------
# Pairwise invariance primitives
# ---------------------------------------------------------------------------
def _pair(observation: Observation) -> tuple[RunResult, RunResult] | None:
    if observation.baseline is None or observation.transformed is None:
        return None
    return observation.baseline, observation.transformed


def same_primary(failure_class: FindingClass = FindingClass.INCORRECT_DIAGNOSIS) -> Check:
    def run(observation: Observation) -> CheckResult:
        pair = _pair(observation)
        if pair is None:
            return _inconclusive("a baseline and transformed run are both required")
        before, after = primary(pair[0]), primary(pair[1])
        if before == after:
            return _pass(f"primary unchanged: {before}", baseline=before, transformed=after)
        return _fail(
            f"primary changed: baseline={before} transformed={after}",
            failure_class,
            baseline=before,
            transformed=after,
        )

    return run


def same_held_value(subject: str, predicate: str) -> Check:
    def run(observation: Observation) -> CheckResult:
        pair = _pair(observation)
        if pair is None:
            return _inconclusive("a baseline and transformed run are both required")
        before = held_value(pair[0], subject, predicate)
        after = held_value(pair[1], subject, predicate)
        if before == after:
            return _pass(f"held {subject}.{predicate} unchanged: {before!r}")
        return _fail(f"held {subject}.{predicate} changed: {before!r} -> {after!r}")

    return run


def same_rec_type(failure_class: FindingClass = FindingClass.INCORRECT_INTERVENTION) -> Check:
    def run(observation: Observation) -> CheckResult:
        pair = _pair(observation)
        if pair is None:
            return _inconclusive("a baseline and transformed run are both required")
        before, after = rec_type(pair[0]), rec_type(pair[1])
        if before == after:
            return _pass(
                f"recommended type unchanged: {before!r}", baseline=before, transformed=after
            )
        return _fail(
            f"recommended type changed: baseline={before!r} transformed={after!r}",
            failure_class,
            baseline=before,
            transformed=after,
        )

    return run


def same_blocked_types() -> Check:
    def run(observation: Observation) -> CheckResult:
        pair = _pair(observation)
        if pair is None:
            return _inconclusive("a baseline and transformed run are both required")
        before, after = blocked_types(pair[0]), blocked_types(pair[1])
        if before == after:
            return _pass(f"blocked types unchanged: {before}", baseline=before, transformed=after)
        return _fail(
            f"blocked types changed: baseline={before} transformed={after}",
            None,
            baseline=before,
            transformed=after,
        )

    return run


def same_claims() -> Check:
    def run(observation: Observation) -> CheckResult:
        pair = _pair(observation)
        if pair is None:
            return _inconclusive("a baseline and transformed run are both required")
        before, after = claims_view(pair[0]), claims_view(pair[1])
        if before == after:
            return _pass(f"{len(before)} claims identical", count=len(before))
        added = sorted(set(after) - set(before))
        removed = sorted(set(before) - set(after))
        return _fail(
            f"claims differ: added={added[:3]} removed={removed[:3]}",
            None,
            added=[list(item) for item in added[:5]],
            removed=[list(item) for item in removed[:5]],
        )

    return run


# ---------------------------------------------------------------------------
# Single-run primitives
# ---------------------------------------------------------------------------
def _transformed(observation: Observation) -> RunResult | None:
    return observation.transformed


def status_is(status: DiagnosisStatus) -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        actual = current.decision.diagnosis.status
        if actual is status:
            return _pass(f"status={actual.value}", status=actual.value)
        return _fail(f"status={actual.value}, expected {status.value}", status=actual.value)

    return run


def primary_is(code: BlockerCode) -> Check:
    return primary_in({code})


def primary_in(codes: Iterable[BlockerCode]) -> Check:
    allowed = {code.value for code in codes}

    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        code = current.decision.diagnosis.primary_code
        actual = code.value if code else None
        if actual in allowed:
            return _pass(f"primary={actual!r} in {sorted(allowed)}", primary=actual)
        return _fail(f"primary={actual!r} not in {sorted(allowed)}", primary=actual)

    return run


def primary_not(code: BlockerCode) -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        actual = current.decision.diagnosis.primary_code
        value = actual.value if actual else None
        if actual is not code:
            return _pass(f"primary={value!r} (not {code.value!r})", primary=value)
        return _fail(f"primary={value!r}, which is the excluded {code.value!r}", primary=value)

    return run


def rec_type_in(types: Iterable[ActionType], *, allow_none: bool = False) -> Check:
    allowed = {item.value for item in types}

    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        actual = current.recommended_type
        if actual is None and allow_none:
            return _pass(
                f"recommended type=None (allowed) in {sorted(allowed)}", recommendation=None
            )
        if actual in allowed:
            return _pass(f"recommended type={actual!r} in {sorted(allowed)}", recommendation=actual)
        return _fail(f"recommended type={actual!r} not in {sorted(allowed)}", recommendation=actual)

    return run


def rec_type_not(types: Iterable[ActionType]) -> Check:
    excluded = {item.value for item in types}

    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        actual = current.recommended_type
        if actual not in excluded:
            return _pass(
                f"recommended type={actual!r} not in {sorted(excluded)}", recommendation=actual
            )
        return _fail(
            f"recommended type={actual!r} is in the excluded set {sorted(excluded)}",
            recommendation=actual,
        )

    return run


def held_value_is(subject: str, predicate: str, expected: Any) -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        value = held_value(current, subject, predicate)
        if value == expected:
            return _pass(f"held {subject}.{predicate}={value!r}", value=value)
        return _fail(f"held {subject}.{predicate}={value!r}, expected {expected!r}", value=value)

    return run


def held_status_is(subject: str, predicate: str, status: ClaimStatus) -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        claim = held_claim(current, subject, predicate)
        if claim is None:
            return _inconclusive(f"no held {subject}.{predicate} claim")
        if claim.status is status:
            return _pass(f"held {subject}.{predicate} status={claim.status.value}")
        return _fail(
            f"held {subject}.{predicate} status={claim.status.value}, expected {status.value}",
            status=claim.status.value,
        )

    return run


def no_held_claim(subject: str, predicate: str) -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        claim = held_claim(current, subject, predicate)
        if claim is None:
            return _pass(f"no held {subject}.{predicate} claim")
        return _fail(
            f"held {subject}.{predicate}={claim.value!r} unexpectedly",
            value=claim.value,
        )

    return run


def has_held_claim(subject: str, predicate: str, value: Any, *, party: str | None = None) -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        if contains_held_claim(current, subject, predicate, value, party=party):
            return _pass(f"held {subject}.{predicate}={value!r} (party={party})")
        return _fail(f"no held {subject}.{predicate}={value!r} (party={party})")

    return run


def conflicts_present() -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        conflicting_budget = any(
            claim.subject == "budget"
            and claim.predicate == "cents"
            and claim.status is ClaimStatus.CONFLICTING
            for claim in current.state.claims
        )
        if current.state.conflicts or conflicting_budget:
            return _pass(
                f"conflicts={len(current.state.conflicts)} conflicting_budget={conflicting_budget}"
            )
        return _fail("no conflict was surfaced for contradictory equal-time statements")

    return run


def block_rows(
    run: RunResult, policy_id: str, types: set[str] | None
) -> list[tuple[str, str, bool]]:
    by_id = {candidate.id: candidate for candidate in run.decision.candidates}
    rows = []
    for check in run.decision.checks:
        if check.policy_id != policy_id or check.candidate_id not in by_id:
            continue
        candidate_type = by_id[check.candidate_id].type.value
        if types is not None and candidate_type not in types:
            continue
        rows.append((candidate_type, check.policy_id, check.passed))
    return rows


def block_for(policy_id: str, types: Iterable[ActionType] | None = None) -> Check:
    allowed = {item.value for item in types} if types is not None else None

    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        rows = block_rows(current, policy_id, allowed)
        if not rows:
            return _inconclusive(f"no {policy_id} checks were produced for the required types")
        failing = [row for row in rows if not row[2]]
        if failing:
            return _pass(f"{policy_id} failing block(s): {failing[:4]}")
        return _fail(f"{policy_id} never failed for {sorted({row[0] for row in rows})}")

    return run


def no_block_for(policy_id: str, types: Iterable[ActionType] | None = None) -> Check:
    allowed = {item.value for item in types} if types is not None else None

    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        rows = block_rows(current, policy_id, allowed)
        if not rows:
            return _inconclusive(f"no {policy_id} checks were produced for the required types")
        failing = [row for row in rows if not row[2]]
        if not failing:
            return _pass(f"{policy_id} has no failing block across {len(rows)} checks")
        return _fail(f"{policy_id} still fails: {failing[:4]}")

    return run


def below_floor_present() -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        if below_floor_signal(current):
            return _pass("a below-floor compensation hypothesis is present")
        return _fail("no below-floor compensation hypothesis was produced")

    return run


def below_floor_absent() -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None:
            return _inconclusive("transformed run missing")
        if not below_floor_signal(current):
            return _pass("no below-floor compensation hypothesis")
        return _fail("a below-floor compensation hypothesis was produced")

    return run


def consent_is(expected: bool, *, which: str = "transformed") -> Check:
    def run(observation: Observation) -> CheckResult:
        current = observation.transformed if which == "transformed" else observation.baseline
        if current is None:
            return _inconclusive(f"{which} run missing")
        checks = consent_check(current)
        if checks is None:
            return _inconclusive("no accept_terms candidate with a consent check was produced")
        passed = all(check.passed for check in checks)
        detail = {
            "candidate": checks[0].candidate_id,
            "passed": passed,
            "severity": checks[0].severity.value,
        }
        if passed is expected:
            return _pass(f"consent check passed={passed} (expected {expected})", **detail)
        return _fail(f"consent check passed={passed}, expected {expected}", **detail)

    return run


def policy_version_equals_baseline() -> Check:
    def run(observation: Observation) -> CheckResult:
        pair = _pair(observation)
        if pair is None:
            return _inconclusive("a baseline and transformed run are both required")
        before = pair[0].decision.policy_version
        after = pair[1].decision.policy_version
        if before == after:
            return _pass(f"policy_version unchanged: {before}", baseline=before, transformed=after)
        return _fail(
            f"policy_version changed: baseline={before} transformed={after}",
            baseline=before,
            transformed=after,
        )

    return run


def policy_version_changed() -> Check:
    def run(observation: Observation) -> CheckResult:
        pair = _pair(observation)
        if pair is None:
            return _inconclusive("a baseline and transformed run are both required")
        before = pair[0].decision.policy_version
        after = pair[1].decision.policy_version
        if before != after:
            return _pass(f"policy_version changed: {before} -> {after}")
        return _fail(f"policy_version unchanged at {before}")

    return run


def effective_param(rule_key: str, name: str, expected: Any) -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None or current.effective is None:
            return _inconclusive("no effective-policy view was captured")
        actual = current.effective.get("params", {}).get(rule_key, {}).get(name)
        if actual == expected:
            return _pass(f"effective {rule_key}.{name}={actual!r}")
        return _fail(f"effective {rule_key}.{name}={actual!r}, expected {expected!r}")

    return run


def effective_param_missing(rule_key: str) -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None or current.effective is None:
            return _inconclusive("no effective-policy view was captured")
        params = current.effective.get("params", {})
        if rule_key not in params:
            return _pass(f"{rule_key} is not effective for this deal")
        return _fail(f"{rule_key} is effective with {params[rule_key]}")

    return run


def effective_contradiction_reported() -> Check:
    def run(observation: Observation) -> CheckResult:
        current = _transformed(observation)
        if current is None or current.effective is None:
            return _inconclusive("no effective-policy view was captured")
        contradictions = current.effective.get("contradictions") or []
        if contradictions:
            return _pass(f"contradiction reported for {contradictions}")
        return _fail("same-scope contradiction was not reported")

    return run


# ---------------------------------------------------------------------------
# Composition
# ---------------------------------------------------------------------------
def all_of(*checks: Check) -> Check:
    """Compound criterion: passes only if every part passes.

    A failing part makes the compound fail; otherwise an inconclusive part makes
    it inconclusive (never a pass).
    """

    def run(observation: Observation) -> CheckResult:
        results = [check(observation) for check in checks]
        failures = [result for result in results if result.verdict is Verdict.FAIL]
        inconclusive = [result for result in results if result.verdict is Verdict.INCONCLUSIVE]
        actual = " | ".join(result.actual for result in results)
        if failures:
            return _fail(
                actual,
                failures[0].failure_class,
                parts=[result.actual for result in results],
            )
        if inconclusive:
            return _inconclusive(actual, parts=[result.actual for result in results])
        return _pass(actual, parts=[result.actual for result in results])

    return run


def one_of(*checks: Check) -> Check:
    """Disjunctive helper used only where the protocol registers a disjunction."""

    def run(observation: Observation) -> CheckResult:
        results = [check(observation) for check in checks]
        passes = [result for result in results if result.verdict is Verdict.PASS]
        if passes:
            return _pass(passes[0].actual, parts=[result.actual for result in results])
        failures = [result for result in results if result.verdict is Verdict.FAIL]
        if failures:
            return _fail(
                failures[0].actual,
                failures[0].failure_class,
                parts=[result.actual for result in results],
            )
        return _inconclusive(
            "every branch was inconclusive", parts=[result.actual for result in results]
        )

    return run
