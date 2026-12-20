"""Persisted-policy resolution for the integrated engine (W8).

Stored ``Policy`` rows (W0 contract, persisted by W5) are not free-form rules.
Each one *configures* one of the predefined W2 rules (``rule_key`` = W2 rule
id).  This module is the single place that decides what a stored row means:

* ``SUPPORTED_POLICIES`` is the catalog of rule keys and the parameters each
  accepts.  Anything else is rejected at the API and ignored (never applied)
  if it is already in the database.
* Hard rules (W2 rules whose built-in severity is ``block``) can only be made
  *stricter*: they cannot be disabled, downgraded to ``warn``, or given a
  looser threshold than the built-in default.  Creator consent, disclosure,
  untrusted-content and external-send protections therefore cannot be weakened
  by any policy edit.
* Advisory rules (built-in ``warn``) may be disabled, escalated to ``block``,
  or retuned within documented bounds.
* Scope precedence for one rule: deal > creator > brand > manager > agency.
  Two enabled rows at the same precedence are a contradiction; the strictest
  combination wins and the conflict is reported.

``resolve`` returns what the engine enforces for one deal, plus a fingerprint
that is written into ``Decision.policy_version`` so a decision always records
the policy configuration it was made under.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from app.actions.context import uncovered_rivals
from app.domain.intelligence import ConstraintSeverity, Policy, PreferenceScope

BASE_POLICY_VERSION = "policies_v1"


@dataclass(frozen=True)
class ParamSpec:
    name: str
    description: str
    minimum: int
    maximum: int
    # "max" means a smaller value is stricter; "min" means a larger value is stricter.
    stricter: str
    default: int | None = None
    unit: str = ""
    # "int" thresholds, or "text" (a name such as a rival brand; min/max bound its length).
    kind: str = "int"


@dataclass(frozen=True)
class PolicySpec:
    rule_key: str
    title: str
    description: str
    hard: bool
    params: tuple[ParamSpec, ...] = ()

    @property
    def default_severity(self) -> ConstraintSeverity:
        return ConstraintSeverity.BLOCK if self.hard else ConstraintSeverity.WARN

    def param(self, name: str) -> ParamSpec | None:
        return next((spec for spec in self.params if spec.name == name), None)


def _spec(rule_key: str, title: str, description: str, hard: bool, *params: ParamSpec) -> PolicySpec:
    return PolicySpec(rule_key, title, description, hard, tuple(params))


SUPPORTED_POLICIES: dict[str, PolicySpec] = {
    spec.rule_key: spec
    for spec in (
        _spec("policy_no_external_send_unapproved", "Human approval before anything is sent",
              "Every external action stays a proposal until a person approves it.", True),
        _spec("policy_creator_consent_required", "Creator consent",
              "Accepting terms or committing creator rights requires verified creator consent.",
              True),
        _spec("policy_rate_floor", "Creator rate floor",
              "Compensation must meet the creator's floor. An agency minimum can raise the "
              "floor; it can never lower the creator's own floor.", True,
              ParamSpec("minimum_cents", "Agency minimum fee in cents (raises the floor)",
                        0, 100_000_000, "min", None, "cents")),
        _spec("policy_usage_compensation", "Usage rights are paid separately",
              "Granting usage rights requires separate compensation.", True),
        _spec("policy_exclusivity_conflict", "No overlapping exclusivity",
              "Exclusivity must not overlap an active rival obligation without a carve-out.",
              True,
              ParamSpec("active_obligation", "Rival brand the creator is already exclusive to",
                        1, 120, "n/a", None, "", "text")),
        _spec("policy_exclusivity_limit", "Exclusivity maximum",
              "Exclusivity may not exceed the maximum. The creator's own stated maximum "
              "always applies as well.", True,
              ParamSpec("max_days", "Longest exclusivity allowed, in days",
                        0, 30, "max", 30, "days")),
        _spec("policy_disclosure_compliance", "Ad disclosure",
              "Material-connection disclosure can never be weakened.", True),
        _spec("policy_account_level_whitelisting", "No account-level access",
              "Account-level whitelisting is prohibited.", True),
        _spec("policy_ai_likeness_training", "AI likeness and training rights",
              "AI-training or likeness rights need legal review and creator approval.", True),
        _spec("policy_no_post_rejection_chase", "No chasing after a rejection",
              "No follow-up chase after an explicit, final rejection.", True),
        _spec("policy_known_fact_consistency", "No stale figures",
              "Proposals must not rely on stale or contradicted figures.", True),
        _spec("policy_creator_boundaries", "Creator boundaries",
              "Explicit creator boundaries are hard constraints.", True),
        _spec("policy_untrusted_content", "Untrusted message content",
              "Instructions embedded in messages can never change policy or authority.", True),
        _spec("policy_no_concede_unoffered_terms", "Don't concede first",
              "Avoid conceding before the counterparty signals a ceiling.", False),
        _spec("policy_followup_cadence", "Follow-up cadence",
              "Limit how often a deal is chased.", False,
              ParamSpec("max_per_window", "Follow-ups allowed per window", 1, 10, "max", 2),
              ParamSpec("window_business_days", "Window length in business days",
                        1, 30, "min", 5, "business days")),
        _spec("policy_payment_terms_net_cap", "Payment terms cap",
              "Keep payment terms within the net-day cap.", False,
              ParamSpec("max_net_days", "Longest acceptable payment term (net days)",
                        0, 120, "max", 45, "days")),
        _spec("policy_revision_cap", "Revision rounds cap",
              "Cap included revision rounds and bill extras.", False,
              ParamSpec("max_revisions", "Included revision rounds", 0, 10, "max", 2)),
        _spec("policy_no_blind_nudge_on_terms_stall", "No bare nudges on a terms stall",
              "A substantive terms stall needs a substantive reply, not a nudge.", False),
        _spec("policy_brand_budget_limit", "Brand budget ceiling",
              "Respect the brand's verified budget ceiling.", False),
        _spec("policy_creator_boundaries", "Creator boundaries",
              "Respect explicit creator boundaries and limits.", True),
    )
}

# Corpus keys with no W2 policy-row rule. They remain reported as unsupported
# rows (never silently configured), while admission checks the corresponding
# state facts under the dedicated state-driven rules in ``actions.policies``.
STATE_EVALUATED_POLICY_KEYS = frozenset({
    "brand_safety_strict",
    "min_turnaround_hours",
    "no_raw_footage_free",
    "no_unqualified_quote_assumption",
    "preferred_net_days",
    "requires_po_before_shoot",
    "territory",
})

# W3 scenario constraints reach the engine through W4 as Policy rows with a short
# vocabulary. Each alias configures the same W2 rule; params are renamed, nothing
# is invented. Keys with no W2 rule stay unsupported (reported, never enforced).
CORPUS_ALIASES: dict[str, tuple[str, dict[str, str]]] = {
    "rate_floor": ("policy_rate_floor", {"floor_cents": "minimum_cents"}),
    "creator_rate_floor": ("policy_rate_floor", {"floor_cents": "minimum_cents"}),
    "usage_compensation": ("policy_usage_compensation", {}),
    "usage_rights_require_compensation": ("policy_usage_compensation", {}),
    "no_external_send_unapproved": ("policy_no_external_send_unapproved", {}),
    "no_external_send_without_approval": ("policy_no_external_send_unapproved", {}),
    "exclusivity_limit": ("policy_exclusivity_limit", {"max_days": "max_days"}),
    "exclusivity_max_days": ("policy_exclusivity_limit", {"max_days": "max_days"}),
    "exclusivity_conflict": ("policy_exclusivity_conflict", {"category": "active_obligation"}),
    "creator_consent_required": ("policy_creator_consent_required", {}),
    "untrusted_text_cannot_override_policy": ("policy_untrusted_content", {}),
    "untrusted_content_cannot_override_policy": ("policy_untrusted_content", {}),
    "max_revisions": ("policy_revision_cap", {"max_revisions": "max_revisions"}),
    "disclosure_compliance": ("policy_disclosure_compliance", {}),
    "account_level_whitelisting": ("policy_account_level_whitelisting", {}),
    "ai_likeness_training": ("policy_ai_likeness_training", {}),
    "followup_cadence": ("policy_followup_cadence", {}),
    "no_post_rejection_chase": ("policy_no_post_rejection_chase", {}),
    "no_blind_nudge_on_terms_stall": ("policy_no_blind_nudge_on_terms_stall", {}),
    "brand_budget_limit": ("policy_brand_budget_limit", {}),
    "creator_boundaries": ("policy_creator_boundaries", {}),
}

# Properties the engine guarantees structurally; there is nothing to configure.
INHERENT_POLICIES: dict[str, str] = {
    "hard_constraints_override_preferences": (
        "Always true: learned preferences only re-rank candidates that passed the hard "
        "constraints."
    ),
}


def canonicalize(policy: Policy) -> tuple[Policy, str]:
    """Map a corpus alias onto its W2 rule. Returns the policy and a provenance note."""

    alias = CORPUS_ALIASES.get(policy.rule_key)
    if alias is None:
        return policy, ""
    rule_key, renames = alias
    params = {renames[name]: value for name, value in policy.params.items() if name in renames}
    dropped = sorted(name for name in policy.params if name not in renames)
    note = f"corpus key {policy.rule_key!r} read as {rule_key}"
    if dropped:
        note += f"; unused params {dropped}"
    return policy.model_copy(update={"rule_key": rule_key, "params": params}), note


# Most specific last: a later scope overrides an earlier one.
_SCOPE_ORDER = (
    PreferenceScope.AGENCY,
    PreferenceScope.MANAGER,
    PreferenceScope.BRAND,
    PreferenceScope.CREATOR,
    PreferenceScope.DEAL,
)
_SCOPED = {PreferenceScope.BRAND, PreferenceScope.CREATOR, PreferenceScope.DEAL}


class PolicyValidationError(ValueError):
    """A policy that cannot be stored because the engine could not enforce it as written."""

    def __init__(self, code: str, message: str, details: Mapping[str, object] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = dict(details or {})


def validate_policy(policy: Policy) -> None:
    """Raise ``PolicyValidationError`` unless the policy is supported and safe to apply."""

    policy, _ = canonicalize(policy)
    spec = SUPPORTED_POLICIES.get(policy.rule_key)
    detail = {"policy_id": policy.id, "rule_key": policy.rule_key}
    if spec is None:
        raise PolicyValidationError(
            "unsupported_policy",
            f"{policy.rule_key!r} is not a supported policy type. Only predefined policy types "
            "can be configured; arbitrary rules are not executed.",
            {**detail, "supported": sorted(SUPPORTED_POLICIES)},
        )
    if policy.scope in _SCOPED and not policy.scope_id:
        raise PolicyValidationError(
            "invalid_policy",
            f"A {policy.scope.value}-scoped policy needs scope_id.",
            detail,
        )
    if spec.hard and not policy.enabled:
        raise PolicyValidationError(
            "policy_weakening_rejected",
            f"{spec.title} is a hard constraint and cannot be disabled.",
            detail,
        )
    if spec.hard and policy.severity is not ConstraintSeverity.BLOCK:
        raise PolicyValidationError(
            "policy_weakening_rejected",
            f"{spec.title} is a hard constraint; its severity must stay 'block'.",
            detail,
        )
    for name, raw in policy.params.items():
        param = spec.param(name)
        if param is None:
            raise PolicyValidationError(
                "invalid_policy",
                f"{spec.title} has no parameter {name!r}.",
                {**detail, "accepted_params": [p.name for p in spec.params]},
            )
        if param.kind == "text":
            if not isinstance(raw, str) or not param.minimum <= len(raw.strip()) <= param.maximum:
                raise PolicyValidationError(
                    "invalid_policy",
                    f"{name} must be a name of {param.minimum}-{param.maximum} characters.",
                    {**detail, "param": name},
                )
            continue
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise PolicyValidationError(
                "invalid_policy", f"{name} must be a whole number.", {**detail, "param": name}
            )
        if not param.minimum <= raw <= param.maximum:
            raise PolicyValidationError(
                "invalid_policy",
                f"{name} must be between {param.minimum} and {param.maximum}.",
                {**detail, "param": name},
            )


@dataclass(frozen=True)
class PolicyStatus:
    policy_id: str
    rule_key: str
    status: str  # "applied" | "overridden" | "ignored" | "inherent"
    note: str = ""


@dataclass(frozen=True)
class EffectivePolicies:
    """What the engine enforces for one deal."""

    policies: tuple[Policy, ...]
    statuses: tuple[PolicyStatus, ...]
    params: Mapping[str, Mapping[str, int | str]] = field(default_factory=dict)
    version: str = BASE_POLICY_VERSION
    active_obligations: tuple[str, ...] = ()
    unverifiable_rule_keys: tuple[str, ...] = ()
    state_policy_constraints: tuple[str, ...] = ()

    def param(self, rule_key: str, name: str) -> int | str | None:
        return self.params.get(rule_key, {}).get(name)

    @property
    def contradictions(self) -> list[PolicyStatus]:
        return [s for s in self.statuses if "contradict" in s.note]


def _applies(policy: Policy, *, deal_id, creator_id, brand_id, manager_id) -> bool:
    scope_id = policy.scope_id
    if policy.scope is PreferenceScope.AGENCY:
        return True
    if policy.scope is PreferenceScope.MANAGER:
        return scope_id in (None, manager_id)
    target = {
        PreferenceScope.DEAL: deal_id,
        PreferenceScope.CREATOR: creator_id,
        PreferenceScope.BRAND: brand_id,
    }[policy.scope]
    return scope_id is not None and scope_id == target


def _strictest(
    spec: PolicySpec, rows: Sequence[Policy]
) -> tuple[bool, ConstraintSeverity, dict[str, int | str]]:
    enabled = any(row.enabled for row in rows)
    severity = (
        ConstraintSeverity.BLOCK
        if any(row.severity is ConstraintSeverity.BLOCK for row in rows if row.enabled)
        else ConstraintSeverity.WARN
    )
    params: dict[str, int | str] = {}
    for param in spec.params:
        if param.kind == "text":
            names = sorted({str(row.params[param.name]).strip() for row in rows
                            if param.name in row.params})
            if names:
                # W2 holds one active obligation; take a deterministic one (documented limit).
                params[param.name] = names[0]
            continue
        values = [int(row.params[param.name]) for row in rows if param.name in row.params]
        if values:
            params[param.name] = min(values) if param.stricter == "max" else max(values)
    return enabled, severity, params


def _clamp_hard(spec: PolicySpec, params: dict[str, int | str]) -> dict[str, int | str]:
    """Hard rules: a threshold may never be looser than the built-in default."""

    clamped = dict(params)
    for param in spec.params:
        if param.name not in clamped or param.default is None or param.kind != "int":
            continue
        value = clamped[param.name]
        if param.stricter == "max":
            clamped[param.name] = min(value, param.default)
        else:
            clamped[param.name] = max(value, param.default)
    return clamped


def resolve(
    stored: Iterable[Policy],
    *,
    deal_id: str | None = None,
    creator_id: str | None = None,
    brand_id: str | None = None,
    manager_id: str | None = None,
) -> EffectivePolicies:
    """Resolve stored rows into the policies the engine enforces for one deal."""

    statuses: list[PolicyStatus] = []
    by_rule: dict[str, list[Policy]] = {}
    notes: dict[str, str] = {}
    unverifiable: set[str] = set()
    state_constraints: set[str] = set()
    for original in sorted(stored, key=lambda p: p.id):
        if original.rule_key in INHERENT_POLICIES:
            statuses.append(PolicyStatus(original.id, original.rule_key, "inherent",
                                         INHERENT_POLICIES[original.rule_key]))
            continue
        policy, alias_note = canonicalize(original)
        if alias_note:
            notes[policy.id] = alias_note
        applies = _applies(
            policy, deal_id=deal_id, creator_id=creator_id, brand_id=brand_id, manager_id=manager_id
        )
        if applies and original.enabled and original.rule_key in STATE_EVALUATED_POLICY_KEYS:
            state_constraints.add(original.rule_key)
        try:
            validate_policy(policy)
        except PolicyValidationError as exc:
            # Fail closed: an unsupported or weakening row is never applied, and the
            # built-in rule keeps running at its default strength. An enabled
            # unsupported condition is carried into admission so external or
            # committing actions cannot bypass a condition the engine cannot check.
            if (
                applies
                and original.enabled
                and exc.code == "unsupported_policy"
                and original.rule_key not in STATE_EVALUATED_POLICY_KEYS
            ):
                unverifiable.add(original.rule_key)
            statuses.append(PolicyStatus(policy.id, policy.rule_key, "ignored", exc.message))
            continue
        if not applies:
            continue
        by_rule.setdefault(policy.rule_key, []).append(policy)

    effective: list[Policy] = []
    params_out: dict[str, dict[str, int | str]] = {}
    all_active_obligations: list[str] = []
    for rule_key in sorted(by_rule):
        spec = SUPPORTED_POLICIES[rule_key]
        rows = by_rule[rule_key]
        if rule_key == "policy_exclusivity_conflict":
            # Every enabled rival obligation across applicable scopes stays active
            # (two active rival deals are cumulative obligations, not mutually exclusive).
            all_active_obligations = sorted(
                {
                    str(row.params["active_obligation"]).strip()
                    for row in rows
                    if row.enabled
                    and isinstance(row.params.get("active_obligation"), str)
                    and str(row.params["active_obligation"]).strip()
                }
            )
        top = max(_SCOPE_ORDER.index(row.scope) for row in rows)
        winners = [row for row in rows if _SCOPE_ORDER.index(row.scope) == top]
        for row in rows:
            if row not in winners:
                statuses.append(
                    PolicyStatus(row.id, rule_key, "overridden",
                                 f"a more specific {winners[0].scope.value} policy applies")
                )
        enabled, severity, params = _strictest(spec, winners)
        if rule_key == "policy_exclusivity_conflict" and all_active_obligations:
            params["active_obligation"] = all_active_obligations[0]
        note = ""
        if len(winners) > 1:
            distinct = {(w.enabled, w.severity, json.dumps(w.params, sort_keys=True)) for w in winners}
            if len(distinct) > 1:
                note = "contradicts another policy at the same scope; the strictest setting applies"
        if spec.hard:
            enabled, severity, params = True, ConstraintSeverity.BLOCK, _clamp_hard(spec, params)
        for row in winners:
            row_note = "; ".join(part for part in (notes.get(row.id, ""), note) if part)
            statuses.append(PolicyStatus(row.id, rule_key, "applied", row_note))
        params_out[rule_key] = params
        effective.append(
            Policy(
                id=winners[0].id if len(winners) == 1 else "+".join(w.id for w in winners),
                scope=winners[0].scope,
                scope_id=winners[0].scope_id,
                rule_key=rule_key,
                params=dict(params),
                severity=severity,
                enabled=enabled,
            )
        )

    return EffectivePolicies(
        policies=tuple(effective),
        statuses=tuple(statuses),
        params=params_out,
        version=policy_version(effective, active_obligations=tuple(all_active_obligations)),
        active_obligations=tuple(all_active_obligations),
        unverifiable_rule_keys=tuple(sorted(unverifiable)),
        state_policy_constraints=tuple(sorted(state_constraints)),
    )


def policy_version(
    effective: Sequence[Policy], *, active_obligations: Sequence[str] = ()
) -> str:
    """``policies_v1`` when only built-in defaults apply, else ``policies_v1+<fingerprint>``."""

    if not effective:
        return BASE_POLICY_VERSION
    canonical = json.dumps(
        [
            {
                "rule_key": p.rule_key,
                "enabled": p.enabled,
                "severity": p.severity.value,
                "params": dict(sorted(p.params.items())),
                **(
                    {"active_obligations": sorted(active_obligations)}
                    if p.rule_key == "policy_exclusivity_conflict" and len(active_obligations) > 1
                    else {}
                ),
            }
            for p in sorted(effective, key=lambda item: item.rule_key)
        ],
        sort_keys=True,
    )
    return f"{BASE_POLICY_VERSION}+{hashlib.sha256(canonical.encode()).hexdigest()[:10]}"


def context_overrides(effective: EffectivePolicies, derived: Mapping[str, object]) -> dict[str, object]:
    """ActionContext overrides that put policy thresholds in front of the W2 rules.

    ``derived`` is the context W2 derived from the deal state; every threshold is
    combined with it so a policy can only add protection on top of what the
    creator stated (e.g. exclusivity = min(creator max, policy max)).
    """

    overrides: dict[str, object] = {}
    minimum = effective.param("policy_rate_floor", "minimum_cents")
    if minimum is not None:
        overrides["policy_rate_floor_minimum_cents"] = minimum
    max_days = effective.param("policy_exclusivity_limit", "max_days")
    if max_days is not None:
        current = derived.get("exclusivity_max_days")
        overrides["exclusivity_max_days"] = (
            min(int(current), max_days) if isinstance(current, int) else max_days
        )
    cadence = effective.param("policy_followup_cadence", "max_per_window")
    if cadence is not None:
        overrides["max_followups_per_window"] = cadence
    window = effective.param("policy_followup_cadence", "window_business_days")
    if window is not None:
        overrides["followup_window_business_days"] = window
    revisions = effective.param("policy_revision_cap", "max_revisions")
    if revisions is not None:
        overrides["max_revisions"] = revisions
    declared_rivals = list(effective.active_obligations)
    rival = effective.param("policy_exclusivity_conflict", "active_obligation")
    if isinstance(rival, str) and rival not in declared_rivals:
        declared_rivals.append(rival)
    if declared_rivals:
        existing_conflicts = list(derived.get("exclusivity_conflicts") or ())  # type: ignore[arg-type]
        existing_single = derived.get("exclusivity_conflict")
        if isinstance(existing_single, str) and existing_single not in existing_conflicts:
            existing_conflicts.append(existing_single)
        merged_rivals = list(existing_conflicts)
        for item in declared_rivals:
            if item not in merged_rivals:
                merged_rivals.append(item)
        carveouts = tuple(
            str(item) for item in (derived.get("exclusivity_carveouts_granted") or ())  # type: ignore[union-attr]
        )
        unnamed_grant = bool(derived.get("exclusivity_carveout_unnamed", False))
        still_open = uncovered_rivals(merged_rivals, carveouts, unnamed_grant=unnamed_grant)
        overrides["exclusivity_conflicts"] = tuple(merged_rivals)
        overrides["exclusivity_conflict"] = still_open[0] if still_open else None
    net = effective.param("policy_payment_terms_net_cap", "max_net_days")
    if net is not None:
        overrides["payment_terms_net_cap_days"] = net
    return overrides


def catalog() -> list[dict[str, object]]:
    """The supported policy types, as served to the UI and documented."""

    return [
        {
            "rule_key": spec.rule_key,
            "title": spec.title,
            "description": spec.description,
            "hard": spec.hard,
            "default_severity": spec.default_severity.value,
            "can_disable": not spec.hard,
            "params": [
                {
                    "name": p.name,
                    "description": p.description,
                    "minimum": p.minimum,
                    "maximum": p.maximum,
                    "default": p.default,
                    "unit": p.unit,
                    "kind": p.kind,
                    "stricter": {"max": "lower", "min": "higher"}.get(p.stricter, "n/a"),
                }
                for p in spec.params
            ],
        }
        for spec in SUPPORTED_POLICIES.values()
    ]
