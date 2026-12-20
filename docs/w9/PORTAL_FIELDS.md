# OVO Hack 48 — OVO Portal Submission Fields & Checklist (W8-R3 Consolidated)

> **Portal URL:** `https://crm.ovotalent.com/hackathon/#project`
> **Mandatory Ordering:** Wait for the freeze HOLD items (owner decision on the W4-R3 held-out safety HOLD (Path A: generalized remediation + fresh blind corpus; Path B: written acceptance of the quantified residual risks); W7 model-assisted decision) + post-freeze `arena/answers.json` regeneration, submit **Devpost FIRST** (`https://devpost.com/submit-to/32132-ovo-hack-48/manage/submissions`), then paste the resulting Devpost project URL into this OVO Portal form.
> **Deadlines (`America/New_York` / EST):** Internal safety target **Sun 2026-12-20 05:00 EST** · Official hard lock **Sun 2026-12-20 07:00 EST**.

---

## 1. Field-by-Field Portal Inputs

| Portal Field Key | Label in Portal | Hard Limit | Value / Draft |
|---|---|---|---|
| `track` | Track | Select | **`Rescue`** (*"Rescue the stalled deal"*) |
| `repo` | GitHub repository URL | Required, `≤500` chars | `https://github.com/AdamEddahmouni/tempo` |
| `demo` | Public demo video URL (2–3 min, YouTube or Vimeo) | Required, `≤500` chars | `[PENDING: W10 public YouTube URL]` |
| `page` | Devpost project page URL | Required, `≤500` chars | `[PENDING: Devpost submitted project URL]` |
| `tools` | AI tools and how you used them | **Required, `≤1,200` chars** | Copy verbatim from **§2** below |
| `reuse` | Reused code (write 'none' if applicable) | **Required, `≤1,200` chars** | Copy verbatim from **§3** below |
| `sample` | Add a code sample for judges (optional) | **Optional, `≤8,000` chars** | Copy verbatim from **§4** below *(recommended)* |
| `confirm` | Confirmation checkbox | **Required** | *"The repo includes setup instructions and arena/answers.json. I submitted on Devpost."* *(Check ONLY after all gates in §5 pass!)* |

---

## 2. Ready-to-Paste `tools` Field (`≤1,200` chars)

```text
Solo human entrant (Adam Eddahmouni) directed architecture, domain guardrails, audit/safety gates, and submission. AI coding agents assisted implementation in isolated git worktrees (full ledger in docs/DISCLOSURES.md):
- OpenCode (SubQ Savant 1.4 Free): W0 contracts/SQLite DDL, W2 policy/ranking/feedback engine, W5 FastAPI/SQLite API, W7 Adaption client & qualification harness.
- Claude Code (Opus 5.5, Opus 5, Sonnet 5.5): W1 context/quote-verifier/diagnosis, W6 React 19 UI, W5/W8/W12 integration & remediations, W5-T4 Arena exporter, W7/W4 live & held-out qualification runs.
- Google Antigravity (Gemini Helium, Gemini 4 Neon/Gemini): W3 offline synthetic data generator, W9 compliance/Arena schema, independent audit, W10 brand, W6-V2 dark UI refinement, W8-R3 release consolidation.
- ChatGPT/Codex: early planning (no code imported). DevGrid: local skill index (not an LLM).
Adaption Labs: gemma-4-31b-it qualified on engine 884dfa8 in W7 Stages A-C ($0.159353) & W4 held-out ($0.030655), not requalified on the release engine (held-out safety remains on HOLD after the W4-R3 deterministic replay); E2 Adaptive Data 60-row pilot declined (0 accepted, 4.0 credits, no training). Default runtime, demo & arena/answers.json run deterministic rules_only ($0.00).
```

---

## 3. Ready-to-Paste `reuse` Field (`≤1,200` chars)

```text
none — zero preexisting application code, templates, or prior git history were reused or imported. All Tempo code (backend, intelligence/policy engine, synthetic data generator, evaluation harness, Arena exporter, and React 19 obsidian dark frontend) was written from scratch inside the OVO Hack 48 build window (earliest commit 4dfbea1 at 2026-12-18 19:57:10 EST, after 19:00 EST start). No official starter kit was published. Standard permissive open-source packages are used strictly as declared dependencies (Python stdlib/SQLite, Pydantic, FastAPI, Uvicorn, pytest, httpx, Ruff, jsonschema; React 19, Vite, TypeScript, Tailwind CSS, Lucide icons, Fontsource Newsreader & Schibsted Grotesk fonts, Vitest, Ajv) and attributed in docs/DISCLOSURES.md. All deal data is 100% synthetic (.example domains; zero real creator/brand PII). Proprietary ownership retained by Adam Eddahmouni (OVO organizers confirmed no specific licensing requirement on 2026-12-19), with full judge evaluation permission granted.
```

---

## 4. Recommended Optional `sample` Field (`≤8,000` chars)

Source: [`backend/app/context/verify.py`](../../backend/app/context/verify.py) (`148` lines). Demonstrates deterministic 5-step evidence verification and prompt-injection / forwarded-history quarantine applied to both rule-extracted and LLM-extracted claims.

```python
# Tempo (Track 3) — Deterministic 5-Step Evidence Verifier & Injection Quarantine
# File: backend/app/context/verify.py

"""Evidence verification: every claim must point at real, relevant, authored text.

A quote that exists is necessary but not sufficient. The verifier checks, in order:

1. the referenced event exists in this deal;
2. the event is not in the future relative to the reconstruction horizon;
3. the quote occurs in the event text (whitespace/typography-normalized);
4. the quote is authored by the event's sender (not quarantined injection text,
   not stale forwarded history) - security claims about those spans are exempt;
5. the quote actually supports the claim: it mentions the claim's subject
   (anchor lexicon) and, for numeric values, the number itself.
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

_ANCHORS: dict[str, str] = {
    "budget": r"\$|budget|fee|rate|pay|offer|total|flat|ceiling|cap|approved",
    "compensation": r"\$|fee|rate|ask|counter|quote|price",
    "usage_rights": r"buyout|monitor|display|login|account|caption|headline|code|renewal|usage|licen|perpetual|paid|ads?\b|boost|spark|whitelist|raw|footage|reuse|rights|evergreen|media|term|days|months",
    "exclusivity": r"retainer|contract runs|exclusiv|non-?compete|compet|rival|categor|carve|lock|sponsor|partner",
    "whitelisting": r"partnership|authoriz|whitelist|spark|dark post|handle|ad account|access|edit",
    "legal": r"legal|clause|indemn|work.for.hire|ai|training|terminat|kill fee|contract|sow|msa|licen|revision|reshoot",
    "deliverables": r"revision|reshoot|edit|billed|reel|video|post|story|stories|tiktok|deliverable|draft|scope|revision|round|asset",
    "compliance": r"#ad|disclos|asa|ftc|sponsored|paid partnership|label",
    "payment": r"net|invoice|pay|w-?9|po\b|purchase order|bank|vendor|ap\b|overdue|remit|coi|clock|portal",
    "procurement": r"w-?9|po\b|purchase order|bank|vendor|coi|insurance|entity|portal|onboard",
    "approval": r"approv|sign.?off|review|leadership|finance|legal|committee|batch|vp|director",
    "creator_approval": r"sleep on|hold off|vet|think|decide|not sure|confirm|approv|sign.?off|green.?light|review|draft",
    "schedule": r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|date|week|launch|ship|shoot|draft|q[1-4]|deadline|eta|day",
    "sla": r"reply|respond|back to you|by |within|business days|eta|update",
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
    supported: bool = True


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
                ok=False, reasons=[f"unknown event {draft.event_id!r}"], supported=False
            )
        event = self.events[draft.event_id]
        if self.horizon is not None and event.occurred_at > self.horizon:
            return VerificationResult(
                ok=False, reasons=["event is after the reconstruction horizon"], supported=False
            )
        quote = (draft.quote or "").strip()
        if len(quote) < 3:
            return VerificationResult(
                ok=False, reasons=["missing or trivial quote"], supported=False
            )
        parsed = self.parsed[event.id]
        if not contains_quote(parsed.normalized, quote):
            return VerificationResult(
                ok=False, reasons=["quote not found in the referenced event"], supported=False
            )

        if draft.subject != "security":
            if parsed.quote_overlaps(quote, "injection"):
                return VerificationResult(
                    ok=False,
                    reasons=["quote lies inside quarantined instruction-like text"],
                    supported=False,
                )
            if parsed.quote_overlaps(quote, "quoted") and not _overlaps_authored(parsed, quote):
                return VerificationResult(
                    ok=False,
                    reasons=["quote comes from forwarded/quoted history, not the current sender"],
                    supported=False,
                )

        supported = self._supports(draft, quote)
        if not supported:
            reasons.append("quote does not mention the claim's subject or value")
        return VerificationResult(
            ok=supported or draft.extractor == "rules", reasons=reasons, supported=supported
        )

    @staticmethod
    def _supports(draft: ClaimDraft, quote: str) -> bool:
        if draft.subject in _NO_ANCHOR_CHECK:
            return True
        q = normalize(quote).lower()
        anchor = _ANCHORS.get(draft.subject)
        if anchor and not re.search(anchor, q, re.IGNORECASE):
            return False
        value = draft.value
        if isinstance(value, bool) or value is None:
            return True
        if isinstance(value, int):
            if draft.predicate.endswith("cents") and value > 0:
                return money_mentions_in(q, value)
            if draft.predicate.endswith("days") or draft.predicate.endswith("_days"):
                if any(d.days == value for d in find_durations(q)):
                    return True
                return str(value) in q or (value % 30 == 0 and str(value // 30) in q)
            if draft.predicate.endswith("hours"):
                return str(value) in q or str(value // 24) in q
            if draft.predicate.endswith("pct"):
                return str(value) in q
            return str(value) in q or value == 0
        return True


def _overlaps_authored(parsed: ParsedText, quote: str) -> bool:
    needle = normalize(quote)
    return any(s.kind == "authored" and needle in s.text for s in parsed.segments)
```

---

## 5. Mandatory Pre-Checkbox Verification Order

1. Clear the freeze HOLD items (owner decision on the W4-R3 held-out safety HOLD (Path A: generalized remediation + fresh blind corpus; Path B: written acceptance of the quantified residual risks); W7 model-assisted decision), freeze release commit `E` on `main`, and regenerate `arena/answers.json` per [`arena/README.md §4.12`](../../arena/README.md#412-post-freeze-regeneration--validation-protocol-mandatory-before-final-release).
2. Run `.\backend\.venv\Scripts\python.exe -m app.cli arena --validate-only arena\answers.json` -> `Valid`.
3. Push `git push origin main` (never `--all` or `refs/t3/*`) and verify clean clone from `README.md`.
4. Publish 2–3 min **Public** YouTube demo video and verify incognito playback.
5. Submit **Devpost** first and copy the live Devpost URL.
6. Submit **OVO Portal `#project`** before **Sun `07:00 EST`** and confirm `repoCheck = clean`.
