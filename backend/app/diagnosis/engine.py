"""Blocker diagnosis: rules -> hypotheses -> causal roles -> abstention.

Confidence is a transparent heuristic (documented below), not a calibrated
probability:

    raw = 0.35 + 0.15 * min(3, distinct supporting events)
              + 0.10 if any supporting claim has governing/executed authority
              + 0.05 if a creator-profile preference is violated
              - 0.15 if every supporting claim is hearsay
    confidence = min(0.95, raw * strength)          strength in {1.0, 0.85, 0.65}

A primary blocker needs confidence >= 0.5 and at least one direct (non-hearsay,
verified/conflicting) supporting claim. Otherwise the engine abstains.
Silence is only ever a symptom unless nothing explains it, in which case the
engine reports insufficient evidence rather than inventing a cause.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.context import compat
from app.diagnosis.llm import llm_hypotheses_with_diagnostics
from app.diagnosis.rules import (
    APPROVAL,
    BUDGET,
    COMP,
    CONFLICT,
    EXCL,
    EXPLICIT_REJECTION,
    LEGAL,
    MISSING,
    PAYMENT,
    SCHED,
    SILENCE,
    USAGE,
    Signal,
    run_rules,
)
from app.diagnosis.view import StateView
from app.domain.context import DealState
from app.domain.intelligence import BlockerHypothesis, DiagnosisResult, DiagnosisStatus
from app.interfaces.llm import LLMClient
from app.observability import ROLE_DIAGNOSE, new_stage

PRIMARY_FLOOR = 0.5
LIST_FLOOR = 0.3
LLM_CONFIDENCE_CAP = 0.45

# Tie-break order between equally confident roots (documented, not learned).
_PRIORITY = [
    EXPLICIT_REJECTION,
    CONFLICT,
    APPROVAL,
    PAYMENT,
    BUDGET,
    COMP,
    USAGE,
    EXCL,
    LEGAL,
    SCHED,
    MISSING,
    SILENCE,
]
_SUBSTANTIVE = {USAGE, EXCL, COMP, LEGAL, BUDGET, PAYMENT, SCHED, APPROVAL, CONFLICT}

ROOT = "root_cause"
INTERACTING = "interacting_root"
SECONDARY = "secondary_consequence"
SYMPTOM = "symptom"
CONTRIBUTING = "contributing_factor"
UNKNOWN_ROLE = "unknown_insufficient_evidence"
TERMINAL = "terminal_non_stall"


@dataclass
class Hypothesis:
    code: str
    confidence: float
    signals: list[Signal]
    role: str = ROOT
    sub_code: str | None = None
    source: str = "rules"
    rationale: str = ""


@dataclass
class DiagnosisReport:
    """W1-internal diagnosis with the reasoning that produced the contract result."""

    result: DiagnosisResult
    hypotheses: list[Hypothesis]
    outcome: str  # diagnosed | healthy_wait | terminal | insufficient_evidence
    abstention_reason: str | None = None
    notes: list[str] = field(default_factory=list)
    degraded_reasons: list[str] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)


def _confidence(view: StateView, signals: list[Signal]) -> float:
    claims = [c for s in signals for c in s.claims]
    events = {ref.event_id for c in claims for ref in c.evidence}
    if any(c.evidence == [] for c in claims):  # structured records count as one source
        events.add("__record__")
    raw = 0.35 + 0.15 * min(3, len(events))
    if any(view.rank(c) >= 3 and view.party(c) != "system" for c in claims if c.evidence):
        raw += 0.10
    if any(s.pref_violation for s in signals):
        raw += 0.05
    if claims and all(view.modality(c) == "hearsay_relay" for c in claims if c.evidence):
        raw -= 0.15
    strength = max(s.weight for s in signals)
    if len({s.tag for s in signals}) > 1:
        strength = min(1.0, strength + 0.05)
    return round(min(0.95, raw * strength), 3)


class DiagnosisEngine:
    def __init__(self, llm: LLMClient | None = None) -> None:
        self._llm = llm

    def diagnose(self, state: DealState, *, use_llm: bool = False) -> DiagnosisReport:
        view = StateView(state)
        signals = run_rules(view)
        notes: list[str] = []
        degraded: list[str] = []
        diagnose_diag = new_stage(ROLE_DIAGNOSE, requested=bool(use_llm))

        grouped: dict[str, list[Signal]] = {}
        for s in signals:
            grouped.setdefault(s.code, []).append(s)
        hyps = [
            Hypothesis(
                code=code,
                confidence=_confidence(view, sigs),
                signals=sigs,
                sub_code=next((s.sub_code for s in sigs if s.sub_code), None),
            )
            for code, sigs in grouped.items()
        ]
        known = {h.code for h in hyps}
        # Model-only suggestions stay in a separate list until they are stored on
        # the report. They never enter rule hypotheses or any control-flow branch
        # (terminal, healthy wait, root selection, abstention).
        model_hyps: list[Hypothesis] = []
        if use_llm and self._llm is not None:
            extra, why, diagnose_diag = llm_hypotheses_with_diagnostics(
                self._llm,
                state,
                view,
                cap=LLM_CONFIDENCE_CAP,
                existing_codes=known,
            )
            degraded.extend(why)
            added_codes: list[str] = []
            for code, conf, rationale, evidence_claims in extra:
                if code in known:
                    diagnose_diag["duplicates"] = int(diagnose_diag.get("duplicates", 0)) + 1
                    continue  # rules already cover it; the model never overrides rule confidence
                model_hyps.append(
                    Hypothesis(
                        code=code,
                        confidence=conf,
                        signals=[Signal(code, 0.0, evidence_claims, rationale, "llm_hypothesis")],
                        source="llm",
                        rationale=rationale,
                        role=UNKNOWN_ROLE,
                    )
                )
                added_codes.append(code)
                notes.append(
                    f"model suggested {code} as unconfirmed; recorded in notes only, "
                    "not emitted as a diagnosed blocker"
                )
            diagnose_diag["accepted"] = len(added_codes)
            diagnose_diag["model_unconfirmed"] = len(added_codes)
            if added_codes:
                diagnose_diag["notes"].append("model_unconfirmed_codes:" + ",".join(added_codes))
        elif use_llm:
            diagnose_diag["fallback"] = True
            diagnose_diag["degraded_reason"] = "llm_not_configured"
            degraded.append("llm_not_configured")
        else:
            diagnose_diag["requested"] = False
            diagnose_diag["fallback"] = True
            diagnose_diag["degraded_reason"] = "llm_not_requested"
        diagnostics = {ROLE_DIAGNOSE: diagnose_diag}

        # ---- terminal: an explicit rejection ends the stall analysis
        rejection = next((h for h in hyps if h.code == EXPLICIT_REJECTION), None)
        if rejection is not None:
            rejection.role = TERMINAL
            rejection.confidence = max(rejection.confidence, 0.75)
            for h in hyps:
                if h is not rejection:
                    h.role = CONTRIBUTING
                    h.confidence = min(h.confidence, rejection.confidence - 0.05)
            return self._finish(
                state,
                view,
                hyps,
                "terminal",
                None,
                notes,
                degraded,
                diagnostics=diagnostics,
                model_only=model_hyps,
            )

        # ---- causal roles
        substantive = [h for h in hyps if h.code in _SUBSTANTIVE and h.source == "rules"]
        roots = [
            h for h in substantive if h.confidence >= PRIMARY_FLOOR and self._has_direct(view, h)
        ]
        codes = {h.code for h in roots}
        for h in hyps:
            if h.code == SILENCE:
                h.role = SYMPTOM
            elif h.code == MISSING:
                if h.confidence >= PRIMARY_FLOOR and self._has_direct(view, h):
                    h.role = ROOT
                else:
                    h.role = CONTRIBUTING if roots else ROOT
            elif (
                h.code == SCHED
                and PAYMENT in codes
                or h.code == COMP
                and LEGAL in codes
                and all(s.derived_from == "contract" for s in h.signals)
            ):
                h.role = SECONDARY
            elif h in roots:
                h.role = ROOT
            else:
                h.role = CONTRIBUTING
        true_roots = [h for h in roots if h.role == ROOT]
        if len(true_roots) > 1:
            for h in true_roots:
                h.role = INTERACTING
        top_root = max((h.confidence for h in roots), default=0.0)
        for h in hyps:
            if h.role == SYMPTOM and top_root:
                h.confidence = min(h.confidence, round(top_root - 0.05, 3), 0.45)
            elif h.role in (SECONDARY, CONTRIBUTING) and top_root:
                h.confidence = min(h.confidence, round(top_root - 0.01, 3))

        missing = next((h for h in hyps if h.code == MISSING and h.role == ROOT), None)
        if (
            missing is not None
            and missing.confidence >= PRIMARY_FLOOR
            and self._has_direct(view, missing)
        ):
            roots.append(missing)

        # ---- healthy wait: a committed future date (or an approved
        # countersignature queue) and nothing substantive blocking
        commitments = view.future_commitments()
        administrative_wait = view.administrative_signing_wait()
        if (commitments or administrative_wait) and not roots:
            for h in hyps:
                if h.code == SILENCE:
                    h.role = SYMPTOM
                    h.confidence = min(h.confidence, 0.3)
            if commitments:
                notes.append(
                    "counterparty committed to a future date: "
                    + ", ".join(f"{c.subject}.{c.predicate}={c.value}" for c in commitments)
                )
            else:
                notes.append("terms are approved and the remaining step is administrative signing")
            return self._finish(
                state,
                view,
                hyps,
                "healthy_wait",
                None,
                notes,
                degraded,
                diagnostics=diagnostics,
                model_only=model_hyps,
            )

        if not roots:
            reason = self._abstention_reason(view, hyps)
            for h in hyps:
                h.confidence = min(h.confidence, PRIMARY_FLOOR - 0.01)
            return self._finish(
                state,
                view,
                hyps,
                "insufficient_evidence",
                reason,
                notes,
                degraded,
                diagnostics=diagnostics,
                model_only=model_hyps,
            )

        return self._finish(
            state,
            view,
            hyps,
            "diagnosed",
            None,
            notes,
            degraded,
            diagnostics=diagnostics,
            model_only=model_hyps,
        )

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _has_direct(view: StateView, h: Hypothesis) -> bool:
        """At least one supporting claim is first-hand, verified event evidence."""
        return any(view.direct(c) for s in h.signals for c in s.claims if c.evidence)

    @staticmethod
    def _abstention_reason(view: StateView, hyps: list[Hypothesis]) -> str:
        if view.find("pause", "unexplained"):
            return "the counterparty paused without stating a reason"
        if any(h.code == SILENCE for h in hyps):
            return "silence is observed but nothing in the evidence explains its cause"
        evidenced = [c for h in hyps for s in h.signals for c in s.claims if c.evidence]
        if evidenced and all(view.modality(c) == "hearsay_relay" for c in evidenced):
            return "the only evidence is second-hand (hearsay)"
        if not [
            c
            for c in view.claims
            if c.subject not in ("creator_preference", "creator_profile", "security")
        ]:
            return "the history contains no verifiable negotiation facts"
        return "no blocker reaches the evidence threshold"

    def _finish(
        self,
        state: DealState,
        view: StateView,
        hyps: list[Hypothesis],
        outcome: str,
        abstention: str | None,
        notes: list[str],
        degraded: list[str],
        *,
        diagnostics: dict | None = None,
        model_only: list[Hypothesis] | None = None,
    ) -> DiagnosisReport:
        kept = [h for h in hyps if h.confidence >= LIST_FLOOR or h.role in (TERMINAL,)]
        kept.sort(
            key=lambda h: (-h.confidence, _PRIORITY.index(h.code) if h.code in _PRIORITY else 99)
        )
        contract_hyps: list[BlockerHypothesis] = []
        for h in kept:
            if h.source == "llm" and h.role == UNKNOWN_ROLE:
                # A model-only suggestion is capped below the primary floor and is
                # explicitly classified as unknown_insufficient_evidence. It is an
                # advisory annotation, not a diagnosed blocker: emitting it in the
                # contract list made W4 count unconfirmed guesses as predicted
                # blockers (false-positive precision regressions). Keep it in
                # report.hypotheses/notes and in sanitized diagnostics only.
                continue
            code = compat.blocker_code(h.code)
            if code is None:
                notes.append(
                    f"{h.code} has no contract code in this contract version; kept in notes only"
                )
                continue
            rationale = h.rationale or "; ".join(dict.fromkeys(s.reason for s in h.signals))
            contract_hyps.append(
                compat.make_hypothesis(
                    code=code,
                    confidence=h.confidence,
                    rationale=rationale,
                    evidence=view.evidence([c for s in h.signals for c in s.claims]),
                    rule_signals=sorted({s.tag for s in h.signals})
                    + (["source:llm"] if h.source == "llm" else []),
                    causal_role=h.role,
                    sub_code=h.sub_code,
                )
            )
        # Re-sort defensively (contract requires descending confidence).
        contract_hyps.sort(key=lambda b: -b.confidence)

        unknowns = list(state.unknowns)
        if abstention:
            unknowns.insert(0, f"abstained: {abstention}")
        if (
            outcome == "diagnosed"
            and contract_hyps
            or outcome == "terminal"
            and contract_hyps
            and contract_hyps[0].code.value == EXPLICIT_REJECTION
        ):
            status, primary = DiagnosisStatus.DIAGNOSED, contract_hyps[0].code
        elif outcome == "terminal":
            status, primary = DiagnosisStatus.INSUFFICIENT_EVIDENCE, None
            unknowns.insert(
                0, "terminal: the deal was explicitly declined (no active stall to diagnose)"
            )
        elif outcome == "healthy_wait":
            status, primary = compat.no_active_blocker_status(), None
            if status is DiagnosisStatus.INSUFFICIENT_EVIDENCE:
                unknowns.insert(0, "healthy wait: a committed date is pending; no active blocker")
            if compat.HAS_NO_ACTIVE_BLOCKER:
                contract_hyps = []  # NO_ACTIVE_BLOCKER forbids hypotheses
        else:
            status, primary = DiagnosisStatus.INSUFFICIENT_EVIDENCE, None

        result = DiagnosisResult(
            deal_id=state.deal_id,
            status=status,
            hypotheses=contract_hyps,
            primary_code=primary,
            unknowns=unknowns,
        )
        report_hyps = sorted(
            [*kept, *(model_only or [])],
            key=lambda h: (
                -h.confidence,
                _PRIORITY.index(h.code) if h.code in _PRIORITY else 99,
            ),
        )
        return DiagnosisReport(
            result=result,
            hypotheses=report_hyps,
            outcome=outcome,
            abstention_reason=abstention,
            notes=notes,
            degraded_reasons=degraded,
            diagnostics=diagnostics or {},
        )
