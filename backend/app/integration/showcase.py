"""Seed the public W3 showcase corpus for integration tests and the demo.

Only the public showcase is used (``data/eval/seeds/showcase``): deal bundles,
plus each scenario spec's ``revision_event_index``. When that index is set, the
events from it onwards are *held back*, so a demo or test can post them through
the real API and watch the system re-evaluate. Ground-truth labels are never
read, and nothing here touches W4's sealed held-out corpus.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from app.domain.context import DealBundle, Event
from app.store.repository import Repository

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SHOWCASE_DIR = PROJECT_ROOT / "data" / "eval" / "seeds" / "showcase"


@dataclass
class ShowcaseSeed:
    deals: list[str] = field(default_factory=list)
    events_seeded: int = 0
    held_back: dict[str, list[Event]] = field(default_factory=dict)


def load_showcase(root: Path = SHOWCASE_DIR) -> list[tuple[DealBundle, int | None]]:
    """Each showcase bundle with its revision index (``None`` = nothing held back)."""

    loaded: list[tuple[DealBundle, int | None]] = []
    for path in sorted((root / "bundles").glob("*.json")):
        bundle = DealBundle.model_validate_json(path.read_text(encoding="utf-8"))
        spec_path = root / "scenario_specs" / path.name
        index = None
        if spec_path.exists():
            index = json.loads(spec_path.read_text(encoding="utf-8")).get("revision_event_index")
        loaded.append((bundle, index if isinstance(index, int) else None))
    return loaded


def seed_showcase(
    repository: Repository,
    root: Path = SHOWCASE_DIR,
    *,
    hold_revisions: bool = True,
) -> ShowcaseSeed:
    """Insert showcase parties, deals and events; idempotent by event id."""

    result = ShowcaseSeed()
    for bundle, index in load_showcase(root):
        events = list(bundle.events)
        if hold_revisions and index is not None and 0 < index < len(events):
            result.held_back[bundle.deal.id] = events[index:]
            events = events[:index]
        repository.upsert_creator(bundle.creator)
        repository.upsert_brand(bundle.brand)
        repository.upsert_deal(bundle.deal)
        for event in events:
            if repository.get_event(event.id) is None:
                repository.insert_event(event)
                result.events_seeded += 1
        if events:
            repository.touch_deal(bundle.deal.id, max(e.occurred_at for e in events))
        result.deals.append(bundle.deal.id)
    return result


def event_request_payload(event: Event) -> dict:
    """The ``POST /api/deals/{id}/events`` body that replays a held-back event."""

    return {
        "occurred_at": event.occurred_at.isoformat(),
        "kind": event.kind.value,
        "source": event.source,
        "actor": event.actor.value if event.actor else None,
        "raw_text": event.raw_text,
        "metadata": {},
    }
