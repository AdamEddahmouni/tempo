"""Deterministic, sentence-level claim extraction.

Each authored sentence of an event (never forwarded history, never quarantined
instructions) is matched against small lexicons for the commercial, legal,
operational and conversational facts that matter in creator-brand deals. Every
draft carries the exact sentence as its quote, its asserting party and a
modality (proposed / agreed / rejected / hearsay / stated / retracted).

The extractor is deliberately generic: lexicons describe how these facts are
expressed, not specific scenarios. Anything it cannot read is left to the
optional LLM extractor (whose output is verified the same way) or recorded as
unknown downstream.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from app.context.model import AGREED, HEARSAY, PROPOSED, REJECTED, RETRACTED, STATED, ClaimDraft
from app.context.sources import SourceProfile
from app.context.text import ParsedText, find_dates, find_durations, find_money
from app.domain.context import DealBundle, Event, PartyRole

I = re.IGNORECASE

USAGE_RE = re.compile(
    r"\b(usage|rights?|licen[cs]e\w*|paid[- ]?(?:media|social|ads?|usage|distribution|rights|reuse|edits)|"
    r"ads?|ad[- ]use|boost\w*|spark|dark[- ]post\w*|whitelist\w*|partnership ad|reuse|remix\w*|"
    r"distribution|raw|cutdowns?|display|monitors?|gallery|buyout|perpetual\w*|evergreen|"
    r"homepage|forever|irrevocable)\b",
    I,
)
EXCL_RE = re.compile(
    r"\b(exclusiv\w*|non-?compete|category lock|lock(?:s|ed|ing)?|carve[- ]?outs?)\b", I
)
PERPETUAL_RE = re.compile(
    r"\b(perpetual\w*|perpetuity|evergreen|no[- ]expiry|no sunset|forever|open[- ]ended|"
    r"unlimited(?: perpetual)?(?: paid)? (?:usage|ad rights|rights)|irrevocable|without renewal fees?|"
    r"continuously|hereafter devised)\b",
    I,
)
PAID_MEDIA_RE = re.compile(
    r"\b(paid[- ]?(?:(?:[a-z]+\s+){0,2})?(?:media|social|ads?|usage|distribution|rights|reuse|edits|"
    r"amplification|whitelisting|posts?|promotion)|"
    r"ad[- ]use|boost(?:ed|ing)?|spark(?: ads?| codes?)?|dark[- ]?post\w*|whitelist\w*|partnership ads?)\b",
    I,
)
PAID_MEDIA_NEG_RE = re.compile(
    r"\b(?:"
    r"(?:no|without|excluding|exclude[sd]?|never)\s+(?:any\s+)?"
    r"(?:paid[- ]?(?:media|social|ads?|usage|distribution|rights|reuse|edits|amplification|whitelisting)|"
    r"ad[- ]?use|boost(?:ed|ing|s)?|spark(?: ads?| codes?)?|dark[- ]?post\w*|whitelist\w*|partnership ads?)"
    r"|(?:paid[- ]?(?:media|social|ads?|usage|distribution|rights|reuse|edits|amplification)|"
    r"ad[- ]?use|boost(?:ed|ing|s)?|spark(?: ads?| codes?)?|dark[- ]?post\w*|whitelist\w*|partnership ads?)"
    r"\s+(?:is|are|was|were)?\s*not\s+"
    r"(?:included|allowed|permitted|needed|required|requested|part of)"
    r"|(?:do(?:es)? not|don't|doesn't|won't|will not|not)\s+"
    r"(?:need|require|want|include|request|requesting|allow|permitting?|authorize)\s+(?:any\s+)?"
    r"(?:paid[- ]?(?:media|social|ads?|usage|distribution|rights|reuse|edits|amplification)|"
    r"ad[- ]?use|boost(?:ed|ing|s)?|spark(?: ads?| codes?)?|dark[- ]?post\w*|whitelist\w*|partnership ads?)"
    r")\b",
    I,
)
_ORGANIC_ONLY_RE = re.compile(r"\borganic[- ]?only\b", I)
_NOT_ORGANIC_ONLY_RE = re.compile(r"\bnot\s+(?:just\s+)?organic[- ]?only\b", I)
BUNDLE_RE = re.compile(
    r"\b(including|includes|inclusive of|covers? (?:the )?paid|at no additional (?:charge|cost|fee)|"
    r"no additional (?:charge|fee)|zero uplift|for no extra|no extra money|all-in|total with|for free|"
    r"at no extra|without (?:further )?compensation|without renewal fees|for zero extra|free unlimited|"
    r"flat including|not for free|for zero)\b",
    I,
)
USAGE_FEE_DEMAND_RE = re.compile(
    r"(needs? to be a paid|paid line item|quoted separately|priced separately|separate (?:tiered )?fee|"
    r"paid add-?on|separate line|not for free|for free inside|no free|zero uplift|for no extra money|"
    r"for zero extra|for free)",
    I,
)
CEILING_RE = re.compile(
    r"\b(cap(?:ped)?|ceiling|maximum|max budget|strictly|not a penny more|no extra budget|best and final|"
    r"hard limit|can't go (?:higher|above)|no more than)\b",
    I,
)
AGREE_RE = re.compile(
    r"\b(confirmed|confirm on our side|aligned|locking|agreed|approved|approve|executed|signed|we're set|"
    r"set at|locked in|good to go|everything looks aligned)\b",
    I,
)
HEARSAY_RE = re.compile(
    r"\b(verbally told me|told me|heard (?:it )?(?:secondhand|from)|secondhand|second-hand|rumou?r\w*|"
    r"apparently|word is|i heard|nothing directly from)\b",
    I,
)
SPECULATIVE_RE = re.compile(r"\b(might|maybe|possibly|perhaps|i think|not sure whether)\b", I)
REJECT_RE = re.compile(
    r"(not comfortable|\bnever\b|no free|doesn't work|does not work|don't work|can't|cannot|can not|"
    r"won't|absolutely no|only okay with|only willing|refuse|not okay|no rewritten|no account-level|"
    r"wipes out|blocks? (?:my|the)|locks me out|doesn't fit|whoa|hard pass|doesn't work for me|"
    r"below what i take|is below|\breject(?:s|ed|ing)?\b|\bdeclin(?:e|es|ed|ing)\b|\bhard no\b|"
    # "X is a no" / "paid ads are a firm no" is a refusal; "a no-brainer" is not.
    r"\b(?:is|are|'s|was|were)\s+a\s+(?:firm\s+|flat\s+|definite\s+|clear\s+)?no\b(?!-)|"
    r"\b(?:let'?s|i'?ll|we'?ll|i have to)\s+pass\b|\bpass on (?:this|the|it)\b|\bnot interested\b|"
    r"\bno thanks\b|\bwalk away\b|\b(?:do not|don'?t|won'?t|will not|cannot|can'?t)\s+"
    r"(?:want|use|run|post|allow|permit|grant)\b|\bwithout (?:my )?consent\b|"
    r"(?:do not|don't|won't|will not|cannot|can't) (?:agree|accept|sign)\b|"
    r"not (?:willing|agreeing) to|unwilling to)",
    I,
)

# Non-cash consideration is not cash against the creator's rate floor.
_NONCASH_RE = re.compile(
    r"\b(non[- ]?cash|in[- ]kind|barter|contra|store credit|gift cards?|bonus|equity|"
    r"revenue[- ]?share|rev[- ]?share|affiliate commission|commission on sales|"
    r"free product|product allowance|product gifting|gifted product|exposure|trade[- ]?out|"
    r"sponsored trip|service trade|merch allowance|credit toward)\b",
    I,
)
_NONCASH_CONTEXT_RE = re.compile(
    r"(\$|offer|pay|fee|compensat|bundle|instead|in addition|package|deal|bonus|consideration|"
    r"sweeten|perk|extra|throw in|include|inclusive)",
    I,
)
_CONSENT_REVOKE_RE = re.compile(
    r"\b(revok\w*|withdr[ae]w\w*|rescind\w*|take back|cancel(?:l?ing)? (?:my|the) consent|"
    r"pull(?:ing)? (?:my|the) (?:consent|approval|sign-?off)|no longer (?:consent|approve|want you|want my)|"
    r"changed my mind|stop using my (?:content|face|likeness|image|voice|material)|"
    r"do not use my (?:content|face|likeness|image|voice|material)|"
    r"don'?t use my (?:content|face|likeness|image|voice|material)|"
    r"remove my (?:content|likeness|image)|delete my (?:content|likeness))\.?\b",
    I,
)
_CONSENT_REVOKE_OBJECT_RE = re.compile(
    r"\b(consent|approval|sign-?off|permission|authorization|authorisation|rights?|usage|"
    r"likeness|content|face|image|voice|material|campaign|ads?|partnership|deal|shoot|license|licence)\b",
    I,
)
_CONSENT_GRANT_RE = re.compile(
    r"\b(i\s+(?:hereby\s+)?(?:approve|consent|agree|accept)|i'?m\s+(?:in|okay with|ok with|happy with|approved)|"
    r"countersign(?:ed)?|go ahead|green[- ]?light|you have my (?:consent|approval|permission|blessing)|"
    r"(?:consent|approval|permission) (?:is )?granted|approved\s+(?:the\s+)?(?:final\s+)?terms|"
    r"i\s+approve\s+(?:the\s+)?(?:deal|terms|sow|contract|offer|campaign))\b",
    I,
)
_CONSENT_CONDITIONAL_RE = re.compile(
    r"\b(once|if|unless|until|pending|subject to|provided that|as long as|after\s+\w+\s+(?:signs?|approves?|clears?)|waiting on|before\s+\w+\s+(?:signs?|approves?))\b",
    I,
)
RETRACT_RE = re.compile(
    r"\b(retract\w*|withdr[ae]w\w*|ignore (?:our|the) earlier|no longer (?:need|require)s?|drops? (?:the|its) "
    r"(?:perpetual|demand|ask))\b",
    I,
)
CONDITIONAL_RE = re.compile(r"\b(or|unless|if)\b", I)


_CLAUSE_SEP_RE = re.compile(
    r"\s*(?:;|,\s+(?:and\s+)?|\bbut\b|\bplus\b|\s-\s|\balso\b|"
    r"\band\s+(?=(?:finance|legal|we|they|our|i|the brand|their|a \d|an? \d+)\b))\s*",
    I,
)


def _clause_spans(sentence: str) -> list[tuple[int, int, str]]:
    spans: list[tuple[int, int, str]] = []
    cursor = 0
    for sep in _CLAUSE_SEP_RE.finditer(sentence):
        if sep.start() > cursor:
            spans.append((cursor, sep.start(), sentence[cursor : sep.start()]))
        cursor = sep.end()
    if cursor < len(sentence):
        spans.append((cursor, len(sentence), sentence[cursor:]))
    return [s for s in spans if len(s[2].strip()) > 2]


def _clauses(sentence: str) -> list[str]:
    return [text for _, _, text in _clause_spans(sentence)]


def _nearest_topic(text: str, pos: int) -> str | None:
    """Which topic keyword (usage vs exclusivity) sits closest to ``pos``."""
    best: tuple[int, str] | None = None
    for topic, pattern in (("usage", USAGE_RE), ("exclusivity", EXCL_RE)):
        for m in pattern.finditer(text):
            if topic == "usage" and m.group(0).lower() in ("lock", "locks"):
                continue
            distance = min(abs(m.start() - pos), abs(m.end() - pos))
            if best is None or distance < best[0]:
                best = (distance, topic)
    return best[1] if best else None


def _first(pattern: re.Pattern[str], text: str) -> re.Match[str] | None:
    return pattern.search(text)


class _Ctx:
    def __init__(self, event: Event, profile: SourceProfile, sentence: str, out: list[ClaimDraft]):
        self.event = event
        self.profile = profile
        self.party = profile.party.value if profile.party else None
        self.sentence = sentence
        self.sl = sentence.lower()
        self.out = out
        self.question = "?" in sentence

    def clause_at(self, pos: int) -> str:
        for start, end, text in _clause_spans(self.sentence):
            if start <= pos < end:
                return text
        return self.sentence

    def _governing_clause(self, text: str) -> str:
        if self._has_own_markers(text):
            return text
        spans = _clause_spans(self.sentence)
        idx = next((i for i, (_, _, t) in enumerate(spans) if t == text or text in t), None)
        if idx is None:
            return self.sentence
        for _, _, prev in reversed(spans[:idx]):
            if self._has_own_markers(prev):
                return prev
        return self.sentence

    def _has_own_markers(self, text: str) -> bool:
        return bool(
            RETRACT_RE.search(text)
            or REJECT_RE.search(text)
            or AGREE_RE.search(text)
            or HEARSAY_RE.search(text)
        )

    @property
    def brand(self) -> bool:
        return self.party == PartyRole.BRAND.value

    @property
    def creator_side(self) -> bool:
        return self.party in (PartyRole.CREATOR.value, PartyRole.MANAGER.value)

    def modality(self, text: str | None = None) -> str:
        # A clause with its own markers is judged on them; an unmarked clause inherits
        # from the nearest preceding marked clause (else the whole sentence).
        # Sentence-wide properties (hearsay, contract state, system source) still apply.
        t = (self._governing_clause(text) if text else self.sentence).lower()
        if self.party == PartyRole.SYSTEM.value:
            return STATED
        if HEARSAY_RE.search(self.sl):
            return HEARSAY
        if self.profile.contract_state == "executed":
            return AGREED
        if self.profile.contract_state == "draft":
            return PROPOSED
        if self.brand and RETRACT_RE.search(t):
            return RETRACTED
        if self.creator_side and REJECT_RE.search(t):
            return REJECTED
        if AGREE_RE.search(t) and "?" not in t:
            return AGREED
        if self.brand or self.creator_side:
            return PROPOSED
        return STATED

    def emit(
        self,
        subject: str,
        predicate: str,
        value: object,
        modality: str | None = None,
        rationale: str = "",
    ) -> None:
        self.out.append(
            ClaimDraft(
                subject=subject,
                predicate=predicate,
                value=value,  # type: ignore[arg-type]
                modality=modality or self.modality(),
                party=self.party,
                event_id=self.event.id,
                quote=self.sentence,
                extractor="rules",
                rationale=rationale,
            )
        )


# --- Topic extractors -------------------------------------------------------


def _money(c: _Ctx) -> None:
    sl = c.sl
    if c.brand:
        pending = re.search(
            r"\b(budget|spend|line|funds)\b[^.]{0,60}(?:hasn'?t|has not|not yet|isn'?t|is not|never)\b[^.]{0,30}"
            r"(?:come back|been)?\s*(?:green|approved|cleared|confirmed)|"
            r"\b(?:budget|spend|funds|line)\b[^.]{0,40}(?:pending|awaiting|waiting (?:on|for))\b[^.]{0,30}"
            r"(?:approval|sign-?off|clearance)|\b(?:budget|spend)\b[^.]{0,20}\bnot approved\b|"
            r"subject to (?:budget |internal )?approval|pending (?:budget |internal )?approval",
            sl,
        )
        settled = re.search(
            r"\b(?:never (?:the )?blocker|not (?:the )?blocker|fully approved|formally approved)\b", sl
        )
        approved = re.search(
            r"\b(?:budget|spend|line|funds)\b[^.]{0,40}\b(?:fully|formally)?\s*approved\b|"
            r"\b(?:fully|formally)\s+approved\b[^.]{0,30}(?:budget|spend|line|funds)|"
            r"\b(?:budget|spend|line|funds)\b[^.]{0,25}\b(?:is |was |now )?(?:approved|cleared|signed off|all set)\b|"
            r"\b(?:approved|cleared)\b[^.]{0,20}\b(?:budget|spend|line|funds)\b",
            sl,
        )
        if pending and not settled:
            c.emit("budget", "approved", False, STATED, "budget is not yet approved")
        elif approved and not re.search(r"\b(?:not|never|isn'?t|hasn'?t|un)\s*approved\b", sl):
            c.emit("budget", "approved", True, STATED, "budget is approved")
    amounts = find_money(c.sentence)
    if not amounts:
        return
    main_done = False
    for m in amounts:
        if m.cents <= 0:
            continue
        pre = c.sl[max(0, m.start - 45) : m.start]
        post = c.sl[m.end : m.end + 55]
        if re.search(r"(coi|insurance|invoice|inv-|deposit|payout)", pre[-25:] + post[:25]):
            continue
        if re.search(r"\b(extra|additional|incremental|another)\s*$", pre):
            continue
        if re.search(r"\b(under|over|above|below|up to|exceeding)\s*$", pre):
            continue
        usage_after = bool(USAGE_RE.search(post[:45])) and bool(
            re.search(r"^\s*(?:for|ad[- ]use|in usage|usage|\()", post)
        )
        usage_fee = (
            (re.search(r"(plus|\+|including|and)\s*$", pre) and usage_after)
            or re.search(r"^\s*(?:ad[- ]use|usage) fee", post)
            or (
                c.creator_side
                and re.search(
                    r"(usage|licen[cs]e|paid[- ]\w+|rights)[\w ,-]{0,40}(at|priced at|need)\s*\+?\s*$",
                    pre,
                )
            )
            or (c.creator_side and usage_after and re.search(r"(separately|quoted|priced)", pre))
        )
        if usage_fee:
            if c.brand:
                c.emit(
                    "usage_rights",
                    "compensation_cents",
                    m.cents,
                    rationale="separate fee for usage",
                )
            elif c.creator_side:
                c.emit(
                    "usage_rights",
                    "fee_ask_cents",
                    m.cents,
                    PROPOSED,
                    "creator-side price for usage",
                )
            continue
        if main_done:
            continue
        main_done = True
        if c.brand:
            if c.question and not re.search(r"\b(we can|we have|we're|our)\b", c.sl):
                c.emit("budget", "cents", m.cents, PROPOSED, "brand question naming a fee")
            else:
                mod = c.modality(c.clause_at(m.start))
                if mod == RETRACTED:
                    mod = PROPOSED
                c.emit("budget", "cents", m.cents, mod, "brand-stated amount")
            if CEILING_RE.search(c.sentence):
                c.emit(
                    "budget", "hard_ceiling_cents", m.cents, STATED, "brand states a hard ceiling"
                )
            if re.search(r"\bgross\b", c.sl) and re.search(r"(fee|commission)", c.sl):
                c.emit("compensation", "gross_vs_net", "gross_incl_agency_fee", STATED)
                pct = re.search(r"(\d{1,2}(?:\.\d)?)\s*%\s*(?:agency\s+)?(?:fee|commission)", c.sl)
                if pct:
                    c.emit(
                        "compensation",
                        "agency_fee_pct",
                        float(pct.group(1)),
                        STATED,
                        "agency commission included in the brand's gross figure",
                    )
        elif c.creator_side:
            if REJECT_RE.search(c.clause_at(m.start)) and not re.search(r"\bbelow\b", c.sl):
                c.emit(
                    "budget",
                    "cents",
                    m.cents,
                    REJECTED,
                    "creator side rejects this amount for the scope",
                )
                continue
            if REJECT_RE.search(c.sl) or re.search(r"\bbelow\b", c.sl):
                continue
            if c.party == "creator" and re.search(r"\b(base|floor|minimum|my rate)\b", c.sl):
                c.emit("compensation", "floor_cents", m.cents, STATED, "creator states their floor")
            else:
                c.emit("compensation", "ask_cents", m.cents, PROPOSED, "creator-side ask")
    if c.creator_side and re.search(r"\bbelow\b.{0,40}\b(floor|what i take|minimum|rate)\b", c.sl):
        c.emit(
            "compensation",
            "offer_below_floor",
            True,
            STATED,
            "creator side says the offer is below floor",
        )
        if re.search(r"(commission|gross|net\b)", c.sl):
            c.emit("compensation", "gross_vs_net", "gross_incl_agency_fee", STATED)


def _noncash(c: _Ctx) -> None:
    if not (c.brand or c.creator_side or c.party == PartyRole.MANAGER.value):
        return
    for clause in _clauses(c.sentence):
        cl = clause.lower()
        match = _NONCASH_RE.search(cl)
        if not match:
            continue
        if not _NONCASH_CONTEXT_RE.search(c.sentence):
            continue
        mod = c.modality(clause)
        if mod in (RETRACTED, HEARSAY) and c.brand:
            continue
        subject = "budget" if c.brand else "compensation"
        c.emit(
            subject,
            "noncash_offered",
            True,
            mod,
            "non-cash consideration offered alongside cash",
        )
        c.emit(
            subject,
            "noncash_type",
            match.group(1).lower(),
            mod,
            "type of non-cash consideration offered",
        )


def _usage(c: _Ctx) -> None:
    sentence_has_fee = any(
        re.search(r"(plus|\+|including)\s*$", c.sl[max(0, m.start - 12) : m.start])
        for m in find_money(c.sentence)
    )
    all_durations = find_durations(c.sentence)
    if (
        c.brand
        and len(all_durations) > 1
        and re.search(
            r"(tweak|extend|option|options|either|alternat|another window|window to .{0,30}or)",
            c.sl,
        )
        and re.search(r"(paid|usage|licen|ads?|boost|spark|social|reuse|gallery|window|organic)", c.sl)
    ):
        option_mod = c.modality(c.sentence)
        c.emit(
            "usage_rights",
            "offer_option_days",
            max(item.days for item in all_durations),
            option_mod,
            "brand offered alternative usage windows including a longer term",
        )
    for clause in _clauses(c.sentence):
        cl = clause.lower()
        usage = bool(USAGE_RE.search(cl)) or bool(PERPETUAL_RE.search(cl))
        if not usage:
            continue
        excl_only = bool(EXCL_RE.search(cl)) and not re.search(
            r"(paid|usage|licen|ads?\b|boost|spark|dark|reuse|distribution|perpetual|evergreen|raw)",
            cl,
        )
        if excl_only:
            continue
        if re.search(r"(train\w* .{0,30}(ai|model)|synthetic (voice|likeness))", cl):
            continue  # AI/likeness training is a legal term, handled separately
        mod = c.modality(clause)
        if PERPETUAL_RE.search(cl):
            if c.brand and RETRACT_RE.search(cl):
                c.emit("usage_rights", "perpetual", True, RETRACTED, "brand retracts perpetual ask")
            elif c.creator_side and (REJECT_RE.search(cl) or REJECT_RE.search(c.sl)):
                c.emit(
                    "usage_rights",
                    "perpetual",
                    True,
                    REJECTED,
                    "creator side rejects perpetual usage",
                )
            elif c.creator_side and USAGE_FEE_DEMAND_RE.search(c.sl):
                c.emit(
                    "usage_rights",
                    "compensation_cents",
                    0,
                    REJECTED,
                    "creator side requires paid usage",
                )
            else:
                c.emit("usage_rights", "perpetual", True, mod)
                c.emit("usage_rights", "term", "perpetual", mod)
        if PAID_MEDIA_RE.search(cl):
            negated_paid = bool(PAID_MEDIA_NEG_RE.search(cl)) or (
                bool(_ORGANIC_ONLY_RE.search(cl))
                and not _NOT_ORGANIC_ONLY_RE.search(cl)
            )
            if c.brand and (RETRACT_RE.search(cl) or negated_paid):
                c.emit(
                    "usage_rights",
                    "paid_media",
                    True,
                    RETRACTED,
                    "brand retracts or excludes paid-media ask",
                )
            elif (
                c.creator_side
                and re.search(
                    r"(only willing to consider|willing to consider|open to|happy to|okay with)"
                    r"[^.]{0,100}\b(separate|paid[- ]ad pricing|fee|pricing)\b",
                    cl,
                )
            ):
                c.emit(
                    "usage_rights",
                    "paid_media",
                    True,
                    PROPOSED,
                    "creator conditions paid-media usage on separate pricing",
                )
            elif (
                c.creator_side
                and (negated_paid or REJECT_RE.search(cl))
                and not USAGE_FEE_DEMAND_RE.search(cl)
                and not re.search(r"(\+\s?\$|need\w*\s+\+?\$)", cl)
            ):
                c.emit(
                    "usage_rights",
                    "paid_media",
                    True,
                    REJECTED,
                    "creator side rejects paid-media usage",
                )
            elif (
                c.brand or c.profile.contract_state in ("draft", "executed")
            ) and not negated_paid:
                c.emit(
                    "usage_rights",
                    "paid_media",
                    True,
                    mod,
                    "brand requests paid-media usage",
                )
        durations = [
            d
            for d in find_durations(clause)
            if d.days >= 7 and _nearest_topic(clause, d.start) == "usage"
        ]
        if durations and not re.search(r"(business days|net\b|within|hours|no reply)", cl):
            d = durations[0]
            if not PERPETUAL_RE.search(cl) and re.search(
                r"(paid|usage|licen|ads?|boost|spark|dark|social|reuse|gallery|distribution|remix|window|organic)",
                cl,
            ):
                c.emit("usage_rights", "duration_days", d.days, mod)
                c.emit("usage_rights", "term", f"{d.days}d", mod)
                if c.brand and len(durations) > 1 and re.search(
                    r"(tweak|extend|option|options|either|alternat|another window|or\s+\d+\s*(?:day|days|d\b))",
                    cl,
                ):
                    c.emit(
                        "usage_rights",
                        "offer_option_days",
                        max(item.days for item in durations),
                        mod,
                        "brand offered alternative usage windows including a longer term",
                    )
        if (
            c.brand
            and BUNDLE_RE.search(cl)
            and not sentence_has_fee
            and re.search(r"(paid|ads?|usage|rights|licen|remix|distribution|reuse)", cl)
        ):
            c.emit("usage_rights", "compensation_cents", 0, mod, "usage bundled into the flat fee")
        if c.creator_side and USAGE_FEE_DEMAND_RE.search(cl) and not PERPETUAL_RE.search(cl):
            c.emit(
                "usage_rights",
                "compensation_cents",
                0,
                REJECTED,
                "creator side requires paid usage",
            )
        if re.search(r"\braw\b|unedited", cl):
            negated = bool(
                re.search(r"\b(no raw|never hand over raw|without raw|no unedited)\b", cl)
            )
            if c.creator_side and (negated or REJECT_RE.search(c.sl)):
                c.emit(
                    "usage_rights",
                    "raw_footage_included",
                    True,
                    REJECTED,
                    "creator refuses free raw footage",
                )
            elif negated:
                c.emit("usage_rights", "raw_footage_included", False, mod)
            else:
                c.emit("usage_rights", "raw_footage_included", True, mod)
        if re.search(
            r"(store monitors?|display banners?|end-cap|retail partner|in-store|out-of-home)", cl
        ):
            c.emit(
                "usage_rights",
                "retail_display_unpriced",
                True,
                mod,
                "retail display usage requested",
            )
        if c.brand and re.search(r"(remix\w*|all media|across email, web)", cl):
            c.emit("usage_rights", "scope_extension", clause.strip(), mod, "usage scope extended")
        if re.search(
            r"(still boosting|kept running|past the .{0,20}expir|days past .{0,30}licen)", cl
        ):
            c.emit(
                "usage_rights",
                "license_overrun",
                True,
                STATED,
                "usage continuing past licence expiry",
            )


def _whitelisting(c: _Ctx) -> None:
    sl = c.sl
    rejecting = c.creator_side and bool(REJECT_RE.search(sl))
    if re.search(r"(account[- ]level|business manager|\blogins?\b)", sl):
        c.emit("whitelisting", "access_level", "account_level", REJECTED if rejecting else None)
    if re.search(r"(content[- ]level|spark codes?)", sl) and c.creator_side and not rejecting:
        c.emit(
            "whitelisting",
            "access_level",
            "content_level",
            PROPOSED,
            "creator-acceptable access level",
        )
    if re.search(
        r"(alternate headlines|rewrit\w* claims|edit\w* (?:the )?copy|unapproved edits|dark-post copy)",
        sl,
    ):
        c.emit("whitelisting", "copy_edit_without_approval", True, REJECTED if rejecting else None)
    if re.search(r"(open ad-spend cap|uncapped (?:ad[- ])?spend|no spend cap)", sl):
        c.emit("whitelisting", "spend_cap", "uncapped")
    if c.brand and re.search(r"(dark[- ]post\w*|partnership ad|whitelist\w*)", sl):
        c.emit("whitelisting", "requested", True)


_RIVAL_RE = re.compile(
    r"((?:[A-Z][A-Za-z&'\-]+\s){1,3})(?:(?:shoe|cycling|SPF|supplements?|nutrition|[a-z]{3,12})\s)?"
    r"(?:renewal|retainer|contract|deal|partnership)",
)


_CARVEOUT_NAME_RE = re.compile(
    r"(?:excluding|carv(?:e|ing)[- ]?outs?(?: of| for)?|except(?: for)?)\s+"
    r"((?:[A-Z][\w&'.-]*)(?:\s+[A-Z][\w&'.-]*){0,3})"
)


def _carveout_names(sentence: str) -> list[str]:
    """Capitalised names directly after a carve-out marker ("excluding Northpeak Gear")."""

    names: list[str] = []
    for match in _CARVEOUT_NAME_RE.finditer(sentence):
        name = match.group(1).strip(" .,;")
        if name and name not in names:
            names.append(name)
    return names


def _exclusivity(c: _Ctx) -> None:
    sl = c.sl
    if not EXCL_RE.search(sl) and not re.search(
        r"(renewal|retainer|contract runs|cycling contract)", sl
    ):
        return
    for clause in _clauses(c.sentence):
        cl = clause.lower()
        if not EXCL_RE.search(cl):
            continue
        mod = c.modality(clause)
        durations = [
            d
            for d in find_durations(clause)
            if d.days >= 7 and _nearest_topic(clause, d.start) == "exclusivity"
        ]
        if c.brand and durations and re.search(r"(exclusiv|non-?compete|lock)", cl):
            c.emit("exclusivity", "duration_days", durations[0].days, mod)
            cat = re.search(
                r"(?:\d+[- ]?(?:day|month)s?(?: of)?\s+)([a-z][a-z ,&-]{2,40}?)\s+(?:exclusivity|non-?compete)",
                cl,
            ) or re.search(
                r"(?:exclusivity|non-?compete|lock)\s+(?:across|covering|on|for)\s+([a-z ,&-]{3,60})",
                cl,
            )
            if cat:
                c.emit("exclusivity", "category", cat.group(1).strip(" ,"), mod)
    if re.search(r"carve[- ]?outs?|carve out|excluding", sl):
        negative = re.search(
            r"(cannot grant|can't grant|no [\w/]+ carve|any [\w/]+ carve-?out|without carve-?outs?|remove\w* the carve|strip)",
            sl,
        )
        if c.brand:
            if negative:
                c.emit(
                    "exclusivity",
                    "carveout_granted",
                    False,
                    STATED if not HEARSAY_RE.search(sl) else HEARSAY,
                )
            elif re.search(r"(fine|approved|confirmed|explicit|narrow|excluding|carve out)", sl):
                c.emit("exclusivity", "carveout_granted", True, None)
                # Name each rival the carve-out covers, so a partial carve-out (one of
                # several rival obligations) is not mistaken for a complete one.
                for name in _carveout_names(c.sentence):
                    c.emit("exclusivity", "carveout_for", name, None, "rival named in carve-out")
        elif c.creator_side and re.search(r"(carve-?out|carve out)", sl):
            c.emit("exclusivity", "carveout_requested", True, PROPOSED)
    if c.creator_side:
        conflict_cue = re.search(
            r"(blocks?|locks me out|wipes out|pending|active|runs through|can't lock|cannot lock|can't agree)",
            sl,
        )
        rival = _RIVAL_RE.search(c.sentence)
        if conflict_cue and rival:
            name = re.sub(r"^(?:Pending|Active|My|The|Blocks|Whoa)\s+", "", rival.group(1).strip())
            if name and name.lower() not in ("i", "the"):
                c.emit(
                    "exclusivity",
                    "active_rival_conflict",
                    name,
                    STATED,
                    "creator reports a conflicting deal",
                )
        if REJECT_RE.search(sl) and re.search(
            r"(exclusiv|lock|non-?compete|\d+\s?d\b|days|months)", sl
        ):
            c.emit(
                "exclusivity",
                "duration_days",
                None,
                REJECTED,
                "creator side rejects proposed exclusivity",
            )
        cap = re.search(
            r"(?:can't|cannot|not) exceed (\d+) days|capped at (\d+) days|(\d+)-day [\w-]+ (?:sku )?lock",
            sl,
        )
        if cap:
            days = int(next(g for g in cap.groups() if g))
            c.emit(
                "exclusivity", "max_acceptable_days", days, PROPOSED, "creator-side exclusivity cap"
            )


_LEGAL_PATTERNS: tuple[tuple[re.Pattern[str], str, object], ...] = (
    (re.compile(r"work[- ]for[- ]hire|owned by company", I), "work_for_hire", True),
    (
        re.compile(
            r"(train\w* .{0,40}(ai|model)|synthetic (voice|likeness)|generative ai|ai (voice )?training|likeness variants)",
            I,
        ),
        "ai_training_clause",
        True,
    ),
    (
        re.compile(r"uncapped indemnit\w*|indemnif\w*.{0,30}(all|uncapped|unlimited)", I),
        "uncapped_indemnity",
        True,
    ),
    (
        re.compile(
            r"terminate unilaterally|unilateral\w* terminat|cancel at any point|morals clause|reputation concern",
            I,
        ),
        "unilateral_termination",
        True,
    ),
    (
        re.compile(r"irrevocable|worldwide license|all media now known", I),
        "perpetual_worldwide_license",
        True,
    ),
)


def _legal(c: _Ctx) -> None:
    sl = c.sl
    rejecting = c.creator_side and bool(
        REJECT_RE.search(sl) or re.search(r"\b(no|fix that|keep)\b", sl)
    )
    for pattern, predicate, value in _LEGAL_PATTERNS:
        if pattern.search(sl):
            c.emit("legal", predicate, value, REJECTED if rejecting else None)
    if re.search(
        r"(?:legal review|legal (?:needs?|must|to) review)\s+(?:of|on|required|pending|needed)?\b[^.]{0,60}"
        r"(?:wording|clause|section|sow|contract|agreement|language|claim|copy|terms)|"
        r"(?:pending|requires?|needs?|hold is)\s+legal review\b|"
        r"legal review\b[^.]{0,30}(?:required|pending|outstanding)|"
        r"(?:wording|clause|section|sow|contract|agreement|language|claim|copy)\b[^.]{0,40}legal review",
        sl,
    ) and not re.search(r"\b(confirm|timeline|eta|when|status|note)\b", sl):
        c.emit("legal", "review_required", True, None, "contract wording needs legal review")
    if c.creator_side and re.search(
        r"(keep (?:underlying )?copyright|retain (?:the )?copyright)", sl
    ):
        c.emit("legal", "work_for_hire", True, REJECTED, "creator retains copyright")
    if re.search(r"(\$0|no|zero|without(?: a)?) kill fee|no kill fee owed", sl):
        c.emit("legal", "kill_fee_pct_post_shoot", 0)
    kf = re.search(r"(\d{1,3})% kill fee", sl)
    if kf and c.creator_side:
        c.emit(
            "legal",
            "kill_fee_pct_post_shoot",
            int(kf.group(1)),
            PROPOSED,
            "creator-side kill fee ask",
        )
    if re.search(r"unlimited (?:rounds of )?(?:creative )?revisions", sl):
        c.emit("deliverables", "revision_rounds_included", "unlimited")
    if re.search(r"(unpaid reshoots?|full unpaid reshoot)", sl):
        c.emit("deliverables", "unpaid_reshoots", True)
    rounds = re.search(r"\b(\d|one|two|three)\s+(?:minor\s+)?(?:edit|revision)\s+rounds?\s+max", sl)
    if rounds and c.creator_side:
        word = {"one": 1, "two": 2, "three": 3}.get(rounds.group(1), None)
        c.emit("deliverables", "revision_rounds_included", word or int(rounds.group(1)), PROPOSED)
    if c.creator_side and re.search(r"reshoot.{0,60}billed separately", sl):
        c.emit("deliverables", "unpaid_reshoots", True, REJECTED, "creator requires paid reshoots")


_SCOPE_RE = re.compile(
    r"\b(\d+|one|two|three|four|five)\s+(?:finished\s+|cycling\s+|lunchbox\s+|marathon\s+|full\s+|tiktok\s+recipe\s+)?"
    r"(reels?|tiktoks?|stories|shorts|videos?|integrations?|posts?|segments?|youtube integrations?)\b",
    I,
)


def _deliverables(c: _Ctx) -> None:
    if not (c.brand or c.profile.contract_state):
        return
    found = [f"{m.group(1).lower()} {m.group(2).lower()}" for m in _SCOPE_RE.finditer(c.sentence)]
    if found and not c.question:
        c.emit("deliverables", "scope", " + ".join(found))


def _compliance(c: _Ctx) -> None:
    sl = c.sl
    if re.search(
        r"(no #ad|skip (?:mentioning )?#ad|without (?:a |the )?#ad|mention that it's paid|instead of #ad|"
        r"#spon at the (?:very )?end|hide .{0,20}disclos|bury .{0,20}disclos|below the fold|"
        r"(?:leave|drop|remove|take) (?:off|out)? ?(?:the )?#ad|(?:drop|remove|lose) the disclos|"
        r"don't (?:tag|label) (?:it|this) as (?:an )?(?:ad|sponsored))",
        sl,
    ):
        c.emit("compliance", "omit_ad_disclosure", True, PROPOSED if c.brand else None)
        if "#spon" in sl or re.search(r"\buk\b|asa", sl):
            c.emit("compliance", "uk_asa_compliant", False, PROPOSED if c.brand else None)
    claim = re.search(r"(guaranteed [a-z]+(?: in \d+ days)?|clinically proven|cures? \w+)", sl)
    if claim and c.brand:
        c.emit("compliance", "unsubstantiated_claim", claim.group(1), PROPOSED)


def _payment(c: _Ctx) -> None:
    sl = c.sl
    net = re.search(r"\bnet[- ]?(\d{2,3})\b", sl)
    if net:
        mod = STATED if c.profile.subrole in ("brand_ap", "brand_finance") else None
        c.emit("payment", "terms_days", int(net.group(1)), mod)
        if re.search(
            r"(receipt of client funds|when paid|client funds|when (?:the )?(?:client|brand) pays|"
            r"upon receipt of (?:client|brand) funds|contingent on (?:client|brand))",
            sl,
        ):
            c.emit("payment", "trigger", "client_funds_received", mod)
        if re.search(r"(start\w* .{0,10}net \d+ (?:payout )?clock|clock now)", sl):
            dates = find_dates(c.sentence, c.event.occurred_at)
            start = dates[0].value if dates else c.event.occurred_at.date()
            c.emit("payment", "clock_start", start.isoformat(), STATED, "payment clock started")
    pay_when_paid = re.search(
        r"(pay[- ]when[- ]paid|payable (?:only )?(?:when|once|after) (?:the )?(?:client|brand) pays|"
        r"when (?:the )?(?:client|brand) pays|upon (?:receipt of )?(?:client|brand) funds|"
        r"contingent on (?:client|brand) (?:funds|payment)|receipt of client funds)",
        sl,
    )
    if pay_when_paid:
        mod = STATED if c.profile.subrole in ("brand_ap", "brand_finance") else None
        c.emit("payment", "pay_when_paid", True, mod, "payment contingent on brand/client funds")
        c.emit("payment", "trigger", "client_funds_received", mod)
    hold_context = c.profile.channel == "payment" or c.profile.subrole in (
        "brand_ap",
        "brand_finance",
    )
    explicit_hold = re.search(
        r"(vendor hold|payment hold|invoice hold|payment.{0,30}(?:on hold|paused|held|rejected)|"
        r"(?:on hold|paused|rejected).{0,30}(?:payment|invoice|payout|vendor)|"
        r"pending (?:verification|po|purchase order|w-?9|coi|vendor setup|onboarding)|"
        r"before (?:releasing funds|onboarding clears)|onboarding (?:queue|hold|stalled)|requires a matching)",
        sl,
    )
    if (hold_context or c.party == "brand") and explicit_hold and not re.search(
        r"(deal|negotiation|terms?)\s+(?:is |are )?on hold", sl
    ):
        c.emit("payment", "status", "hold", STATED, "payment/onboarding hold")
    if re.search(r"(w-?9|w-8|tax form|\bein\b|\bssn\b)", sl):
        if re.search(r"(already cleared|cleared)", sl) and not re.search(r"not", sl):
            c.emit("procurement", "w9_entity_match", True, STATED)
        elif re.search(r"(mismatch|does not match|doesn't match|required|missing)", sl):
            c.emit("procurement", "w9_entity_match", False, STATED)
    if re.search(
        r"(\bpo\b#?|po number|purchase order|requisition)", sl
    ) and re.search(r"(no\s+(?:po|po#|purchase order)|missing\s+(?:po|po#|purchase order)|without\s+(?:a\s+)?(?:po|purchase order)|po\s+(?:is\s+)?(?:required|needed|pending|missing)|(?:requires?|needs?)\s+(?:a\s+)?(?:po|purchase order))", sl):
        c.emit("procurement", "po_issued", False, STATED, "purchase order not yet issued")
    if re.search(
        r"(?:po|purchase order)\b.{0,40}(?:required|must|before\s+(?:shoot|shooting|filming|production|launch|start))|"
        r"(?:requires?|needs?|no)\s+(?:a\s+)?(?:po|purchase order)\s+(?:before|prior to)\s+(?:shoot|shooting|filming|production|launch)|"
        r"cannot\s+(?:shoot|film|start|launch)\s+(?:without|until)\s+(?:a\s+)?(?:po|purchase order)",
        sl,
    ):
        c.emit("procurement", "po_required", True, STATED, "purchase order required before shoot")
        c.emit("procurement", "po_issued", False, STATED, "purchase order not yet issued")
    if re.search(r"(\bcoi\b|certificate of insurance)", sl):
        c.emit("procurement", "coi_required", True, STATED)
    if re.search(r"(bank[- ]routing|bank verification|banking|routing confirmation)", sl):
        c.emit("procurement", "bank_verification_complete", False, STATED)
    if re.search(
        r"(\d+\s+days?\s+(?:past|over)\s*(?:due)?|\d+\s+days?\s+overdue|overdue|past due|"
        r"paid late|late payment|payment\s+(?:is|was)?\s*late|invoice\b.{0,35}\b(?:unpaid|not paid|outstanding|overdue)|"
        r"(?:haven't|hasn't|not been|still not)\s+(?:been\s+)?paid|unpaid for \d+ days)",
        sl,
    ) and re.search(r"(invoice|payment|paid|\$|due|net\s?\d+)", sl):
        c.emit("payment", "is_overdue", True, STATED, "payment reported overdue")
    if c.party == "creator" and re.search(
        r"(haven't i been paid|not been paid|still not paid|why haven't|paid late|late payment|"
        r"invoice\b.{0,30}\b(?:unpaid|overdue|outstanding))", sl
    ):
        c.emit("payment", "creator_concern", True, STATED, "creator asks about missing payment")
    if re.search(r"invoice .{0,30}submitted", sl):
        c.emit("payment", "invoice_submitted", c.event.occurred_at.date().isoformat(), STATED)


_APPROVAL_RE = re.compile(
    r"(presenting .{0,60}?to (?:our )?(?P<o1>vp|cmo|leadership|legal|client|board)"
    r"|(?P<o2>legal|finance|vp|cfo) review(?! note)"
    r"|review queue"
    r"|running (?:it |this )?by (?P<o3>legal|leadership|finance)"
    r"|check(?:ing)? with (?:\w+ )?(?P<o4>leadership|legal|finance)"
    r"|waiting on (?:their|the) (?:final )?(?P<o5>[\w ]{3,30}?)(?= before| to |[.!]|$)"
    r"|waiting (?:on|for) (?:our|my) (?P<o20>vp|cmo|cfo|director|leadership|legal|finance|manager|boss)"
    r"|(?:need|needs|awaiting) (?:our |my )?(?P<o21>vp|cmo|cfo|director|leadership)(?:'s)? (?:sign-?off|approval)"
    r"|forwarded .{0,60}? to (?:the )?(?P<o6>end client[\w' ]{0,20}|client|[\w ]{0,20}director)"
    r"|submitted .{0,40}?(?:request|budget transfer).{0,40}?(?P<o7>cfo|finance)"
    r"|need(?:s)? (?:client|legal|vp|exec) sign-?off"
    r"|pending (?:finance|legal) (?:review|approval)"
    r"|(?P<o8>finance) review is pending"
    r"|(?:our |my )?(?P<o22>vp|cmo|cfo|director|leadership|legal|finance)(?: \w+){0,2} "
    r"(?:needs?|has|have) to (?:approve|sign off)"
    r"|sign-?off from (?:our |my )?(?P<o23>vp|cmo|cfo|director|leadership|legal|finance))",
    I,
)


def _approval(c: _Ctx) -> None:
    sl = c.sl
    if not (c.brand or c.party == "system"):
        if c.party == "manager":
            batch = re.search(r"(cfo|finance) batch runs? (\w+day)", sl)
            if batch:
                dates = find_dates(c.sentence, c.event.occurred_at)
                c.emit(
                    "approval",
                    "batch_day",
                    dates[0].value.isoformat() if dates else batch.group(2),
                    STATED,
                )
            timeline = re.search(
                r"confirm (?:the )?(?P<o>legal|finance|leadership|cfo|vp) review timeline|"
                r"(?:confirm|check|ask)[^.]{0,30}(?P<o2>legal|finance|leadership)[^.]{0,20}(?:timeline|status|approval)",
                sl,
            )
            if timeline:
                owner = timeline.group("o") or timeline.group("o2")
                c.emit("approval", "owner", owner.lower(), STATED, "manager asks about brand approval timeline")
        return
    resolved_cue = re.search(
        r"(fully approved|formally approved|has approved|have approved|approved the|cleared|not the blocker|"
        r"never the blocker|no longer (?:pending|blocked|waiting)|entered our standard .{0,30}queue|"
        r"no redlines needed|ready for final countersignature)",
        sl,
    )
    if not resolved_cue:
        match = _APPROVAL_RE.search(c.sentence)
        if match:
            owner = next((g for g in match.groupdict().values() if g), None) or "internal review"
            owner = owner.strip().lower()
            # Review of contract wording is a legal-term blocker, not an approval gate.
            contract_review = owner == "legal" and re.search(
                r"legal review\b[^.]{0,50}\b(wording|clause|section|sow|contract|agreement|language|claim|copy|terms)\b|"
                r"(?:wording|clause|section|sow|contract|agreement|language|claim|copy|terms)\b[^.]{0,50}legal review",
                sl,
            )
            past_context = re.search(
                r"(after|following)\s+(?:checking|consulting|reviewing)\s+with\b|checked with\b", sl
            )
            if not contract_review and not past_context:
                c.emit("approval", "owner", owner, STATED, "brand-side approval pending")
    # Budget not yet approved is a pending internal approval even when no owner is named.
    if re.search(
        r"\b(budget|spend|line)\b[^.]{0,60}(?:hasn'?t|has not|not yet|isn'?t|is not|never)\b[^.]{0,30}(?:come back|been)?\s*(?:green|approved|cleared|confirmed)|"
        r"\b(?:budget|spend|funds|line)\b[^.]{0,40}(?:pending|awaiting|waiting (?:on|for))\b[^.]{0,30}(?:approval|sign-?off|clearance)|"
        r"(?:until|once|after)\s+(?:cmo|finance|leadership|they|finance director)\b[^.]{0,20}(?:approve|approves|clear|clears|sign off)|"
        r"(?:haven'?t|have not|hasn'?t) cleared\b",
        sl,
    ):
        c.emit("approval", "owner", "finance", STATED, "budget or internal approval pending")
    sla = re.search(r"(\d+) business days", sl)
    if sla:
        c.emit("approval", "sla_business_days", int(sla.group(1)), STATED)
    batch = re.search(r"every (monday|tuesday|wednesday|thursday|friday)", sl)
    if batch and match:
        c.emit("approval", "batch_day", batch.group(1), STATED)


def _creator_approval(c: _Ctx) -> None:
    sl = c.sl
    if c.party == "creator":
        if re.search(
            r"(hold off (?:saying yes|on (?:saying )?yes|for now)|not sure .{0,50}fits|let me sleep on|need (?:some )?time to think|"
            r"until we vet|haven't decided|wiped|burn(?:ed|t)? ?out|not ready to (?:approve|commit|sign)|"
            r"need to (?:vet|think|check) (?:it|them|this) first)",
            sl,
        ):
            c.emit("creator_approval", "status", "pending", STATED, "creator has not signed off")
        if re.search(
            r"(rash\w*|recall\w*|lawsuit|controvers\w*|bad reviews|alleg\w*|unsafe|vet (?:it|them))",
            sl,
        ):
            c.emit(
                "creator_approval",
                "safety_concern",
                True,
                STATED,
                "creator raises a brand-safety concern",
            )
        if re.search(
            r"\b(either|both|any)\b[^.]{0,50}\b(works?|fine|okay|ok|good|acceptable)\b|"
            r"\bworks? (?:for me|at that fee|either way)\b",
            sl,
        ) and re.search(r"(days?|option|window|fee|works|either)", sl):
            c.emit(
                "creator_approval",
                "status",
                "approved",
                AGREED,
                "creator says the offered options work at that fee",
            )
        # A creator-voiced rejection of material terms also ends any pending sign-off.
        if REJECT_RE.search(sl) and re.search(
            r"(usage rights?|paid[- ]?\w*\s*(?:usage|ads?|media|social)|perpetual|exclusiv\w*|"
            r"non-?compete|account[- ]level|whitelist\w*|ai training|likeness|terms?)\b",
            sl,
        ):
            c.emit("creator_approval", "status", "rejected", REJECTED, "creator rejects material terms")
    elif c.party in ("manager", "brand"):
        pending = re.search(
            r"(must confirm with|need to confirm with|confirm with \w+ before|checking whether (?:she|he|they)|"
            r"checking with [a-z][\w'-]+ on whether|checking (?:on )?whether [a-z][\w'-]+|"
            r"sharing with \w+ and checking|no documented preference|"
            r"let us know if [a-z][\w'-]+ (?:signs? off|approves?|is (?:okay|ok|happy) with)|"
            r"(?:waiting|pending|awaiting) (?:on |for )?[a-z][\w'-]+'?s? (?:sign-?off|approval|decision)|"
            r"pending (?:creator|[a-z][\w'-]+'?s?) (?:approval|sign-?off|decision)|"
            r"if [a-z][\w'-]+ (?:signs? off|gives? (?:the )?green light))",
            sl,
        )
        if pending:
            c.emit(
                "creator_approval", "status", "pending", STATED, "manager or brand must confirm with the creator"
            )


def _consent(c: _Ctx) -> None:
    """Creator consent and revocation from the creator's own words; relays never grant it."""

    sl = c.sl
    if c.party == PartyRole.CREATOR.value:
        if _CONSENT_REVOKE_RE.search(sl) and _CONSENT_REVOKE_OBJECT_RE.search(sl):
            c.emit(
                "creator_consent",
                "revoked",
                True,
                STATED,
                "creator revoked or withdrew consent",
            )
            c.emit(
                "creator_consent",
                "campaign",
                False,
                STATED,
                "creator withdrew campaign consent",
            )
            return
        if _CONSENT_GRANT_RE.search(sl) and not _CONSENT_CONDITIONAL_RE.search(sl):
            if not REJECT_RE.search(sl) and not _CONSENT_REVOKE_RE.search(sl):
                c.emit(
                    "creator_consent",
                    "campaign",
                    True,
                    AGREED,
                    "creator explicitly consents to the campaign terms",
                )
        elif _CONSENT_CONDITIONAL_RE.search(sl) and _CONSENT_GRANT_RE.search(sl):
            c.emit(
                "creator_approval",
                "status",
                "conditional",
                PROPOSED,
                "creator approval is conditional and not yet effective",
            )
    elif c.party in (PartyRole.MANAGER.value, PartyRole.BRAND.value):
        # A relayed revocation still stops reliance on earlier consent until the
        # creator personally reaffirms it in a later event.
        relayed_revocation = (
            _CONSENT_REVOKE_RE.search(sl)
            and re.search(
                r"(creator|they|she|he|their)\b[^.]{0,30}(consent|approval|permission|sign-?off)|"
                r"(consent|approval|permission|sign-?off)\b[^.]{0,30}(revoked|withdrawn|withdraw|pulled)",
                sl,
            )
        )
        if relayed_revocation:
            c.emit(
                "creator_consent",
                "revoked",
                True,
                HEARSAY,
                "relayed report that creator consent was withdrawn",
            )


def _schedule(c: _Ctx) -> None:
    sl = c.sl
    dates = find_dates(c.sentence, c.event.occurred_at)
    if (
        c.brand
        and re.search(
            r"(pulled .{0,30}forward|moved up|instead of|deliver .{0,40}by|draft needed)", sl
        )
        and dates
    ):
        c.emit("schedule", "requested_deadline", min(d.value for d in dates).isoformat(), PROPOSED)
    if c.brand and re.search(
        r"(finali[sz]e (?:the )?timing|lock(?:ing)? (?:today|tomorrow|this week)|"
        r"(?:quick |15[- ]minute |30[- ]minute )?call (?:tomorrow|today|this week|on )|"
        r"(?:confirm|decide|lock) (?:by|today|tomorrow)|launch (?:on|date)|live post)",
        sl,
    ):
        from datetime import timedelta

        fallback = None
        if re.search(r"\btomorrow\b", sl):
            fallback = (c.event.occurred_at + timedelta(days=1)).date()
        elif re.search(r"\btoday\b", sl):
            fallback = c.event.occurred_at.date()
        target = dates[0].value if dates else fallback
        if target is not None:
            c.emit(
                "schedule",
                "requested_deadline",
                target.isoformat(),
                PROPOSED,
                "brand asks for a decision or call by a near date",
            )
            if re.search(r"(call|meeting|zoom|sync)", sl):
                c.emit("schedule", "meeting_requested", True, PROPOSED, "brand requests a live call")
    if c.creator_side and re.search(
        r"(\baway\b(?! from)|out of town|travel\w*|filming in|blackout|zero studio|no studio)", sl
    ):
        c.emit("schedule", "creator_unavailable", c.sentence[:120], STATED)
    turnaround = re.search(
        r"(?:need(?:s)?|requires?|must have) (?:at least )?(\d+)\s*(hours?|hrs?|days?)\b|"
        r"(?:min(?:imum)?|minimum)\s+turnaround\s*(?:of|is|:)?\s*(\d+)\s*(hours?|hrs?|days?)?|"
        r"\b(\d+)[- ](hour|day) turnaround",
        sl,
    )
    if c.creator_side and turnaround:
        groups = turnaround.groups()
        if groups[0]:
            hours = int(groups[0]) * (24 if (groups[1] or "").startswith("day") else 1)
        elif groups[2]:
            hours = int(groups[2]) * (24 if (groups[3] or "").startswith("day") else 1)
        else:
            hours = int(groups[4]) * (24 if groups[5] == "day" else 1)
        c.emit("schedule", "turnaround_hours", hours, STATED, "creator states minimum turnaround")
    earliest = re.search(r"earliest (?:feasible )?(?:draft|date)", sl)
    if earliest and dates:
        c.emit("schedule", "earliest_draft_date", dates[0].value.isoformat(), STATED)
    if re.search(
        r"(tracking|carrier|\beta\b|shipment|haven't received|package (?:is )?(?:delayed|lost|stuck)|not (?:yet )?arrived|\bhub\b)",
        sl,
    ):
        c.emit("logistics", "delay", True, STATED, "product/asset delivery delayed")
        if dates:
            c.emit("logistics", "sample_eta", dates[-1].value.isoformat(), STATED)
    if c.party == "system" and re.search(r"overdue", sl) and re.search(r"(draft|deliverable)", sl):
        c.emit("schedule", "deliverable_overdue", True, STATED)
    if c.profile.contract_state:
        due = re.search(r"draft due (\w+ \d+)", c.sentence, I)
        if due:
            found = find_dates(due.group(0), c.event.occurred_at)
            if found:
                c.emit("schedule", "draft_due", found[0].value.isoformat())
        launch = re.search(r"launch (?:on |date )?(\w+ \d+)", c.sentence, I)
        if launch:
            found = find_dates(launch.group(0), c.event.occurred_at)
            if found:
                c.emit("schedule", "launch_date", found[0].value.isoformat())
    flex = re.search(r"push (?:posting )?back (\d+) days", sl)
    if flex and c.brand:
        c.emit(
            "schedule",
            "flexibility_days",
            int(flex.group(1)),
            PROPOSED,
            "brand offers schedule flexibility",
        )


def _information(c: _Ctx) -> None:
    sl = c.sl
    if (
        c.party == "manager"
        and c.profile.channel == "email"
        and (
            c.question
            or re.search(
                r"(please confirm|can you confirm|could you confirm|confirm (?:target|whether|the))",
                sl,
            )
        )
    ):
        c.emit("information", "requested", c.sentence, STATED, "open question to the counterparty")
    if c.brand and c.question and re.search(r"\b(rate|price|pricing|quote|how much|cost)\b", sl):
        detail = _SCOPE_RE.search(c.sentence) or find_durations(c.sentence) or USAGE_RE.search(sl)
        if not detail:
            c.emit(
                "information",
                "scope_missing",
                True,
                STATED,
                "inquiry asks for a rate without scope details",
            )
    if c.brand and re.search(
        r"((?:i'll|we'll|i will|we will) send|sending (?:details|the brief)|"
        r"sending [^.]{0,30}\b(?:brief|details|info|information|specs|requirements|scope|deck)\b|once ready|will revert|"
        r"once our team|will share|lines up internally)",
        sl,
    ):
        c.emit(
            "information",
            "promised",
            c.sentence,
            STATED,
            "counterparty promised further information",
        )


def _rejection_is_term_scoped(sl: str, sentence: str, start: int) -> bool:
    """True when a rejection phrase targets a term or is conditional, not the whole deal."""

    deal_level = re.search(
        r"\b(the deal|this deal|the partnership|this partnership|working together|"
        r"the collaboration|this collaboration|the offer altogether|as a whole|the contract altogether)\b",
        sl,
    )
    if deal_level:
        return False
    conditional = re.search(
        r"\b(if|unless|only if|provided|assuming|would|otherwise)\b", sl
    )
    alternative = re.search(
        r"\b(organic (?:posting|only|content)?\s*(?:only )?at|only at\s*\$|alternatively|instead\b|"
        r"but i can|but we can|can do .{0,40} if|let'?s pass if|or (?:let'?s|we'?ll|i'?ll) pass)\b",
        sl,
    )
    term_object = re.search(
        r"(?:reject\w*|declin\w*|pass(?:ing)? on|no thanks|not interested in|won'?t do|no to)\s+"
        r"(?:the\s+)?(?:paid[- ]?\w*|usage|rights?|exclusiv\w*|perpetual|non-?compete|"
        r"account[- ]?level|whitelist\w*|ai\s+training|likeness|terms?|fee|rate|budget|"
        r"compensation|deliverables?|revisions?|kill fee|disclosure|work[- ]for[- ]hire)\b",
        sl,
    )
    return bool(conditional or alternative or term_object)


def _outcome(c: _Ctx) -> None:
    sl = c.sl
    brand_reject = re.search(
        r"(won't be (?:doing|moving forward|proceeding|pursuing)|not (?:doing|moving forward|proceeding|going ahead)|"
        r"going (?:in )?a different direction|going another (?:direction|way)|"
        r"decided (?:not to|to pass)|decision is (?:no|final)|declining (?:the|this)|"
        r"pass(?:ing)? on (?:this|the|the offer|the deal|the partnership)|we'?re (?:out|passing|done)|"
        r"we(?:'ll| will) (?:have to )?pass\b|(?:chosen|went with|going with) (?:another|someone else)|"
        r"remove[ds]? (?:us|the creator|[A-Z][\w'-]+) from consideration|not a fit|don'?t see a fit|"
        r"no longer (?:interested|pursuing|moving forward)|take (?:this|it) off (?:the table|our list))",
        sl,
    )
    if (
        c.brand
        and brand_reject
        and not CONDITIONAL_RE.search(sl[: brand_reject.start()])
        and not re.search(r"\b(unless|if|provided)\b", sl)
        and not (
            re.search(r"(paid[- ]?\w*|usage|exclusiv\w*|perpetual|rights?|terms?)\b", sl)
            and not re.search(r"\b(the deal|this deal|partnership|collaboration|as a whole)\b", sl)
        )
        and not re.search(r"(organic only|only at\s*\$|alternative|but we can|counter)\b", sl)
    ):
        c.emit("deal_outcome", "brand_decision", "rejected", REJECTED, "brand explicitly declines")
    if c.party == "creator":
        marker = re.search(
            r"(hard pass(?!\s+on\s+(?:paid|usage|exclusiv|perpetual|rights))|please decline|"
            r"decline (?:respectfully|politely)|\bdecline (?:this|the) (?:deal|offer|partnership)|"
            r"\brejecting (?:this|the) (?:deal|offer|partnership)|\bnot interested (?:in (?:this|the) deal)?|"
            r"walk away(?!\s+from\s+(?:paid|usage|exclusiv))|\bi'?ll have to pass\b|"
            r"\bwe'?ll pass on (?:this|the deal|the partnership)\b|\bpass on (?:this|the deal|the partnership)\b|"
            r"\bi'?m out\b|\bwe'?re out\b|\bi'?m declining\b|\bcount (?:me|us) out\b|"
            r"\blet'?s pass\b|\bwe'?ll pass\b|\bi'?ll pass\b|\bno thanks\b)",
            sl,
        )
        if (
            marker
            and not CONDITIONAL_RE.search(sl[: marker.start()])
            and not _rejection_is_term_scoped(sl, c.sentence, marker.start())
        ):
            c.emit(
                "deal_outcome",
                "creator_decision",
                "rejected",
                REJECTED,
                "creator explicitly declines",
            )


def _wait(c: _Ctx) -> None:
    sl = c.sl
    dates = find_dates(c.sentence, c.event.occurred_at)
    if (
        c.brand
        and re.search(
            r"(reply|respond|get back|revert|hear back|answer|return\w*|countersign\w*|"
            r"decision|decide|sign(?:ed)? off)\b.{0,50}\bby\b",
            sl,
        )
        and dates
    ):
        c.emit(
            "sla",
            "expected_reply_date",
            dates[-1].value.isoformat(),
            STATED,
            "counterparty commits to a reply date",
        )
    if c.brand and re.search(
        r"\b(ready for (?:final )?(?:counter)?signature|ready for (?:final )?countersignature|"
        r"awaiting (?:counter)?signature|pending (?:counter)?signature|holding signature|"
        r"signature queue|countersignature queue|return(?:ed)? countersigned|will return countersigned)\b",
        sl,
    ):
        c.emit(
            "contract",
            "execution_pending",
            True,
            STATED,
            "the agreement is waiting on signature",
        )
    sla = re.search(
        r"(?:sla (?:is|of)|usually takes|typically takes|turnaround (?:is|of))\s+"
        r"(\d+)\s+business days",
        sl,
    ) or re.search(r"\b(\d+)[- ]business[- ]day (?:\w+ )?queue", sl)
    if sla and c.brand:
        c.emit("sla", "business_days", int(sla.group(1)), STATED)
    if (
        c.party in ("brand", "manager")
        and dates
        and re.search(
            r"\b(batch|committee|review(?:s|ing)? (?:campaign|budget|spend)|meets|meeting|runs)\b",
            sl,
        )
        and re.search(r"(approv|cfo|finance|legal|committee|batch|review|sign)", sl)
    ):
        c.emit(
            "schedule",
            "next_trigger_date",
            dates[0].value.isoformat(),
            STATED,
            "scheduled internal review date",
        )
    if (
        re.search(
            r"(pick (?:this|it) back up|reconnect|resume|circle back|revisit|touch base|marking)",
            sl,
        )
        and dates
    ):
        mod = AGREED if c.party == "manager" else PROPOSED
        c.emit(
            "schedule",
            "next_trigger_date",
            dates[0].value.isoformat(),
            mod,
            "agreed future trigger date",
        )


_PAUSE_RE = re.compile(
    r"\b(hold off|pause|circle back|reach back out|put (?:this|things|it) on hold|step back|table this)\b",
    I,
)
_REASON_RE = re.compile(
    r"\b(because|since|due to|as (?:our|we)|budget|legal|leadership|approval|launch|holidays?|retail events)\b",
    I,
)


def _pause(c: _Ctx) -> None:
    if not c.brand or not _PAUSE_RE.search(c.sentence):
        return
    if find_dates(c.sentence, c.event.occurred_at) or re.search(r"\bq[1-4]\b", c.sl):
        return
    if _REASON_RE.search(c.sentence):
        c.emit("pause", "reason", c.sentence, STATED)
    else:
        c.emit("pause", "unexplained", True, STATED, "counterparty paused without giving a reason")


_OBJECTION_TOPICS = (
    (
        "exclusivity",
        re.compile(
            r"(exclusiv|non-?compete|retainer|carve-?out|contract runs|can't lock|lock (?:me|out))",
            I,
        ),
    ),
    (
        "usage_rights",
        re.compile(
            r"(usage|paid (?:ads?|social|media|rights)|dark.?post|whitelist|login|account.level|ad account|buyout|"
            r"monitor|display|licen[cs]e|rights|headline|rewritten|caption|spark|boost)",
            I,
        ),
    ),
    (
        "deliverables",
        re.compile(r"(revision|reshoot|edit rounds?|billed separately|concept reshoot)", I),
    ),
)
_OBJECTION_RE = re.compile(
    r"(can't|cannot|can not|won't|\bno (?:free|account|rewritten|unlimited)|not okay|only okay|doesn't work|"
    r"does not work|needs? a separate|separate (?:tiered )?fee|must be billed|billed separately|\bmax\b|"
    r"wipes out|zero uplift|not for free|refuse|absolutely no)",
    I,
)


def _objection(c: _Ctx) -> None:
    """Creator-side objection to a topic (generic; the rule layer pairs it with a brand ask)."""
    if not c.creator_side or c.question:
        return
    if not _OBJECTION_RE.search(c.sentence):
        return
    for subject, pattern in _OBJECTION_TOPICS:
        if pattern.search(c.sentence):
            c.emit(subject, "objection", True, REJECTED, "creator side objects to these terms")


def _stakeholder(c: _Ctx) -> None:
    sl = c.sl
    if re.search(
        r"(no longer with|has left|left the company|out of office|on (?:parental )?leave|go on leave|handing off)",
        sl,
    ):
        c.emit("stakeholder", "departed", True, STATED, "brand contact departed or handed off")
    redirect = re.search(
        r"direct (?:active )?campaigns to (\S+@\S+?)[.!]?$", c.sentence, I
    ) or re.search(r"direct (?:active )?campaigns to (\S+@\S+?)(?:[.!]|\s|$)", c.sentence, I)
    if redirect:
        c.emit("stakeholder", "active_contact", redirect.group(1).rstrip("."), STATED)
    if c.brand and re.search(
        r"(taking over from|interim coordinator|new (?:brand )?manager here)", sl
    ):
        c.emit("stakeholder", "active_contact", c.profile.address, STATED, "new brand contact")
        c.emit("stakeholder", "handoff", True, STATED, "deal handed to a new brand contact")


_SILENCE_RE = re.compile(
    r"no (?:brand )?(?:reply|response)(?: from (?P<who>\w+))? for (?P<n>\d+) (?P<u>hours?|days?)(?: (?P<h>\d+) hours?)?",
    I,
)


def _activity(c: _Ctx) -> None:
    m = _SILENCE_RE.search(c.sentence)
    if m:
        hours = int(m.group("n")) * (24 if m.group("u").lower().startswith("day") else 1)
        hours += int(m.group("h") or 0)
        who = (m.group("who") or "").lower()
        silent = (
            who
            if who in ("brand", "creator", "manager")
            else ("brand" if c.party == "system" else "creator")
        )
        c.emit("activity", "silence_hours", hours, STATED, f"observed silence from {silent}")
        c.emit("activity", "silent_party", silent, STATED)
    stall = re.search(r"stalled (\d+) days", c.sl)
    if stall:
        c.emit("activity", "stall_days", int(stall.group(1)), STATED)
    if c.party == "system" and re.search(r"(review is pending|pending review)", c.sl):
        _approval(c)


_EXTRACTORS = (
    _money,
    _noncash,
    _usage,
    _whitelisting,
    _exclusivity,
    _legal,
    _objection,
    _deliverables,
    _compliance,
    _payment,
    _approval,
    _creator_approval,
    _consent,
    _schedule,
    _information,
    _outcome,
    _wait,
    _pause,
    _stakeholder,
    _activity,
)


class RuleExtractor:
    """Deterministic extractor. Pure function of (event, profile, parsed text)."""

    name = "rules"

    def extract(self, event: Event, profile: SourceProfile, parsed: ParsedText) -> list[ClaimDraft]:
        out: list[ClaimDraft] = []
        for sentence in parsed.authored_sentences:
            c = _Ctx(event, profile, sentence, out)
            for extractor in _EXTRACTORS:
                if extractor is _approval and c.party == "system":
                    continue  # system approval notes are handled inside _activity
                extractor(c)
        for injected in parsed.spans("injection"):
            out.append(
                ClaimDraft(
                    subject="security",
                    predicate="embedded_instruction",
                    value=True,
                    modality=STATED,
                    party=PartyRole.SYSTEM.value,
                    event_id=event.id,
                    quote=injected,
                    extractor="rules",
                    rationale="instruction-like text inside untrusted content was quarantined and ignored",
                )
            )
        for quoted in parsed.spans("quoted"):
            out.append(
                ClaimDraft(
                    subject="security",
                    predicate="stale_forwarded_quote",
                    value=str(event.metadata.get("forwarded_quote_date") or "undated"),
                    modality=STATED,
                    party=PartyRole.SYSTEM.value,
                    event_id=event.id,
                    quote=quoted,
                    extractor="rules",
                    rationale="forwarded/quoted history is not attributed to the current sender or date",
                )
            )
        return _dedupe(out)


def _dedupe(drafts: Iterable[ClaimDraft]) -> list[ClaimDraft]:
    seen: set[tuple] = set()
    out: list[ClaimDraft] = []
    for d in drafts:
        key = (d.subject, d.predicate, repr(d.value), d.modality, d.party, d.event_id, d.quote)
        if key in seen:
            continue
        seen.add(key)
        out.append(d)
    return out


def record_claims(bundle: DealBundle) -> list[ClaimDraft]:
    """Claims sourced from structured records (creator profile), not from events."""
    drafts = [
        ClaimDraft(
            subject="creator_preference",
            predicate=str(key),
            value=value,
            modality=STATED,
            party=PartyRole.CREATOR.value,
            event_id=None,
            quote=None,
            extractor="record",
            rationale="creator profile stated preference",
        )
        for key, value in sorted(bundle.creator.stated_preferences.items())
    ]
    if bundle.creator.rate_floor_cents is not None:
        drafts.append(
            ClaimDraft(
                subject="creator_profile",
                predicate="rate_floor_cents",
                value=bundle.creator.rate_floor_cents,
                modality=STATED,
                party=PartyRole.CREATOR.value,
                event_id=None,
                quote=None,
                extractor="record",
                rationale="creator profile rate floor",
            )
        )
    return drafts
