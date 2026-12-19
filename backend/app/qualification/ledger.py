"""Audit of the Adaption usage ledger (``usage.jsonl``) with a spend ceiling.

Rules:

* reported cost comes from the provider's ``usage.cost`` and is summed as-is;
* unreported or unknown cost is never treated as zero: it is bounded from the
  ledger's labelled ``estimated_input_tokens`` and ``max_output_tokens`` times
  ``requests_made`` and the measured price table;
* an entry that cannot be bounded is counted in ``unbounded_entries`` and the
  cap check fails closed (a ceiling cannot be certified);
* unknown or forbidden model names are priced with the most expensive allowed
  model for the ceiling, and counted for review.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.qualification.pricing import (
    MOST_EXPENSIVE_ALLOWED_MODEL,
    PRICE_TABLE,
    cost_usd,
    is_forbidden_model,
)


@dataclass
class LedgerSummary:
    path: str
    entries_total: int = 0
    parse_errors: int = 0
    successes: int = 0
    errors: int = 0
    reported_entries: int = 0
    reported_total_usd: float = 0.0
    unknown_entries: int = 0
    unknown_bound_usd: float = 0.0
    unbounded_entries: int = 0
    assumed_model_entries: int = 0
    forbidden_model_entries: int = 0
    requests_made: int = 0
    first_ts: str | None = None
    last_ts: str | None = None
    by_model: dict[str, dict[str, float]] = field(default_factory=dict)
    by_role: dict[str, dict[str, float]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def worst_case_total_usd(self) -> float:
        return self.reported_total_usd + self.unknown_bound_usd

    def cap_check(self, cap_credits: float) -> tuple[bool, list[str]]:
        problems: list[str] = []
        if self.unbounded_entries:
            problems.append(
                f"{self.unbounded_entries} ledger entries have unknown cost that cannot be bounded"
            )
        if self.worst_case_total_usd > cap_credits:
            problems.append(
                f"worst-case total {self.worst_case_total_usd:.6f} exceeds cap {cap_credits:.6f}"
            )
        return not problems, problems

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "entries_total": self.entries_total,
            "parse_errors": self.parse_errors,
            "successes": self.successes,
            "errors": self.errors,
            "reported_entries": self.reported_entries,
            "reported_total_usd": round(self.reported_total_usd, 6),
            "unknown_entries": self.unknown_entries,
            "unknown_bound_usd": round(self.unknown_bound_usd, 6),
            "unbounded_entries": self.unbounded_entries,
            "worst_case_total_usd": round(self.worst_case_total_usd, 6),
            "assumed_model_entries": self.assumed_model_entries,
            "forbidden_model_entries": self.forbidden_model_entries,
            "requests_made": self.requests_made,
            "first_ts": self.first_ts,
            "last_ts": self.last_ts,
            "by_model": self.by_model,
            "by_role": self.by_role,
            "notes": self.notes,
        }


def _parse_ts(raw: Any) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed


def _in_window(ts: datetime | None, since: datetime | None, until: datetime | None) -> bool:
    if since is None and until is None:
        return True
    if ts is None:
        return False
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=None)
    if since is not None and ts < since:
        return False
    return not (until is not None and ts > until)


def _as_int(value: Any) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _as_float(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def read_ledger(
    path: str | Path,
    *,
    since: datetime | None = None,
    until: datetime | None = None,
) -> LedgerSummary:
    ledger_path = Path(path)
    summary = LedgerSummary(path=str(ledger_path))
    if not ledger_path.exists():
        summary.notes.append("ledger file does not exist")
        return summary

    for raw_line in ledger_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            summary.parse_errors += 1
            continue
        if not isinstance(entry, Mapping):
            summary.parse_errors += 1
            continue
        ts = _parse_ts(entry.get("ts"))
        if not _in_window(ts, since, until):
            continue
        summary.entries_total += 1
        if ts is not None:
            summary.first_ts = summary.first_ts or str(entry.get("ts"))
            summary.last_ts = str(entry.get("ts"))

        outcome = str(entry.get("outcome") or "success")
        if outcome == "success":
            summary.successes += 1
        elif outcome == "error":
            summary.errors += 1
        requests = max(1, _as_int(entry.get("requests_made")) or 1)
        summary.requests_made += requests

        model = str(entry.get("model") or "").strip()
        role = str(entry.get("role") or "unknown")
        pricing_model = model
        if not model or model not in PRICE_TABLE:
            if is_forbidden_model(model):
                summary.forbidden_model_entries += 1
            summary.assumed_model_entries += 1
            pricing_model = MOST_EXPENSIVE_ALLOWED_MODEL

        bucket = summary.by_model.setdefault(
            pricing_model, {"entries": 0.0, "reported_usd": 0.0, "unknown_bound_usd": 0.0}
        )
        bucket["entries"] += 1
        role_bucket = summary.by_role.setdefault(
            role, {"entries": 0.0, "reported_usd": 0.0, "unknown_bound_usd": 0.0}
        )
        role_bucket["entries"] += 1

        cost = _as_float(entry.get("cost_usd"))
        status = entry.get("cost_status")
        if cost is not None and (status in (None, "reported") or status == "unreported"):
            # A numeric cost reported by the API is always counted as reported.
            summary.reported_entries += 1
            summary.reported_total_usd += cost
            bucket["reported_usd"] += cost
            role_bucket["reported_usd"] += cost
            continue

        summary.unknown_entries += 1
        if outcome == "error":
            input_tokens = _as_int(entry.get("estimated_input_tokens")) or _as_int(
                entry.get("prompt_tokens")
            )
            max_output = _as_int(entry.get("max_output_tokens"))
            if input_tokens == 0 and max_output == 0:
                summary.unbounded_entries += 1
                continue
            bound = cost_usd(pricing_model, input_tokens, max_output) * requests
        else:
            prompt = entry.get("prompt_tokens")
            completion = entry.get("completion_tokens")
            if not isinstance(prompt, (int, float)) or not isinstance(
                completion, (int, float)
            ):
                summary.unbounded_entries += 1
                continue
            bound = cost_usd(pricing_model, _as_int(prompt), _as_int(completion))
        summary.unknown_bound_usd += bound
        bucket["unknown_bound_usd"] += bound
        role_bucket["unknown_bound_usd"] += bound

    for bucket in (*summary.by_model.values(), *summary.by_role.values()):
        for key in ("reported_usd", "unknown_bound_usd"):
            bucket[key] = round(bucket[key], 6)
    return summary


def render_markdown(summary: LedgerSummary) -> str:
    lines = [
        "# Usage Ledger Audit",
        "",
        f"- File: `{summary.path}`",
        f"- Entries: {summary.entries_total} (success {summary.successes}, error {summary.errors}, parse errors {summary.parse_errors})",
        f"- Reported cost: ${summary.reported_total_usd:.6f} across {summary.reported_entries} entries",
        f"- Unknown-cost entries: {summary.unknown_entries}, bounded at ${summary.unknown_bound_usd:.6f}",
        f"- **Worst-case total: ${summary.worst_case_total_usd:.6f}** (estimate for unknown entries)",
        f"- Requests sent (ledger total): {summary.requests_made}",
        (
            "- Unbounded / assumed-model / forbidden-model entries: "
            f"{summary.unbounded_entries} / {summary.assumed_model_entries} / "
            f"{summary.forbidden_model_entries}"
        ),
        "",
        "| Model (pricing key) | Entries | Reported USD | Unknown bound USD |",
        "|---|---|---|---|",
    ]
    for model, bucket in sorted(summary.by_model.items()):
        lines.append(
            f"| {model} | {int(bucket['entries'])} | {bucket['reported_usd']:.6f} | "
            f"{bucket['unknown_bound_usd']:.6f} |"
        )
    if summary.notes:
        lines.extend(["", "Notes:"])
        lines.extend(f"- {note}" for note in summary.notes)
    return "\n".join(lines) + "\n"
