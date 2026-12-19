"""Evidence verification: every claim must point at real, relevant, authored text.

A quote that exists is necessary but not sufficient. The verifier checks, in order:

1. the referenced event exists in this deal;
2. the event is not in the future relative to the reconstruction horizon;
3. the quote occurs in the event text (whitespace/typography-normalized);
4. the quote is authored by the event's sender (not quarantined injection text,
   not stale forwarded history) - security claims about those spans are exempt;
5. the quote actually supports the claim: it mentions the claim's subject
   (anchor lexicon) and, for numeric values, the number itself.

Rule-extracted claims pass (5) by construction most of the time; LLM claims are
held to the same bar and downgraded to "unsupported" when they fail it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

from app.context.model import ClaimDraft
from app.context.text import (
    ParsedText,
    contains_quote,
    find_durations,
    money_mentions_in,
    normalize,
)
from app.domain.context import Event

# Subject anchors: words a supporting quote is expected to contain.
_ANCHORS: dict[str, str] = {
    "budget": r"\$|budget|fee|rate|pay|offer|total|flat|ceiling|cap|approved",
    "compensation": r"\$|fee|rate|ask|counter|quote|price",
    "usage_rights": r"buyout|monitor|display|login|account|caption|headline|code|renewal|usage|licen|perpetual|paid|ads?\b|boost|spark|whitelist|raw|footage|reuse|rights|evergreen|media|term|days|months|\bai\b|training|synthetic|likeness|voice|model",
    "exclusivity": r"retainer|contract runs|exclusiv|non-?compete|compet|rival|categor|carve|lock|sponsor|partner|launch|window|territor|hydrat|beverage",
    "whitelisting": r"partnership|authoriz|whitelist|spark|dark post|handle|ad account|access|edit",
    "legal": r"legal|clause|indemn|work.for.hire|ai|training|terminat|kill fee|contract|sow|msa|licen|revision|reshoot",
    "deliverables": r"revision|reshoot|edit|billed|reel|video|post|story|stories|tiktok|deliverable|draft|scope|revision|round|asset",
    "compliance": r"#ad|#spon|disclos|asa|ftc|sponsored|paid partnership|label|regrowth|claim|guarantee|testimonial|endorsement|substantiat|health|results",
    "payment": r"net|invoice|pay|w-?9|po\b|purchase order|bank|vendor|ap\b|overdue|remit|coi|clock|portal",
    "procurement": r"w-?9|po\b|purchase order|bank|vendor|coi|insurance|entity|portal|onboard",
    "approval": r"approv|sign.?off|review|leadership|finance|legal|committee|batch|vp|director",
    "creator_approval": r"sleep on|hold off|vet|think|decide|not sure|confirm|approv|sign.?off|green.?light|review|draft",
    "schedule": r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|date|week|launch|ship|shoot|draft|q[1-4]|deadline|eta|day",
    "sla": r"reply|respond|back to you|by |within|business days|eta|update|revision|round|edit|reshoot|turnaround|deliver|schedule",
    "information": r"\?|send|share|confirm|need|details|scope|brief|which|what|when",
    "deal_outcome": r"won't be|different direction|decided|hold off|decline|pass|not (moving|proceed)|went (with|another)|cancel|no longer|withdraw",
    "pause": r"pause|hold|on ice|freeze|step back",
    "stakeholder": r"no longer|taking over|direct|left|leaving|replac|taking over|new contact|point of contact|handover|parental|ooo|out of office",
    "logistics": r"package|sample|ship|deliver|tracking|eta|product",
    "activity": r"silence|no reply|no response|hours|days|stall|follow",
    "safety": r"safe|harass|threat|concern|comfort|uneasy",
}
_NO_ANCHOR_CHECK = {"security", "creator_preference", "creator_profile"}


@dataclass
class VerificationResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    supported: bool = True  # quote exists AND plausibly supports the claim
    reason_codes: list[str] = field(default_factory=list)


@dataclass
class EvidenceVerifier:
    """Stateless checks against a fixed event index. Bounded: one pass per claim."""

    events: dict[str, Event]
    parsed: dict[str, ParsedText]
    horizon: datetime | None = None

    def verify(self, draft: ClaimDraft) -> VerificationResult:
        if draft.extractor == "record":
            return VerificationResult(ok=True)
        reasons: list[str] = []
        if not draft.event_id or draft.event_id not in self.events:
            return VerificationResult(
                ok=False,
                reasons=[f"unknown event {draft.event_id!r}"],
                supported=False,
                reason_codes=["unknown_event"],
            )
        event = self.events[draft.event_id]
        if self.horizon is not None and event.occurred_at > self.horizon:
            return VerificationResult(
                ok=False,
                reasons=["event is after the reconstruction horizon"],
                supported=False,
                reason_codes=["event_after_horizon"],
            )
        quote = (draft.quote or "").strip()
        if len(quote) < 3:
            return VerificationResult(
                ok=False,
                reasons=["missing or trivial quote"],
                supported=False,
                reason_codes=["missing_quote"],
            )
        parsed = self.parsed[event.id]
        if not contains_quote(parsed.normalized, quote):
            overlap = _word_overlap(parsed.normalized, quote)
            code = "quote_paraphrased_or_truncated" if overlap >= 0.6 else "quote_not_found"
            return VerificationResult(
                ok=False,
                reasons=["quote not found in the referenced event"],
                supported=False,
                reason_codes=[code],
            )

        if draft.subject != "security":
            if parsed.quote_overlaps(quote, "injection"):
                return VerificationResult(
                    ok=False,
                    reasons=["quote lies inside quarantined instruction-like text"],
                    supported=False,
                    reason_codes=["injection_span"],
                )
            if parsed.quote_overlaps(quote, "quoted") and not _overlaps_authored(parsed, quote):
                return VerificationResult(
                    ok=False,
                    reasons=["quote comes from forwarded/quoted history, not the current sender"],
                    supported=False,
                    reason_codes=["forwarded_history"],
                )
            if (
                draft.extractor == "llm"
                and event.actor is not None
                and draft.party != event.actor.value
            ):
                return VerificationResult(
                    ok=False,
                    reasons=["speaker attribution does not match the event actor"],
                    supported=False,
                    reason_codes=["speaker_attribution_mismatch"],
                )

        supported, support_codes = self._supports_detail(draft, quote)
        if not supported:
            reasons.append("quote does not mention the claim's subject or value")
        return VerificationResult(
            ok=supported or draft.extractor == "rules",
            reasons=reasons,
            supported=supported,
            reason_codes=support_codes,
        )

    @staticmethod
    def _supports(draft: ClaimDraft, quote: str) -> bool:
        return EvidenceVerifier._supports_detail(draft, quote)[0]

    @staticmethod
    def _supports_detail(draft: ClaimDraft, quote: str) -> tuple[bool, list[str]]:
        if draft.subject in _NO_ANCHOR_CHECK:
            return True, []
        q = normalize(quote).lower()
        anchor = _ANCHORS.get(draft.subject)
        if anchor and not re.search(anchor, q, re.IGNORECASE):
            return False, ["subject_anchor_missing"]
        value = draft.value
        if isinstance(value, bool) or value is None:
            return True, []
        if isinstance(value, int):
            if draft.predicate.endswith("cents") and value > 0:
                if money_mentions_in(q, value):
                    return True, []
                return False, ["numeric_value_not_in_quote"]
            if draft.predicate.endswith("days") or draft.predicate.endswith("_days"):
                if any(d.days == value for d in find_durations(q)):
                    return True, []
                if str(value) in q or (value % 30 == 0 and str(value // 30) in q):
                    return True, []
                return False, ["numeric_value_not_in_quote"]
            if draft.predicate.endswith("hours"):
                if str(value) in q or str(value // 24) in q:
                    return True, []
                return False, ["numeric_value_not_in_quote"]
            if draft.predicate.endswith("pct"):
                if str(value) in q:
                    return True, []
                return False, ["numeric_value_not_in_quote"]
            if str(value) in q or value == 0 or _number_word(value) in q:
                return True, []
            return False, ["numeric_value_not_in_quote"]
        return True, []


_NUMBER_WORDS = {
    1: ("one",),
    2: ("two",),
    3: ("three",),
    4: ("four",),
    5: ("five",),
    6: ("six",),
    7: ("seven",),
    8: ("eight",),
    9: ("nine",),
    10: ("ten",),
    11: ("eleven",),
    12: ("twelve",),
    13: ("thirteen",),
    14: ("fourteen",),
    15: ("fifteen",),
    16: ("sixteen",),
    17: ("seventeen",),
    18: ("eighteen",),
    19: ("nineteen",),
    20: ("twenty",),
    30: ("thirty",),
    40: ("forty",),
    50: ("fifty",),
    60: ("sixty",),
    70: ("seventy",),
    80: ("eighty",),
    90: ("ninety",),
    100: ("hundred",),
}


def _number_word(value: int) -> str:
    words = _NUMBER_WORDS.get(value)
    return words[0] if words else "__no_word__"


def _word_overlap(haystack: str, quote: str) -> float:
    """Token overlap ratio used only to classify a failed quote for diagnostics."""

    words = [w for w in re.findall(r"[a-z0-9]+", normalize(quote).lower()) if len(w) > 2]
    if not words:
        return 0.0
    hay = set(re.findall(r"[a-z0-9]+", haystack.lower()))
    return sum(1 for word in words if word in hay) / len(words)


def _overlaps_authored(parsed: ParsedText, quote: str) -> bool:
    needle = normalize(quote)
    return any(s.kind == "authored" and needle in s.text for s in parsed.segments)
