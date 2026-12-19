"""Deterministic CLI and library entrypoint for W3 synthetic dataset generation.

Usage (from ``backend/``):
    python -m app.eval.generate --split all --out ../data/eval/seeds
    python -m app.eval.generate --split dev --out ../data/eval/generated/dev --base-seed 3000

Cost: $0.00 (100% offline deterministic Python renderer).
Firewall: W3 emits ``dev`` and ``showcase`` (split='dev') ONLY — never held-out ``test``!
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.domain.eval import DatasetManifest
from app.eval.scenarios.dev_adapt_edge import build_adapt_edge_dev_blueprints
from app.eval.scenarios.dev_commercial import build_commercial_dev_blueprints
from app.eval.scenarios.dev_ops_state import build_ops_state_dev_blueprints
from app.eval.scenarios.renderers import render_scenario
from app.eval.scenarios.showcase import build_showcase_blueprints
from app.eval.scenarios.types import (
    GENERATOR_VERSION,
    TEMPLATE_REGISTRY_VERSION,
    AdaptationKind,
    DeterministicNoopPolisher,
    GeneratedScenario,
    TextPolisher,
)
from app.eval.scenarios.validate import (
    compute_dataset_sha256,
    validate_corpus,
    validate_group_isolation,
)

DEFAULT_MANIFEST_CREATED_AT = datetime(2026, 12, 18, 20, 15, 0, tzinfo=timezone(timedelta(hours=-5)))
DEFAULT_SHOWCASE_SEED = 2000
DEFAULT_DEV_SEED = 3000


def generate_showcase_scenarios(
    base_seed: int = DEFAULT_SHOWCASE_SEED,
    polisher: TextPolisher | None = None,
) -> list[GeneratedScenario]:
    """Generate the 6 richly crafted fictional demonstration scenarios."""
    active_polisher = polisher or DeterministicNoopPolisher()
    return [render_scenario(bp, polisher=active_polisher) for bp in build_showcase_blueprints(base_seed)]


def generate_dev_scenarios(
    base_seed: int = DEFAULT_DEV_SEED,
    polisher: TextPolisher | None = None,
) -> list[GeneratedScenario]:
    """Generate the 64-scenario development corpus across 27 disjoint template families."""
    active_polisher = polisher or DeterministicNoopPolisher()
    blueprints = (
        build_commercial_dev_blueprints(base_seed)
        + build_ops_state_dev_blueprints(base_seed + 1000)
        + build_adapt_edge_dev_blueprints(base_seed + 2000)
    )
    return [render_scenario(bp, polisher=active_polisher) for bp in blueprints]


def build_manifest(
    dataset_id: str,
    scenarios: list[GeneratedScenario],
    created_at: datetime = DEFAULT_MANIFEST_CREATED_AT,
    frozen: bool = False,
) -> DatasetManifest:
    """Build a strict W0 v1 DatasetManifest over v1-compliant ScenarioSpecs only."""
    v1_scenarios = [s for s in scenarios if s.spec is not None]
    if not v1_scenarios:
        raise ValueError(f"{dataset_id}: cannot build DatasetManifest with zero v1-compliant specs")
    seeds = [s.meta.seed for s in v1_scenarios]
    return DatasetManifest(
        dataset_id=dataset_id,
        created_at=created_at,
        seed_start=min(seeds),
        seed_end=max(seeds),
        scenario_ids=sorted(s.meta.scenario_id for s in v1_scenarios),
        split_counts={"dev": len(v1_scenarios), "test": 0},
        template_families=sorted({s.meta.template_family for s in v1_scenarios}),
        sha256=compute_dataset_sha256(v1_scenarios),
        frozen=frozen,
    )


def build_template_family_registry(
    showcase: list[GeneratedScenario],
    dev: list[GeneratedScenario],
) -> dict[str, object]:
    """Export all W3-owned template families so W4 can enforce strict split disjointness."""
    families: dict[str, dict[str, object]] = {}
    for group_name, items in (("showcase", showcase), ("dev", dev)):
        for item in items:
            fam = item.meta.template_family
            entry = families.setdefault(
                fam,
                {
                    "template_family": fam,
                    "template_version": item.meta.template_version,
                    "archetype_id": item.meta.archetype_id,
                    "owner_workstream": "W3",
                    "split": "dev",
                    "group": group_name,
                    "contract_status": item.meta.contract_status.value,
                    "scenario_ids": [],
                },
            )
            ids = entry["scenario_ids"]
            assert isinstance(ids, list)
            ids.append(item.meta.scenario_id)
    for entry in families.values():
        assert isinstance(entry["scenario_ids"], list)
        entry["scenario_ids"].sort()
    return {
        "schema_version": 1,
        "registry_version": TEMPLATE_REGISTRY_VERSION,
        "generator_version": GENERATOR_VERSION,
        "owner": "W3",
        "firewall_note": (
            "W4 holds exclusive custody of split='test'. W4 held-out template_families MUST be "
            "100% disjoint from every template_family listed here."
        ),
        "family_count": len(families),
        "families": [families[k] for k in sorted(families)],
    }


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_dataset_dir(
    out_dir: Path,
    dataset_id: str,
    scenarios: list[GeneratedScenario],
    created_at: datetime,
    frozen: bool = False,
    polisher_name: str = "deterministic_offline_v1",
) -> DatasetManifest:
    """Persist bundles, v1 specs, pending contract specs, sidecar metadata, manifest, and provenance."""
    bundles_dir = out_dir / "bundles"
    specs_dir = out_dir / "scenario_specs"
    meta_dir = out_dir / "ground_truth_meta"
    pending_dir = out_dir / "pending_contract_specs"

    bundles_dir.mkdir(parents=True, exist_ok=True)
    specs_dir.mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)

    has_pending = any(item.pending_spec is not None for item in scenarios)
    if has_pending:
        pending_dir.mkdir(parents=True, exist_ok=True)
    elif pending_dir.exists():
        for stale in pending_dir.glob("*.json"):
            stale.unlink()
        try:
            pending_dir.rmdir()
        except OSError:
            pass

    for item in sorted(scenarios, key=lambda s: s.meta.scenario_id):
        sid = item.meta.scenario_id
        _write_json(bundles_dir / f"{sid}.json", item.bundle.model_dump(mode="json"))
        _write_json(meta_dir / f"{sid}.json", item.meta.model_dump(mode="json"))
        if item.spec is not None:
            _write_json(specs_dir / f"{sid}.json", item.spec.model_dump(mode="json"))
        if item.pending_spec is not None:
            _write_json(pending_dir / f"{sid}.json", item.pending_spec.model_dump(mode="json"))

    manifest = build_manifest(dataset_id, scenarios, created_at=created_at, frozen=frozen)
    _write_json(out_dir / "manifest.json", manifest.model_dump(mode="json"))

    full_sha256 = compute_dataset_sha256(scenarios)
    v1_ids = sorted(s.meta.scenario_id for s in scenarios if s.spec is not None)
    pending_ids = sorted(s.meta.scenario_id for s in scenarios if s.pending_spec is not None)
    status_counts: dict[str, int] = {}
    blocker_counts: dict[str, int] = {}
    action_counts: dict[str, int] = {}
    for item in scenarios:
        st = item.meta.expected_status.value
        status_counts[st] = status_counts.get(st, 0) + 1
        if item.spec is not None:
            for blocker in item.spec.hidden_blockers:
                blocker_counts[blocker.value] = blocker_counts.get(blocker.value, 0) + 1
            for action in item.spec.acceptable_actions:
                action_counts[action.value] = action_counts.get(action.value, 0) + 1
            for action in item.spec.acceptable_actions_after_revision:
                action_counts[action.value] = action_counts.get(action.value, 0) + 1
            for action in item.spec.acceptable_actions_after_feedback:
                action_counts[action.value] = action_counts.get(action.value, 0) + 1

    def _adapt_ids(kind: AdaptationKind) -> list[str]:
        return sorted(
            s.meta.scenario_id
            for s in scenarios
            if s.meta.adaptation is not None and s.meta.adaptation.kind == kind
        )

    _write_json(
        out_dir / "corpus_index.json",
        {
            "dataset_id": dataset_id,
            "is_internal_synthetic": True,
            "not_official_arena": True,
            "split": "dev",
            "total_scenarios": len(scenarios),
            "v1_compliant_count": len(v1_ids),
            "pending_w0_contract_count": len(pending_ids),
            "expected_status_counts": dict(sorted(status_counts.items())),
            "blocker_counts": dict(sorted(blocker_counts.items())),
            "action_counts": dict(sorted(action_counts.items())),
            "factual_adaptation_ids": _adapt_ids(AdaptationKind.FACTUAL),
            "preference_adaptation_ids": _adapt_ids(AdaptationKind.PREFERENCE),
            "noop_adaptation_ids": _adapt_ids(AdaptationKind.NOOP),
            "feedback_noop_ids": _adapt_ids(AdaptationKind.FEEDBACK_NOOP),
            "v1_scenario_ids": v1_ids,
            "pending_scenario_ids": pending_ids,
            "full_corpus_sha256": full_sha256,
            "v1_manifest_sha256": manifest.sha256,
            "hash_algorithm": "sha256(canonical_json(sorted_scenario_payloads))",
        },
    )
    _write_json(
        out_dir / "provenance.json",
        {
            "dataset_id": dataset_id,
            "generator": "backend/app/eval/generate.py",
            "generator_version": GENERATOR_VERSION,
            "template_registry_version": TEMPLATE_REGISTRY_VERSION,
            "python_version": sys.version.split()[0],
            "text_polisher": polisher_name,
            "external_api_calls": 0,
            "estimated_cost_usd": 0.0,
            "ai_disclosure": (
                "Generated offline by deterministic Python templates authored with Gemini "
                "assistance (W3 Phase 2: Gemini Helium; W3 Phase 3 reconciliation: Gemini 4 Neon (High)). "
                "Zero real brands, zero private messages, zero PII."
            ),
            "split_firewall": "W3 owns dev/showcase only; W4 exclusively owns held-out test.",
            "not_official_arena": True,
            "optional_extension_point": "app.eval.scenarios.types.TextPolisher",
        },
    )
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deterministic W3 synthetic scenario generator (dev/showcase only; $0 offline)."
    )
    parser.add_argument(
        "--split",
        choices=("showcase", "dev", "all"),
        default="all",
        help="Which W3-owned dataset group to generate (never held-out 'test').",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("../data/eval/generated"),
        help="Output directory root.",
    )
    parser.add_argument("--showcase-seed", type=int, default=DEFAULT_SHOWCASE_SEED)
    parser.add_argument("--dev-seed", type=int, default=DEFAULT_DEV_SEED)
    parser.add_argument("--created-at", type=str, default=DEFAULT_MANIFEST_CREATED_AT.isoformat())
    parser.add_argument("--freeze", action="store_true", help="Mark emitted dev manifest frozen=True.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    created_at = datetime.fromisoformat(args.created_at)
    if created_at.tzinfo is None:
        raise ValueError("--created-at must be timezone-aware ISO-8601")

    polisher = DeterministicNoopPolisher()
    showcase: list[GeneratedScenario] = []
    dev: list[GeneratedScenario] = []

    if args.split in ("showcase", "all"):
        showcase = generate_showcase_scenarios(base_seed=args.showcase_seed, polisher=polisher)
        report = validate_corpus(showcase, require_min_count=5)
        if not report.ok:
            print("Showcase validation failed:", *report.errors, sep="\n  - ", file=sys.stderr)
            return 1
        showcase_manifest = write_dataset_dir(
            args.out / "showcase",
            dataset_id="w3_showcase_v1",
            scenarios=showcase,
            created_at=created_at,
            frozen=args.freeze,
            polisher_name=polisher.name,
        )
        _write_json(
            args.out / "showcase" / "showcase_index.json",
            {
                "dataset_id": "w3_showcase_v1",
                "is_internal_synthetic": True,
                "not_official_arena": True,
                "scenarios": [
                    {
                        "showcase_order": s.meta.showcase_order,
                        "scenario_id": s.meta.scenario_id,
                        "deal_id": s.meta.deal_id,
                        "title": s.meta.title,
                        "archetype_id": s.meta.archetype_id,
                        "template_family": s.meta.template_family,
                        "contract_status": s.meta.contract_status.value,
                        "expected_status": s.meta.expected_status.value,
                        "expected_diagnosis_status": s.meta.expected_diagnosis_status,
                        "hidden_blockers": [b.value for b in s.spec.hidden_blockers] if s.spec is not None else [],
                        "expected_abstain": s.meta.expected_abstain,
                    }
                    for s in sorted(showcase, key=lambda item: item.meta.showcase_order or 999)
                ],
            },
        )
        print(
            f"Wrote showcase: {len(showcase)} scenarios "
            f"(v1={len(showcase_manifest.scenario_ids)}, sha256={showcase_manifest.sha256[:12]}...)"
        )

    if args.split in ("dev", "all"):
        dev = generate_dev_scenarios(base_seed=args.dev_seed, polisher=polisher)
        report = validate_corpus(dev, require_min_count=40)
        if not report.ok:
            print("Dev corpus validation failed:", *report.errors, sep="\n  - ", file=sys.stderr)
            return 1
        dev_manifest = write_dataset_dir(
            args.out / "dev",
            dataset_id="w3_dev_corpus_v1",
            scenarios=dev,
            created_at=created_at,
            frozen=args.freeze,
            polisher_name=polisher.name,
        )
        print(
            f"Wrote dev corpus: {len(dev)} scenarios "
            f"(v1={len(dev_manifest.scenario_ids)}, sha256={dev_manifest.sha256[:12]}...)"
        )

    if args.split == "all":
        isolation_errors = validate_group_isolation(showcase, dev)
        if isolation_errors:
            print("Group isolation validation failed:", *isolation_errors, sep="\n  - ", file=sys.stderr)
            return 1
        combined_registry = build_template_family_registry(showcase, dev)
        _write_json(args.out / "template_family_registry.json", combined_registry)
        print(f"Wrote template_family_registry.json ({combined_registry['family_count']} families)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
