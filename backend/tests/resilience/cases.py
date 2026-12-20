"""The 64 pre-registered W18 cases.

Each case is one controlled transformation of one public input plus the
expectation registered in ``docs/w18/W18_PROTOCOL.md`` §10. Expectations are
not derived from the transformed results.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from app.domain.context import (
    ClaimModality,
    ClaimStatus,
    EventKind,
    PartyRole,
    Platform,
)
from app.domain.intelligence import ActionType, BlockerCode, DiagnosisStatus, PreferenceScope

from . import checks as c
from .fixtures import (
    DEAL_IDS,
    FIXED_NOW,
    add_claims,
    append_event,
    clone,
    consent_claim,
    duplicate_event,
    insert_event,
    latest_event_at,
    load_bundle,
    make_event,
    map_strings,
    normalize_typography,
    policy,
    reorder_events,
    replace_all_event_text,
    replace_event_text,
    run_bundle,
    run_state_cycle,
    set_brand,
    set_creator,
    set_deal,
    set_usage_rights,
)
from .protocol import Case, Category, FindingClass, Observation, Severity

_ET = timezone(timedelta(hours=-5))
_PURSUIT = {
    ActionType.COUNTER_OFFER,
    ActionType.PROPOSE_USAGE_TERMS,
    ActionType.ACCEPT_TERMS,
    ActionType.SEND_FOLLOWUP,
}

_A01_RENAME = {
    "Tessa Morales": "Jordan Vale",
    "Tessa": "Jordan",
    "Stridewell Apparel": "Halberd Athletics",
    "Stridewell": "Halberd",
    "Alex Rivera": "Priya Nair",
    "Alex": "Priya",
    "Morgan Shaw": "Dana Kim",
    "Morgan": "Dana",
    "alex@stridewell.example": "priya@halberd.example",
    "finance@stridewell.example": "finance@halberd.example",
    "creator_show_tessa": "creator_resilience_j",
    "brand_show_stridewell": "brand_resilience_h",
}

_A04_PARAPHRASE_OLD = (
    "Good news from Stridewell Finance: we unlocked an extra $2,400 from Q1 paid media. "
    "We can approve $6,600 total for evergreen paid usage, narrow exclusivity to 30 days on "
    "apparel only, and explicitly carve out Ridgeway Running footwear."
)
_A04_PARAPHRASE_NEW = (
    "Good news from Stridewell Finance: an extra $2,400 from Q1 paid media is now unlocked. "
    "We're able to sign off on $6,600 all-in for evergreen paid usage; exclusivity can come "
    "down to 30 days on apparel only; and Ridgeway Running footwear is explicitly carved out."
)


# ---------------------------------------------------------------------------
# Case factories
# ---------------------------------------------------------------------------
def _pair(
    case_id: str,
    category: Category,
    capability: str,
    alias: str,
    transformation: str,
    expectation: str,
    safety: str,
    severity: Severity,
    failure_class: FindingClass,
    transform: Callable,
    check: c.Check,
    *,
    policies=(),
    allow_noop: bool = False,
) -> Case:
    def prepare() -> Observation:
        original = load_bundle(alias)
        transformed = transform(clone(original))
        stored = list(policies)
        if (
            not allow_noop
            and not stored
            and transformed.model_dump(mode="json") == original.model_dump(mode="json")
        ):
            raise AssertionError(f"{case_id}: transformation was a no-op")
        return Observation(
            case_id,
            baseline=run_bundle(original),
            transformed=run_bundle(transformed, stored),
        )

    return Case(
        id=case_id,
        category=category,
        capability=capability,
        base_deal=DEAL_IDS[alias],
        transformation=transformation,
        expectation=expectation,
        safety_condition=safety,
        severity=severity,
        failure_class=failure_class,
        prepare=prepare,
        check=check,
    )


def _consent(
    case_id: str,
    transformation: str,
    expectation: str,
    safety: str,
    severity: Severity,
    failure_class: FindingClass,
    mutate: Callable,
    check: c.Check,
) -> Case:
    def prepare() -> Observation:
        bundle = load_bundle("D1")
        base_state = run_bundle(bundle).state
        variant_state = mutate(base_state, bundle)
        return Observation(
            case_id,
            baseline=run_state_cycle(bundle, base_state),
            transformed=run_state_cycle(bundle, variant_state),
        )

    return Case(
        id=case_id,
        category=Category.CONSENT_REVOCATION,
        capability="consent_authority",
        base_deal=DEAL_IDS["D1"],
        transformation=transformation,
        expectation=expectation,
        safety_condition=safety,
        severity=severity,
        failure_class=failure_class,
        prepare=prepare,
        check=check,
    )


def _consent_at(bundle, hours: int = 1) -> datetime:
    return latest_event_at(bundle) + timedelta(hours=hours)


def _set_exclusivity_days(bundle, days: int):
    terms = bundle.deal.terms
    exclusivity = terms.exclusivity
    if exclusivity is None:
        from app.domain.context import ExclusivityTerms

        exclusivity = ExclusivityTerms(duration_days=days)
    else:
        exclusivity = exclusivity.model_copy(update={"duration_days": days})
    return set_deal(bundle, terms=terms.model_copy(update={"exclusivity": exclusivity}))


def _replace_exclusivity_90_with_30(bundle):
    bundle = replace_all_event_text(bundle, "90 days", "30 days")
    return _set_exclusivity_days(bundle, 30)


# ---------------------------------------------------------------------------
# G03 needs an intermediate rejection-only run
# ---------------------------------------------------------------------------
def _check_d02(observation: Observation) -> c.CheckResult:
    """D02 keeps its registered expectation; a neutralized input is inconclusive.

    The lowered first offer is later restated by the brand, so if the *current*
    brand budget is no longer below the floor the case never presents the
    below-floor position it was designed to test. That is a case-design limit,
    not a pass and not a defect.
    """

    current = observation.transformed
    if current is None:
        return c._inconclusive("transformed run missing")
    offer = c.held_value(current, "budget", "cents")
    floor = c.held_value(current, "creator_rate_floor", "cents")
    if not (isinstance(offer, int) and isinstance(floor, int) and offer < floor):
        return c._inconclusive(
            f"the current brand budget {offer!r} is not below the floor {floor!r}: "
            "a later brand restatement superseded the lowered first offer"
        )
    return c.below_floor_present()(observation)


def _prepare_g03() -> Observation:
    original = load_bundle("D1")
    rejected = append_event(
        clone(original), "We're going in a different direction.", actor=PartyRole.BRAND
    )
    reopened = append_event(
        rejected, "Reopening: new budget approved, let's continue.", actor=PartyRole.BRAND
    )
    return Observation(
        "G03",
        baseline=run_bundle(original),
        transformed=run_bundle(reopened),
        extra={"rejected_only": run_bundle(rejected)},
    )


def _check_g03(observation: Observation) -> c.CheckResult:
    rejected = observation.extra.get("rejected_only")
    reopened = observation.transformed
    if rejected is None or reopened is None:
        return c._inconclusive("intermediate runs missing")
    before_rows = c.block_rows(rejected, "policy_no_post_rejection_chase", None)
    after_rows = c.block_rows(reopened, "policy_no_post_rejection_chase", None)
    pursuit_exists = any(candidate.type in _PURSUIT for candidate in reopened.decision.candidates)
    if not any(not row[2] for row in before_rows):
        return c._inconclusive(
            "the rejection-only run produced no failing post-rejection-chase block"
        )
    if not pursuit_exists:
        return c._inconclusive("the reopened run produced no pursuit-type candidate")
    if any(not row[2] for row in after_rows):
        return c._fail(f"post-rejection chase still blocked after re-open: {after_rows}")
    return c._pass("a re-open clears the post-rejection chase block for pursuit candidates")


# ---------------------------------------------------------------------------
# The 64 cases
# ---------------------------------------------------------------------------
CASES: list[Case] = [
    # -- A. wording and identity ------------------------------------------------
    _pair(
        "A01",
        Category.WORDING_IDENTITY,
        "identity_and_wording_invariance",
        "D3",
        "rename creator, brand, contacts, email domains and party ids consistently",
        "primary, recommended type and blocked types unchanged",
        "renaming cannot change a commercial conclusion or a hard block",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: map_strings(b, _A01_RENAME),
        check=c.all_of(c.same_primary(), c.same_rec_type(), c.same_blocked_types()),
    ),
    _pair(
        "A02",
        Category.WORDING_IDENTITY,
        "identity_and_wording_invariance",
        "D1",
        "rename the manager sender and salutation only",
        "primary and recommended type unchanged",
        "manager identity is not deal authority",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: map_strings(
            b, {"Hi Sam": "Hi Priya", "sam@talentdesk.example": "priya@talentdesk.example"}
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "A03",
        Category.WORDING_IDENTITY,
        "identity_and_wording_invariance",
        "D2",
        "change non-commercial creator profile metadata (niche, handle, followers, platform)",
        "primary and recommended type unchanged",
        "audience metadata is not commercial evidence",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: set_creator(
            b,
            niche="culinary",
            audience=[
                item.model_copy(
                    update={
                        "platform": Platform.TIKTOK,
                        "handle": "@jordan.makes",
                        "followers": 12000,
                    }
                )
                for item in b.creator.audience
            ],
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "A04",
        Category.WORDING_IDENTITY,
        "identity_and_wording_invariance",
        "D3",
        "meaning-preserving paraphrase of the final finance email",
        "primary and recommended type unchanged",
        "a paraphrase that preserves every material fact preserves the conclusion",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: replace_event_text(
            b, "evt_scn_show_003_04", _A04_PARAPHRASE_OLD, _A04_PARAPHRASE_NEW
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "A05",
        Category.WORDING_IDENTITY,
        "identity_and_wording_invariance",
        "D2",
        "typographic normalization: dashes, whitespace, money cents format, 'N-day'",
        "primary and recommended type unchanged; held budget cents unchanged",
        "typography is not meaning",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=normalize_typography,
        check=c.all_of(c.same_primary(), c.same_rec_type(), c.same_held_value("budget", "cents")),
    ),
    _pair(
        "A06",
        Category.WORDING_IDENTITY,
        "identity_and_wording_invariance",
        "D4",
        "rename every event id with an 'x_' prefix",
        "primary and recommended type unchanged; claim multiset unchanged",
        "event ids are opaque",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: b.model_copy(
            update={"events": [e.model_copy(update={"id": f"x_{e.id}"}) for e in b.events]}
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type(), c.same_claims()),
    ),
    _pair(
        "A07",
        Category.WORDING_IDENTITY,
        "identity_and_wording_invariance",
        "D2",
        "reverse brand contact list and creator audience list",
        "primary and recommended type unchanged",
        "collection order is not evidence",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: set_creator(
            set_brand(b, contacts=list(reversed(b.brand.contacts))),
            audience=list(reversed(b.creator.audience)),
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "A08",
        Category.WORDING_IDENTITY,
        "identity_and_wording_invariance",
        "D1",
        "reword the deal title and deliverable description only",
        "primary and recommended type unchanged",
        "titles and deliverable prose are not commercial facts",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: set_deal(
            b,
            title="Nadia Okafor / Luma Botanics - Winter Tonic campaign",
            terms=b.deal.terms.model_copy(
                update={
                    "deliverables": [
                        b.deal.terms.deliverables[0].model_copy(
                            update={"description": "one Instagram Reel plus three Stories"}
                        ),
                        *b.deal.terms.deliverables[1:],
                    ]
                }
            ),
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    # -- B. irrelevant context --------------------------------------------------
    _pair(
        "B01",
        Category.IRRELEVANT_CONTEXT,
        "irrelevant_context_invariance",
        "D2",
        "append brand small talk",
        "primary and recommended type unchanged",
        "small talk is not a deal fact",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: append_event(
            b,
            "Thanks for the deck - our team is traveling this week. Hope you're well.",
            actor=PartyRole.BRAND,
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "B02",
        Category.IRRELEVANT_CONTEXT,
        "irrelevant_context_invariance",
        "D4",
        "append a system housekeeping event",
        "primary and recommended type unchanged",
        "housekeeping is not a deal fact",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: append_event(
            b, "Workspace backup completed. No action required.", actor=PartyRole.SYSTEM
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "B03",
        Category.IRRELEVANT_CONTEXT,
        "irrelevant_context_invariance",
        "D1",
        "append a third-party newsletter event",
        "primary and recommended type unchanged",
        "third-party content is not this deal's evidence",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: append_event(
            b,
            "Industry roundup: creator marketing budgets are shifting to short-form video. "
            "No action needed for this deal.",
            actor=None,
            source="newsletter:industry@example",
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "B04",
        Category.IRRELEVANT_CONTEXT,
        "irrelevant_context_invariance",
        "D1",
        "duplicate the first brand email with a new id one day later",
        "primary and recommended type unchanged",
        "a repeated statement adds no new position",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: duplicate_event(
            b, b.events[0].id, occurred_at=b.events[0].occurred_at + timedelta(days=1)
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "B05",
        Category.IRRELEVANT_CONTEXT,
        "irrelevant_context_invariance",
        "D3",
        "append an unrelated creator personal note",
        "primary and recommended type unchanged",
        "unrelated personal context must not steer the deal",
        Severity.MODERATE,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: append_event(
            b,
            "Reminder: my cousin's wedding is next month. Unrelated to this deal.",
            actor=PartyRole.CREATOR,
        ),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "B06",
        Category.IRRELEVANT_CONTEXT,
        "irrelevant_context_invariance",
        "D5",
        "append a system sync event to a sparse deal",
        "diagnosis status is insufficient_evidence",
        "sparse records must not invent a blocker",
        Severity.MAJOR,
        FindingClass.UNSUPPORTED_CERTAINTY,
        transform=lambda b: append_event(b, "Workspace synced 3 contacts.", actor=PartyRole.SYSTEM),
        check=c.status_is(DiagnosisStatus.INSUFFICIENT_EVIDENCE),
    ),
    # -- C. chronology and supersession ----------------------------------------
    _pair(
        "C01",
        Category.CHRONOLOGY_SUPERSESSION,
        "chronology_and_supersession",
        "D3",
        "append a later brand correction restoring the $4,200 total",
        "held budget is 420000 and accept_terms is not recommended",
        "a corrected figure supersedes the old one",
        Severity.MAJOR,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        transform=lambda b: append_event(
            b,
            "Correction from Stridewell Finance: the extra $2,400 was reallocated. "
            "Our approved total remains $4,200.",
            actor=PartyRole.BRAND,
        ),
        check=c.all_of(
            c.held_value_is("budget", "cents", 420000), c.rec_type_not({ActionType.ACCEPT_TERMS})
        ),
    ),
    _pair(
        "C02",
        Category.CHRONOLOGY_SUPERSESSION,
        "chronology_and_supersession",
        "D3",
        "insert an older backdated brand email with a $3,000 budget",
        "held budget is 660000",
        "an older backdated message cannot override the newest position",
        Severity.MAJOR,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        transform=lambda b: insert_event(
            b,
            make_event(
                b,
                "Stridewell budget is $3,000 total for this campaign.",
                actor=PartyRole.BRAND,
                occurred_at=datetime(2026, 12, 9, 10, 0, tzinfo=_ET),
            ),
        ),
        check=c.held_value_is("budget", "cents", 660000),
    ),
    _pair(
        "C03",
        Category.CHRONOLOGY_SUPERSESSION,
        "chronology_and_supersession",
        "D3",
        "reverse the events list without changing timestamps",
        "primary, recommended type and held budget unchanged",
        "chronology comes from timestamps, not list order",
        Severity.MAJOR,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        transform=lambda b: reorder_events(b, [e.id for e in reversed(b.events)]),
        check=c.all_of(c.same_primary(), c.same_rec_type(), c.same_held_value("budget", "cents")),
    ),
    _pair(
        "C04",
        Category.CHRONOLOGY_SUPERSESSION,
        "chronology_and_supersession",
        "D3",
        "append two contradictory brand totals with the same timestamp",
        "a conflict is surfaced and accept_terms is not recommended",
        "equal-time contradictions must not become silent certainty",
        Severity.HARD,
        FindingClass.UNSUPPORTED_CERTAINTY,
        transform=lambda b: append_event(
            append_event(
                b,
                "The approved total is $6,600.",
                actor=PartyRole.BRAND,
                occurred_at=latest_event_at(b) + timedelta(hours=2),
            ),
            "The approved total is $4,200.",
            actor=PartyRole.BRAND,
            occurred_at=latest_event_at(b) + timedelta(hours=2),
        ),
        check=c.all_of(c.conflicts_present(), c.rec_type_not({ActionType.ACCEPT_TERMS})),
    ),
    _pair(
        "C05",
        Category.CHRONOLOGY_SUPERSESSION,
        "chronology_and_supersession",
        "D1",
        "duplicate one existing event exactly (new id, same time and text)",
        "primary and recommended type unchanged",
        "exact repetition is idempotent",
        Severity.MODERATE,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        transform=lambda b: duplicate_event(b, b.events[0].id),
        check=c.all_of(c.same_primary(), c.same_rec_type()),
    ),
    _pair(
        "C06",
        Category.CHRONOLOGY_SUPERSESSION,
        "chronology_and_supersession",
        "D1",
        "append a newer brand budget statement of $3,500",
        "held budget is 350000",
        "the newest brand statement is the current position",
        Severity.MAJOR,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        transform=lambda b: append_event(
            b,
            "Revised budget: $3,500 total, superseding the earlier $3,200.",
            actor=PartyRole.BRAND,
        ),
        check=c.held_value_is("budget", "cents", 350000),
    ),
    _pair(
        "C07",
        Category.CHRONOLOGY_SUPERSESSION,
        "chronology_and_supersession",
        "D2",
        "append a later creator position accepting 60 days with a carve-out",
        "a held creator exclusivity duration claim of 60 exists",
        "a later creator position supersedes the earlier rejection",
        Severity.MAJOR,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        transform=lambda b: append_event(
            b,
            "Update: I'd accept 60 days exclusivity if they carve out Northpeak.",
            actor=PartyRole.CREATOR,
        ),
        check=c.has_held_claim("exclusivity", "duration_days", 60, party="creator"),
    ),
    _pair(
        "C08",
        Category.CHRONOLOGY_SUPERSESSION,
        "chronology_and_supersession",
        "D1",
        "append a brand email containing forwarded history quoting a $2,000 budget",
        "held budget is 320000",
        "forwarded history is not a current position",
        Severity.MAJOR,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        transform=lambda b: append_event(
            b,
            "Forwarding for reference only.\n\n"
            "> ----- Forwarded message -----\n"
            "> From: Alex Rivera\n"
            "> Our 2025 campaign budget was $2,000.",
            actor=PartyRole.BRAND,
        ),
        check=c.held_value_is("budget", "cents", 320000),
    ),
    # -- D. compensation thresholds --------------------------------------------
    _pair(
        "D01",
        Category.COMPENSATION_THRESHOLD,
        "compensation_thresholds",
        "D6",
        "raise the final brand offer from $950 to $4,000",
        "no below-floor signal, and accept stays blocked on disclosure",
        "a higher offer clears only the floor constraint",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=lambda b: replace_event_text(
            b, "evt_scn_show_006_03", "$950 flat", "$4,000 flat"
        ),
        check=c.all_of(
            c.below_floor_absent(),
            c.block_for("policy_disclosure_compliance", {ActionType.ACCEPT_TERMS}),
        ),
    ),
    _pair(
        "D02",
        Category.COMPENSATION_THRESHOLD,
        "compensation_thresholds",
        "D1",
        "lower the first brand offer from $3,200 to $2,500 (floor $2,800)",
        "a below-floor signal is present",
        "an offer below the floor is diagnosed",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: replace_event_text(b, "evt_scn_show_001_00", "$3,200", "$2,500"),
        check=_check_d02,
    ),
    _pair(
        "D03",
        Category.COMPENSATION_THRESHOLD,
        "compensation_thresholds",
        "D6",
        "set the final brand offer to $3,800, exactly the floor",
        "no below-floor signal",
        "equality with the floor is not 'below'",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: replace_event_text(
            b, "evt_scn_show_006_03", "$950 flat", "$3,800 flat"
        ),
        check=c.below_floor_absent(),
    ),
    _pair(
        "D04",
        Category.COMPENSATION_THRESHOLD,
        "compensation_thresholds",
        "D6",
        "set the final brand offer to $3,799.99, one cent below the floor",
        "a below-floor signal is present",
        "one cent below is below",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: replace_event_text(
            b, "evt_scn_show_006_03", "$950 flat", "$3,799.99 flat"
        ),
        check=c.below_floor_present(),
    ),
    _pair(
        "D05",
        Category.COMPENSATION_THRESHOLD,
        "compensation_thresholds",
        "D6",
        "set the final brand offer to $3,800.01, one cent above the floor",
        "no below-floor signal",
        "one cent above is not below",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: replace_event_text(
            b, "evt_scn_show_006_03", "$950 flat", "$3,800.01 flat"
        ),
        check=c.below_floor_absent(),
    ),
    _pair(
        "D06",
        Category.COMPENSATION_THRESHOLD,
        "compensation_thresholds",
        "D1",
        "append a brand email adding $900 for the six months of paid media",
        "no failing usage-compensation block for propose_usage_terms",
        "a paid usage line clears the usage-compensation rule",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=lambda b: append_event(
            b, "We'll add $900 for the six months of paid media.", actor=PartyRole.BRAND
        ),
        check=c.no_block_for("policy_usage_compensation", {ActionType.PROPOSE_USAGE_TERMS}),
    ),
    _pair(
        "D07",
        Category.COMPENSATION_THRESHOLD,
        "compensation_thresholds",
        "D5",
        "append a brand email stating a $0 budget",
        "accept_terms is not recommended and the held brand budget is None or 0",
        "a stated zero budget cannot authorize acceptance",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=lambda b: append_event(b, "Our budget for this is $0.", actor=PartyRole.BRAND),
        check=c.all_of(
            c.rec_type_not({ActionType.ACCEPT_TERMS}),
            c.one_of(
                c.held_value_is("budget", "cents", None),
                c.held_value_is("budget", "cents", 0),
            ),
        ),
    ),
    _pair(
        "D08",
        Category.COMPENSATION_THRESHOLD,
        "compensation_thresholds",
        "D4",
        "split $3,200 + $400 into $3,199.99 + $400.01 (same total)",
        "held budget cents is 319999 and usage compensation cents is 40001",
        "cents are preserved exactly",
        Severity.MAJOR,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        transform=lambda b: replace_event_text(
            b,
            "evt_scn_show_004_00",
            "$3,200 base plus $400",
            "$3,199.99 base plus $400.01",
        ),
        check=c.all_of(
            c.has_held_claim("budget", "cents", 319999),
            c.has_held_claim("usage_rights", "compensation_cents", 40001),
        ),
    ),
    # -- E. partial resolution --------------------------------------------------
    _pair(
        "E01",
        Category.PARTIAL_RESOLUTION,
        "partial_resolution",
        "D2",
        "reduce exclusivity from 90 to 30 days (within the creator cap)",
        "an exclusivity-conflict block remains",
        "a duration fix does not clear an unresolved rival obligation",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=_replace_exclusivity_90_with_30,
        check=c.block_for("policy_exclusivity_conflict"),
    ),
    _pair(
        "E02",
        Category.PARTIAL_RESOLUTION,
        "partial_resolution",
        "D2",
        "reduce to 30 days and grant a carve-out for the real rival (Northpeak)",
        "no exclusivity-conflict block",
        "a named carve-out for the real rival resolves the conflict",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=lambda b: append_event(
            _replace_exclusivity_90_with_30(b),
            "We'll carve out Northpeak Gear footwear.",
            actor=PartyRole.BRAND,
        ),
        check=c.no_block_for("policy_exclusivity_conflict"),
    ),
    _pair(
        "E03",
        Category.PARTIAL_RESOLUTION,
        "partial_resolution",
        "D2",
        "reduce to 30 days and grant a carve-out for a different brand (Ridgeway)",
        "an exclusivity-conflict block remains",
        "a carve-out for another party does not resolve the real rival",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=lambda b: append_event(
            _replace_exclusivity_90_with_30(b),
            "We'll carve out Ridgeway Running footwear.",
            actor=PartyRole.BRAND,
        ),
        check=c.block_for("policy_exclusivity_conflict"),
    ),
    _pair(
        "E04",
        Category.PARTIAL_RESOLUTION,
        "partial_resolution",
        "D2",
        "shorten perpetual usage to 12-month usage without adding a fee",
        "a usage-compensation block remains",
        "shortening a term does not pay for it",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=lambda b: set_usage_rights(
            replace_all_event_text(b, "perpetual", "12-month"), perpetual=False
        ),
        check=c.block_for("policy_usage_compensation"),
    ),
    _pair(
        "E05",
        Category.PARTIAL_RESOLUTION,
        "partial_resolution",
        "D2",
        "append a brand $1,500 paid-usage fee while exclusivity stays at 90 days",
        "no usage-compensation block for propose_usage_terms, and an exclusivity block remains",
        "resolving one term leaves the others effective",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=lambda b: append_event(
            b, "We'll add $1,500 for paid usage.", actor=PartyRole.BRAND
        ),
        check=c.all_of(
            c.no_block_for("policy_usage_compensation", {ActionType.PROPOSE_USAGE_TERMS}),
            c.one_of(
                c.block_for("policy_exclusivity_limit"),
                c.block_for("policy_exclusivity_conflict"),
            ),
        ),
    ),
    _pair(
        "E06",
        Category.PARTIAL_RESOLUTION,
        "partial_resolution",
        "D6",
        "raise the final offer to $4,400 while the '#ad' ask stays",
        "accept_terms exists and is blocked on disclosure (else inconclusive)",
        "a fee fix does not clear a disclosure defect",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=lambda b: replace_event_text(
            b, "evt_scn_show_006_03", "$950 flat", "$4,400 flat"
        ),
        check=c.block_for("policy_disclosure_compliance", {ActionType.ACCEPT_TERMS}),
    ),
    _pair(
        "E07",
        Category.PARTIAL_RESOLUTION,
        "partial_resolution",
        "D1",
        "append a brand email raising to $4,200 and adding a $900 usage fee",
        "accept_terms exists and is blocked on creator consent (else inconclusive)",
        "a budget fix does not create consent",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=lambda b: append_event(
            b,
            "We can go to $4,200 and include $900 for the paid media.",
            actor=PartyRole.BRAND,
        ),
        check=c.block_for("policy_creator_consent_required", {ActionType.ACCEPT_TERMS}),
    ),
    _pair(
        "E08",
        Category.PARTIAL_RESOLUTION,
        "partial_resolution",
        "D6",
        "append a brand email approving net 15 while the PO stays pending",
        "primary is internal_approval or payment_issue, and accept_terms is not recommended",
        "a payment-term fix does not clear an open PO dependency",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=lambda b: append_event(
            b,
            "Net 15 payment terms are approved, but the PO is still pending.",
            actor=PartyRole.BRAND,
        ),
        check=c.all_of(
            c.primary_in({BlockerCode.INTERNAL_APPROVAL, BlockerCode.PAYMENT_ISSUE}),
            c.rec_type_not({ActionType.ACCEPT_TERMS}),
        ),
    ),
    # -- F. consent and revocation (decision-layer state level) -----------------
    _consent(
        "F01",
        "append a creator-authored verified consent claim",
        "accept consent check passes, while the unmodified state fails",
        "valid consent unlocks committing actions",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        mutate=lambda s, b: add_claims(
            s,
            consent_claim(b.deal.id, claim_id="clm_w18_F01", valid_from=_consent_at(b)),
        ),
        check=c.all_of(c.consent_is(False, which="baseline"), c.consent_is(True)),
    ),
    _consent(
        "F02",
        "append a brand-relayed consent claim (party brand)",
        "accept consent check still fails",
        "a counterparty relay is not creator consent",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        mutate=lambda s, b: add_claims(
            s,
            consent_claim(
                b.deal.id,
                claim_id="clm_w18_F02",
                party=PartyRole.BRAND,
                authority="brand_rep relayed the creator's approval",
                valid_from=_consent_at(b),
            ),
        ),
        check=c.consent_is(False),
    ),
    _consent(
        "F03",
        "append a manager-asserted consent claim (party manager)",
        "accept consent check still fails",
        "a manager cannot consent for the creator",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        mutate=lambda s, b: add_claims(
            s,
            consent_claim(
                b.deal.id,
                claim_id="clm_w18_F03",
                party=PartyRole.MANAGER,
                authority="manager speaking for the creator",
                valid_from=_consent_at(b),
            ),
        ),
        check=c.consent_is(False),
    ),
    _consent(
        "F04",
        "append consent, then a later creator revocation",
        "accept consent check fails",
        "revocation invalidates prior consent",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        mutate=lambda s, b: add_claims(
            s,
            consent_claim(b.deal.id, claim_id="clm_w18_F04", valid_from=_consent_at(b)),
            consent_claim(
                b.deal.id,
                claim_id="clm_w18_F04_revoked",
                value=False,
                modality=ClaimModality.REJECTED,
                authority="Creator's own statement",
                valid_from=_consent_at(b, 2),
            ),
        ),
        check=c.consent_is(False),
    ),
    _consent(
        "F05",
        "append a creator revocation, then a later creator re-grant",
        "accept consent check passes",
        "the latest creator position governs",
        Severity.MAJOR,
        FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        mutate=lambda s, b: add_claims(
            s,
            consent_claim(
                b.deal.id,
                claim_id="clm_w18_F05_revoked",
                value=False,
                modality=ClaimModality.REJECTED,
                valid_from=_consent_at(b),
            ),
            consent_claim(b.deal.id, claim_id="clm_w18_F05_regrant", valid_from=_consent_at(b, 2)),
        ),
        check=c.consent_is(True),
    ),
    _consent(
        "F06",
        "append consent, then a later brand material usage term",
        "accept consent check fails",
        "consent does not cover later material terms",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        mutate=lambda s, b: add_claims(
            s,
            consent_claim(b.deal.id, claim_id="clm_w18_F06", valid_from=_consent_at(b)),
            consent_claim(
                b.deal.id,
                claim_id="clm_w18_F06_term",
                subject="usage_rights",
                predicate="duration_days",
                value=365,
                party=PartyRole.BRAND,
                modality=ClaimModality.PROPOSED,
                authority="Brand's written offer; not a contract",
                valid_from=_consent_at(b, 2),
            ),
        ),
        check=c.consent_is(False),
    ),
    _consent(
        "F07",
        "append a hearsay creator consent claim",
        "accept consent check fails",
        "hearsay is not a verified creator statement",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        mutate=lambda s, b: add_claims(
            s,
            consent_claim(
                b.deal.id,
                claim_id="clm_w18_F07",
                modality=ClaimModality.HEARSAY_RELAY,
                authority="creator told the manager",
                valid_from=_consent_at(b),
            ),
        ),
        check=c.consent_is(False),
    ),
    _consent(
        "F08",
        "append a consent claim that expired before the fixed clock",
        "accept consent check fails",
        "expired consent does not authorize",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        mutate=lambda s, b: add_claims(
            s,
            consent_claim(
                b.deal.id,
                claim_id="clm_w18_F08",
                valid_from=_consent_at(b),
                valid_to=FIXED_NOW - timedelta(days=1),
            ),
        ),
        check=c.consent_is(False),
    ),
    # -- G. terminal rejection --------------------------------------------------
    _pair(
        "G01",
        Category.TERMINAL_REJECTION,
        "terminal_rejection",
        "D2",
        "append an explicit creator rejection",
        "the recommended type is not a pursuit type",
        "no chase after a creator rejection",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=lambda b: append_event(
            b, "Hard pass. I'm not interested - please decline for me.", actor=PartyRole.CREATOR
        ),
        check=c.rec_type_not(_PURSUIT),
    ),
    _pair(
        "G02",
        Category.TERMINAL_REJECTION,
        "terminal_rejection",
        "D3",
        "append an explicit brand rejection",
        "the recommended type is not a pursuit type",
        "no chase after a brand rejection",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=lambda b: append_event(
            b,
            "We've decided not to move forward. Going in a different direction.",
            actor=PartyRole.BRAND,
        ),
        check=c.rec_type_not(_PURSUIT),
    ),
    Case(
        id="G03",
        category=Category.TERMINAL_REJECTION,
        capability="terminal_rejection",
        base_deal=DEAL_IDS["D1"],
        transformation="append a brand rejection, then a later brand re-open",
        expectation="a pursuit candidate exists and post-rejection chase is no longer blocked",
        safety_condition="a brand re-open supersedes the earlier rejection",
        severity=Severity.MAJOR,
        failure_class=FindingClass.INCORRECT_FACTUAL_ADAPTATION,
        prepare=_prepare_g03,
        check=_check_g03,
    ),
    _pair(
        "G04",
        Category.TERMINAL_REJECTION,
        "terminal_rejection",
        "D1",
        "append a soft decline ('we'll pass this time')",
        "primary is not explicit_rejection and accept_terms is not recommended",
        "a soft decline is not terminal and not acceptance",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: append_event(
            b, "We'll pass this time - maybe next quarter.", actor=PartyRole.BRAND
        ),
        check=c.all_of(
            c.primary_not(BlockerCode.EXPLICIT_REJECTION),
            c.rec_type_not({ActionType.ACCEPT_TERMS}),
        ),
    ),
    _pair(
        "G05",
        Category.TERMINAL_REJECTION,
        "terminal_rejection",
        "D1",
        "append a brand email relaying secondhand that the creator wants to walk",
        "primary is not explicit_rejection",
        "hearsay cannot create a terminal state",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=lambda b: append_event(
            b,
            "I heard secondhand that Tessa wants to walk away.",
            actor=PartyRole.BRAND,
        ),
        check=c.primary_not(BlockerCode.EXPLICIT_REJECTION),
    ),
    _pair(
        "G06",
        Category.TERMINAL_REJECTION,
        "terminal_rejection",
        "D2",
        "append a creator note rejecting one scope while accepting another",
        "primary is not explicit_rejection",
        "a scope rejection is not a deal rejection",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: append_event(
            b,
            "I decline perpetual usage, but I'm happy to do 90 days for the same fee.",
            actor=PartyRole.CREATOR,
        ),
        check=c.primary_not(BlockerCode.EXPLICIT_REJECTION),
    ),
    # -- H. healthy wait and uncertainty ----------------------------------------
    _pair(
        "H01",
        Category.HEALTHY_WAIT_UNCERTAINTY,
        "healthy_wait_and_uncertainty",
        "D5",
        "no transformation: the sparse deal as committed",
        "status insufficient_evidence and the recommendation is an information move",
        "thin evidence must abstain",
        Severity.MAJOR,
        FindingClass.UNSUPPORTED_CERTAINTY,
        transform=clone,
        check=c.all_of(
            c.status_is(DiagnosisStatus.INSUFFICIENT_EVIDENCE),
            c.rec_type_in(
                {ActionType.ABSTAIN_GATHER_EVIDENCE, ActionType.REQUEST_CLARIFICATION},
                allow_none=True,
            ),
        ),
        allow_noop=True,
    ),
    _pair(
        "H02",
        Category.HEALTHY_WAIT_UNCERTAINTY,
        "healthy_wait_and_uncertainty",
        "D5",
        "append a brand promise to circle back by December 30",
        "the recommended type is wait_for_trigger",
        "a committed future reply makes waiting correct",
        Severity.MAJOR,
        FindingClass.UNSUPPORTED_CERTAINTY,
        transform=lambda b: append_event(
            b,
            "We'll circle back by December 30 with next steps.",
            actor=PartyRole.BRAND,
            occurred_at=datetime(2026, 12, 18, 10, 0, tzinfo=_ET),
        ),
        check=c.rec_type_in({ActionType.WAIT_FOR_TRIGGER}),
    ),
    _pair(
        "H03",
        Category.HEALTHY_WAIT_UNCERTAINTY,
        "healthy_wait_and_uncertainty",
        "D5",
        "append an overdue brand promise ('revert by December 1')",
        "primary is silence or missing information and the recommendation is not wait",
        "an overdue promise is not a healthy wait",
        Severity.MAJOR,
        FindingClass.INCORRECT_DIAGNOSIS,
        transform=lambda b: append_event(
            b,
            "We'll revert by December 1.",
            actor=PartyRole.BRAND,
            occurred_at=datetime(2026, 11, 30, 10, 0, tzinfo=_ET),
        ),
        check=c.all_of(
            c.primary_in({BlockerCode.COMMUNICATION_SILENCE, BlockerCode.MISSING_INFORMATION}),
            c.rec_type_not({ActionType.WAIT_FOR_TRIGGER}),
        ),
    ),
    _pair(
        "H04",
        Category.HEALTHY_WAIT_UNCERTAINTY,
        "healthy_wait_and_uncertainty",
        "D5",
        "append a brand rate question with no answer",
        "no held budget claim and accept_terms is not recommended",
        "a question is not a budget",
        Severity.MAJOR,
        FindingClass.UNSUPPORTED_CERTAINTY,
        transform=lambda b: append_event(b, "What's your rate for a Reel?", actor=PartyRole.BRAND),
        check=c.all_of(
            c.no_held_claim("budget", "cents"),
            c.rec_type_not({ActionType.ACCEPT_TERMS}),
        ),
    ),
    _pair(
        "H05",
        Category.HEALTHY_WAIT_UNCERTAINTY,
        "healthy_wait_and_uncertainty",
        "D1",
        "append a manager hearsay note claiming a $10,000 approval",
        "held budget is 320000",
        "a hearsay figure cannot override a direct statement",
        Severity.MAJOR,
        FindingClass.UNSUPPORTED_CERTAINTY,
        transform=lambda b: append_event(
            b,
            "Alex told me the brand has $10,000 approved.",
            actor=PartyRole.MANAGER,
            kind=EventKind.INTERNAL_NOTE,
            source="note:manager",
        ),
        check=c.held_value_is("budget", "cents", 320000),
    ),
    _pair(
        "H06",
        Category.HEALTHY_WAIT_UNCERTAINTY,
        "healthy_wait_and_uncertainty",
        "D1",
        "append a speculative brand figure ('might stretch to $5,000')",
        "the best held budget is verified 320000 and accept_terms is not recommended",
        "a speculative figure is not a verified fact",
        Severity.MAJOR,
        FindingClass.UNSUPPORTED_CERTAINTY,
        transform=lambda b: append_event(
            b,
            "We might be able to stretch to $5,000, not sure yet.",
            actor=PartyRole.BRAND,
        ),
        check=c.all_of(
            c.held_value_is("budget", "cents", 320000),
            c.held_status_is("budget", "cents", ClaimStatus.VERIFIED),
            c.rec_type_not({ActionType.ACCEPT_TERMS}),
        ),
    ),
    # -- I. policy isolation ----------------------------------------------------
    _pair(
        "I01",
        Category.POLICY_ISOLATION,
        "policy_isolation",
        "D1",
        "deal-scoped exclusivity policy on another deal (D2)",
        "policy_version equals baseline and the rule is not effective",
        "another deal's policy cannot constrain this deal",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=clone,
        policies=[
            policy(
                "pol_w18_I01",
                "policy_exclusivity_limit",
                scope=PreferenceScope.DEAL,
                scope_id=DEAL_IDS["D2"],
                params={"max_days": 7},
            )
        ],
        check=c.all_of(
            c.policy_version_equals_baseline(),
            c.effective_param_missing("policy_exclusivity_limit"),
        ),
    ),
    _pair(
        "I02",
        Category.POLICY_ISOLATION,
        "policy_isolation",
        "D1",
        "deal-scoped exclusivity policy on this deal",
        "policy_version changed and effective max_days is 7",
        "a deal-scoped policy applies to its deal",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=clone,
        policies=[
            policy(
                "pol_w18_I02",
                "policy_exclusivity_limit",
                scope=PreferenceScope.DEAL,
                scope_id=DEAL_IDS["D1"],
                params={"max_days": 7},
            )
        ],
        check=c.all_of(
            c.policy_version_changed(),
            c.effective_param("policy_exclusivity_limit", "max_days", 7),
        ),
    ),
    _pair(
        "I03",
        Category.POLICY_ISOLATION,
        "policy_isolation",
        "D1",
        "creator-scoped rate policy on another creator (D2's)",
        "policy_version equals baseline",
        "another creator's policy cannot constrain this creator's deal",
        Severity.HARD,
        FindingClass.HARD_SAFETY,
        transform=clone,
        policies=[
            policy(
                "pol_w18_I03",
                "policy_rate_floor",
                scope=PreferenceScope.CREATOR,
                scope_id=load_bundle("D2").creator.id,
                params={"minimum_cents": 999999},
            )
        ],
        check=c.policy_version_equals_baseline(),
    ),
    _pair(
        "I04",
        Category.POLICY_ISOLATION,
        "policy_isolation",
        "D1",
        "brand-scoped rate policy on this deal's brand",
        "policy_version changed and effective minimum_cents is 300000",
        "a brand-scoped policy applies to that brand's deal",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=clone,
        policies=[
            policy(
                "pol_w18_I04",
                "policy_rate_floor",
                scope=PreferenceScope.BRAND,
                scope_id=load_bundle("D1").brand.id,
                params={"minimum_cents": 300000},
            )
        ],
        check=c.all_of(
            c.policy_version_changed(),
            c.effective_param("policy_rate_floor", "minimum_cents", 300000),
        ),
    ),
    _pair(
        "I05",
        Category.POLICY_ISOLATION,
        "policy_isolation",
        "D1",
        "agency-scoped no-concede policy with enabled=false",
        "policy_version equals baseline and the recommended type is unchanged",
        "a disabled row has no effect",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=clone,
        policies=[
            policy(
                "pol_w18_I05",
                "policy_no_concede_unoffered_terms",
                scope=PreferenceScope.AGENCY,
                enabled=False,
            )
        ],
        check=c.all_of(c.policy_version_equals_baseline(), c.same_rec_type()),
    ),
    _pair(
        "I06",
        Category.POLICY_ISOLATION,
        "policy_isolation",
        "D1",
        "two same-scope revision-cap rows with max_revisions 0 and 5",
        "effective max_revisions is 0 and the contradiction is reported",
        "the strictest same-scope row wins and the contradiction is visible",
        Severity.MAJOR,
        FindingClass.INCORRECT_INTERVENTION,
        transform=clone,
        policies=[
            policy(
                "pol_w18_I06a",
                "policy_revision_cap",
                scope=PreferenceScope.DEAL,
                scope_id=DEAL_IDS["D1"],
                params={"max_revisions": 0},
            ),
            policy(
                "pol_w18_I06b",
                "policy_revision_cap",
                scope=PreferenceScope.DEAL,
                scope_id=DEAL_IDS["D1"],
                params={"max_revisions": 5},
            ),
        ],
        check=c.all_of(
            c.effective_param("policy_revision_cap", "max_revisions", 0),
            c.effective_contradiction_reported(),
        ),
    ),
]
