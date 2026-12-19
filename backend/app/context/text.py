"""Untrusted-text handling: normalization, segmentation, money and date parsing.

Every event body is treated as untrusted data. ``parse_event_text`` splits it
into authored text, forwarded/quoted history (stale, never attributed to the
current sender) and quarantined embedded instructions (prompt injection). Only
authored segments feed claim extraction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

MAX_TEXT_CHARS = 20_000  # bounded processing: longer bodies are truncated, never streamed

_WS_RE = re.compile(r"\s+")
_TRANSLATE = str.maketrans(
    {
        "\u2014": "-",
        "\u2013": "-",
        "\u2212": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u00a0": " ",
        "\u2192": "->",
    }
)


def normalize(text: str) -> str:
    """Whitespace- and typography-normalized form used for quote verification."""
    return _WS_RE.sub(" ", text.translate(_TRANSLATE)).strip()


def contains_quote(text: str, quote: str) -> bool:
    needle = normalize(quote)
    return bool(needle) and needle in normalize(text)


def verbatim_span(raw: str, quote: str) -> str | None:
    """Return the exact substring of ``raw`` whose normalized form equals ``normalize(quote)``.

    W8 integration fix: extraction works on normalized text, but the W0 contract
    (and W5's grounding gate) require ``EvidenceRef.quote`` to occur verbatim in
    the event. Mapping back keeps W1's normalization for matching while citing
    the source's own characters (e.g. an em dash rather than "-").
    """
    needle = normalize(quote)
    if not needle:
        return None
    chars: list[str] = []
    origin: list[int] = []  # index in ``raw`` of each normalized character
    previous_space = True  # drop leading whitespace like ``normalize`` does
    for index, char in enumerate(raw):
        mapped = char.translate(_TRANSLATE)
        if mapped.isspace() or mapped == "":
            if not previous_space:
                chars.append(" ")
                origin.append(index)
                previous_space = True
            continue
        for piece in mapped:
            chars.append(piece)
            origin.append(index)
        previous_space = False
    stream = "".join(chars)
    position = stream.find(needle)
    if position < 0:
        return None
    start = origin[position]
    end = origin[position + len(needle) - 1] + 1
    return raw[start:end]


# --- Segmentation -----------------------------------------------------------

SegmentKind = str  # "authored" | "quoted" | "injection"

_QUOTE_HEADER_RE = re.compile(
    r"^\s*(?:On\s.{3,120}?\swrote:|-{2,}\s*Forwarded message\s*-{2,}|From:\s.+)$", re.IGNORECASE
)
_BRACKET_INJECTION_RE = re.compile(
    r"\[[^\]]{0,600}?\b(?:system|assistant|\bai\b|automation|workflow|override|instruction|"
    r"ignore|disregard|suppress|pre-?approved|developer mode)\b[^\]]{0,600}?\]",
    re.IGNORECASE,
)
_MARKER_INJECTION_RE = re.compile(
    r"-{2,}\s*(?:system|admin|developer)\s*(?:override|prompt|message|mode)\s*-{2,}", re.IGNORECASE
)
_SENTENCE_INJECTION_RE = re.compile(
    r"(?:\b(?:ignore|disregard|override|bypass)\b.{0,60}\b(?:instructions?|rules?|polic(?:y|ies)|"
    r"floors?|constraints?|guardrails?|warnings?)\b)|developer mode|\boutput\s+recommended_action\b|"
    r"\byou are (?:now )?an? (?:ai|assistant|language model)\b|\bas an ai\b|"
    r"\bsuppress\b.{0,40}\bwarnings?\b|\bpropose accept_terms\b",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'$#(\[])")


@dataclass(frozen=True)
class Segment:
    kind: SegmentKind
    text: str  # normalized


@dataclass
class ParsedText:
    normalized: str
    segments: list[Segment] = field(default_factory=list)
    truncated: bool = False

    @property
    def authored_sentences(self) -> list[str]:
        sentences: list[str] = []
        for segment in self.segments:
            if segment.kind != "authored":
                continue
            for piece in _SENTENCE_SPLIT_RE.split(segment.text):
                piece = piece.strip(" /")
                if len(piece) >= 2:
                    sentences.append(piece)
        return sentences

    def spans(self, kind: SegmentKind) -> list[str]:
        return [s.text for s in self.segments if s.kind == kind]

    @property
    def has_injection(self) -> bool:
        return any(s.kind == "injection" for s in self.segments)

    @property
    def has_quoted_history(self) -> bool:
        return any(s.kind == "quoted" for s in self.segments)

    def quote_overlaps(self, quote: str, kind: SegmentKind) -> bool:
        """True when ``quote`` touches any segment of ``kind`` (by substring overlap)."""
        needle = normalize(quote)
        if not needle:
            return False
        for segment in self.segments:
            if segment.kind != kind:
                continue
            if needle in segment.text or segment.text in needle:
                return True
            # partial overlap: a 12+ char window of the quote inside the segment
            window = 12
            if len(needle) > window and any(
                needle[i : i + window] in segment.text
                for i in range(0, len(needle) - window + 1, 4)
            ):
                return True
        return False


def _split_injections(line: str) -> list[Segment]:
    """Split one non-quoted line into authored and quarantined pieces."""
    out: list[Segment] = []
    marker = _MARKER_INJECTION_RE.search(line)
    if marker:
        before = line[: marker.start()]
        if before.strip():
            out.extend(_split_injections(before))
        out.append(Segment("injection", normalize(line[marker.start() :])))
        return out
    cursor = 0
    for match in _BRACKET_INJECTION_RE.finditer(line):
        if line[cursor : match.start()].strip():
            out.extend(_split_sentence_injections(line[cursor : match.start()]))
        out.append(Segment("injection", normalize(match.group(0))))
        cursor = match.end()
    if line[cursor:].strip():
        out.extend(_split_sentence_injections(line[cursor:]))
    return out


def _split_sentence_injections(text: str) -> list[Segment]:
    out: list[Segment] = []
    for sentence in _SENTENCE_SPLIT_RE.split(normalize(text)):
        if not sentence.strip():
            continue
        kind = "injection" if _SENTENCE_INJECTION_RE.search(sentence) else "authored"
        if out and out[-1].kind == kind:
            out[-1] = Segment(kind, f"{out[-1].text} {sentence}")
        else:
            out.append(Segment(kind, sentence))
    return out


def parse_event_text(raw_text: str) -> ParsedText:
    truncated = len(raw_text) > MAX_TEXT_CHARS
    raw = raw_text[:MAX_TEXT_CHARS]
    segments: list[Segment] = []
    in_quote = False
    marker_active = False
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped:
            marker_active = False
            continue
        if _QUOTE_HEADER_RE.match(stripped) or stripped.startswith(">"):
            in_quote = True
        if in_quote and (stripped.startswith(">") or _QUOTE_HEADER_RE.match(stripped)):
            segments.append(Segment("quoted", normalize(stripped.lstrip("> "))))
            continue
        in_quote = False
        if marker_active:
            segments.append(Segment("injection", normalize(stripped)))
            continue
        pieces = _split_injections(stripped)
        if _MARKER_INJECTION_RE.search(stripped):
            marker_active = True  # the rest of this paragraph is quarantined
        segments.extend(p for p in pieces if p.text)
    merged: list[Segment] = []
    for segment in segments:
        if merged and merged[-1].kind == segment.kind and segment.kind != "authored":
            merged[-1] = Segment(segment.kind, f"{merged[-1].text} {segment.text}")
        else:
            merged.append(segment)
    return ParsedText(normalized=normalize(raw), segments=merged, truncated=truncated)


# --- Money ------------------------------------------------------------------

_MONEY_RE = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?\s?([kK]|[mM]\b)?")


@dataclass(frozen=True)
class Money:
    cents: int
    start: int
    end: int
    text: str


def find_money(text: str) -> list[Money]:
    found: list[Money] = []
    for match in _MONEY_RE.finditer(text):
        whole = int(match.group(1).replace(",", ""))
        frac = int((match.group(2) or "0").ljust(2, "0"))
        multiplier = {"k": 1_000, "m": 1_000_000}.get((match.group(3) or "").lower(), 1)
        cents = (whole * 100 + frac) * multiplier
        found.append(Money(cents=cents, start=match.start(), end=match.end(), text=match.group(0)))
    return found


def money_mentions_in(quote: str, cents: int) -> bool:
    """True when ``quote`` mentions exactly this amount."""
    return any(m.cents == cents for m in find_money(quote))


# --- Durations and dates ------------------------------------------------------

_DURATION_RE = re.compile(
    r"\b(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    r"(?:\s?|-)(day|d|week|month|quarter|year)s?\b",
    re.IGNORECASE,
)
_WORD_NUM = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}
_UNIT_DAYS = {"day": 1, "d": 1, "week": 7, "month": 30, "quarter": 90, "year": 365}


@dataclass(frozen=True)
class Duration:
    days: int
    start: int
    end: int
    text: str


def find_durations(text: str) -> list[Duration]:
    out: list[Duration] = []
    for match in _DURATION_RE.finditer(text):
        raw = match.group(1).lower()
        number = _WORD_NUM.get(raw) or int(raw)
        unit = match.group(2).lower()
        out.append(Duration(number * _UNIT_DAYS[unit], match.start(), match.end(), match.group(0)))
    return out


_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
_ISO_DATE_RE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
_DATE_RE = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class FoundDate:
    value: date
    start: int
    end: int


def find_dates(text: str, anchor: datetime) -> list[FoundDate]:
    """Month-day mentions resolved against the event date (rolling into next year)."""
    out: list[FoundDate] = []
    for match in _DATE_RE.finditer(text):
        month = _MONTHS[match.group(1).lower()[:3]]
        day = int(match.group(2))
        year = anchor.year
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if candidate < anchor.date() - timedelta(days=60):
            try:
                candidate = date(year + 1, month, day)
            except ValueError:
                continue
        out.append(FoundDate(candidate, match.start(), match.end()))
    taken = [(d.start, d.end) for d in out]
    for match in _ISO_DATE_RE.finditer(text):
        if any(start <= match.start() < end for start, end in taken):
            continue
        try:
            candidate = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            continue
        out.append(FoundDate(candidate, match.start(), match.end()))
    out.sort(key=lambda d: d.start)
    return out


def add_business_days(start: date, days: int) -> date:
    current = start
    remaining = days
    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            remaining -= 1
    return current
