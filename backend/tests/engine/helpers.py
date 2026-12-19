"""Small builders for synthetic deal bundles used by W1 engine tests."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.domain.context import DealBundle

T0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
DEAL = "deal_t1"


def ev(
    n: int,
    text: str,
    *,
    actor: str,
    source: str | None = None,
    kind: str | None = None,
    hours: float | None = None,
    metadata: dict | None = None,
) -> dict:
    defaults = {
        "brand": ("email:jordan@brand.example", "email_inbound"),
        "manager": ("email:sam@talentdesk.example", "email_outbound"),
        "creator": ("note:creator", "internal_note"),
        "system": ("system:watchdog", "system"),
    }
    src, knd = defaults[actor]
    return {
        "id": f"evt_{n:02d}",
        "deal_id": DEAL,
        "occurred_at": (T0 + timedelta(hours=hours if hours is not None else 24 * n)).isoformat(),
        "kind": kind or knd,
        "source": source or src,
        "actor": actor,
        "raw_text": text,
        "metadata": metadata or {},
    }


def bundle(
    *events: dict,
    prefs: dict | None = None,
    floor: int | None = 300_000,
    status: str = "active",
    stage: str = "negotiation",
) -> DealBundle:
    return DealBundle.model_validate(
        {
            "creator": {
                "id": "cr_1",
                "name": "Ava",
                "rate_floor_cents": floor,
                "stated_preferences": prefs or {},
            },
            "brand": {"id": "br_1", "name": "Brandco"},
            "deal": {
                "id": DEAL,
                "creator_id": "cr_1",
                "brand_id": "br_1",
                "stage": stage,
                "status": status,
                "opened_at": T0.isoformat(),
                "updated_at": T0.isoformat(),
            },
            "events": list(events),
        }
    )


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def w3_seeds() -> Path | None:
    """Locate the W3 dev/showcase corpus without copying it into W1 paths."""
    env = os.environ.get("ADI_W3_SEEDS")
    candidates = [Path(env)] if env else []
    root = repo_root()
    candidates += [
        root / "data" / "eval" / "seeds",
        root.parent / "w3" / "data" / "eval" / "seeds",  # sibling worktree (.worktrees/w3)
        root / ".worktrees" / "w3" / "data" / "eval" / "seeds",
    ]
    for path in candidates:
        if (path / "dev" / "bundles").is_dir():
            return path
    return None
