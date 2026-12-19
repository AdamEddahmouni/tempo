"""Documented keyword signals shared by the offline baselines.

These are lexical cues only. They are intentionally simple and public: the
rules baseline is a reproducibility floor, not a model. The same table is used
to attribute an LLM baseline's evidence list to its predicted blockers, so both
baselines are treated identically.
"""

from __future__ import annotations

import re

from app.domain.intelligence import BlockerCode

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")

# Generic vocabularies deliberately overlap: a sentence about "perpetual paid
# usage" is both a usage-rights and a compensation cue.
SIGNAL_KEYWORDS: dict[BlockerCode, tuple[str, ...]] = {
    BlockerCode.TERMS_USAGE_RIGHTS: (
        "usage right",
        "perpetual",
        "evergreen",
        "paid media",
        "whitelist",
        "license",
        "ai training",
        "likeness",
        "raw footage",
        "usage",
        "rights",
    ),
    BlockerCode.TERMS_EXCLUSIVITY: (
        "exclusive",
        "exclusivity",
        "competitor",
        "category lock",
        "competing brand",
        "category exclusivity",
    ),
    BlockerCode.TERMS_COMPENSATION: (
        "compensation",
        "flat fee",
        "per post",
        "rate",
        "price",
        "fee",
        "budget",
        "$",
    ),
    BlockerCode.BUDGET_MISMATCH: (
        "budget",
        "can't go higher",
        "cannot go higher",
        "max budget",
        "afford",
        "rate floor",
        "ceiling",
    ),
    BlockerCode.CONTRACT_LEGAL: (
        "contract",
        "legal",
        "redline",
        "indemn",
        "liability",
        "clause",
        "msa",
        "signature",
        "unsigned",
        "terms and conditions",
    ),
    BlockerCode.PAYMENT_ISSUE: (
        "invoice",
        "payment",
        "net 30",
        "net 60",
        "overdue",
        "wire",
        "purchase order",
        "po ",
        "not paid",
        "remittance",
    ),
    BlockerCode.SCHEDULING_DEADLINE: (
        "deadline",
        "shoot date",
        "ship",
        "delivery",
        "due date",
        "schedule",
        "turnaround",
        "time zone",
        "calendar",
    ),
    BlockerCode.INTERNAL_APPROVAL: (
        "approval",
        "sign-off",
        "legal review",
        "manager",
        "internal",
        "escalat",
        "committee",
        "finance review",
    ),
    BlockerCode.MISSING_INFORMATION: (
        "missing",
        "need your",
        "please provide",
        "w-9",
        "w9",
        "brief",
        "attach",
        "not sure",
        "clarify",
        "can you share",
        "send over",
    ),
    BlockerCode.EXPLICIT_REJECTION: (
        "not interested",
        "no thanks",
        "decline",
        "pass on",
        "walk away",
        "we're out",
        "reject",
        "going another direction",
    ),
    BlockerCode.COMMUNICATION_SILENCE: (
        "no reply",
        "no response",
        "hasn't responded",
        "has not responded",
        "silence",
        "waiting on",
        "follow up",
        "ghost",
        "no word",
    ),
    BlockerCode.CONFLICTING_INFORMATION: (
        "on the other hand",
        "however",
        "conflicting",
        "different number",
        "earlier said",
        "contradict",
        "disagree",
    ),
}

# Ties are broken by this order: a terminal rejection outranks a term dispute,
# and a term dispute outranks a soft scheduling hint.
PRIORITY: tuple[BlockerCode, ...] = (
    BlockerCode.EXPLICIT_REJECTION,
    BlockerCode.TERMS_USAGE_RIGHTS,
    BlockerCode.TERMS_EXCLUSIVITY,
    BlockerCode.CONTRACT_LEGAL,
    BlockerCode.TERMS_COMPENSATION,
    BlockerCode.BUDGET_MISMATCH,
    BlockerCode.PAYMENT_ISSUE,
    BlockerCode.INTERNAL_APPROVAL,
    BlockerCode.SCHEDULING_DEADLINE,
    BlockerCode.MISSING_INFORMATION,
    BlockerCode.CONFLICTING_INFORMATION,
    BlockerCode.COMMUNICATION_SILENCE,
)


def sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_SPLIT.split(text) if part.strip()]


def matching_terms(code: BlockerCode, text: str) -> list[str]:
    lower = text.lower()
    return [term for term in SIGNAL_KEYWORDS.get(code, ()) if term in lower]


def keyword_weight(code: BlockerCode, text: str) -> int:
    """Count distinct matching cues; specific multi-word cues weigh more."""

    matches = matching_terms(code, text)
    return sum(2 if " " in term else 1 for term in matches)
