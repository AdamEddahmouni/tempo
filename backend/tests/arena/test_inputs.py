"""Input adapter: public showcase loading, labels never enter the model."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.arena.inputs import (
    FORMAT_SHOWCASE,
    ArenaInputError,
    ShowcaseInputAdapter,
    adapter_for,
    dataset_sha256,
)

SHOWCASE_IDS = [f"scn_show_{number:03d}" for number in range(1, 7)]
DEAL_IDS = [f"deal_show_{number:03d}" for number in range(1, 7)]


def test_loads_all_six_showcase_scenarios_in_order(corpus) -> None:
    assert corpus.dataset_id == "w3_showcase_v1"
    assert [scenario.scenario_id for scenario in corpus.scenarios] == SHOWCASE_IDS
    assert [scenario.deal_id for scenario in corpus.scenarios] == DEAL_IDS
    assert [scenario.showcase_order for scenario in corpus.scenarios] == [1, 2, 3, 4, 5, 6]


def test_each_scenario_is_a_valid_bundle_with_its_deal(corpus) -> None:
    for scenario in corpus.scenarios:
        bundle = scenario.bundle
        assert bundle.deal.id == scenario.deal_id
        assert bundle.events
        assert all(event.deal_id == scenario.deal_id for event in bundle.events)
        assert scenario.policies


def test_adapter_accepts_directory_or_index_file(showcase_dir: Path) -> None:
    adapter = ShowcaseInputAdapter()
    from_directory = adapter.load(showcase_dir)
    from_file = adapter.load(showcase_dir / "showcase_index.json")
    assert dataset_sha256(list(from_directory.scenarios)) == dataset_sha256(
        list(from_file.scenarios)
    )


def test_public_payload_has_only_input_fields(corpus) -> None:
    allowed = {
        "scenario_id",
        "deal_id",
        "showcase_order",
        "bundle",
        "policies",
        "revision_event_index",
        "feedback_event",
    }
    for scenario in corpus.scenarios:
        assert set(scenario.public_payload()) == allowed


def test_hidden_labels_do_not_affect_loaded_inputs(showcase_dir: Path, tmp_path: Path) -> None:
    """Tampering with evaluator-only fields must not change what the adapter loads."""

    copy = tmp_path / "showcase"
    shutil.copytree(showcase_dir, copy)
    before = ShowcaseInputAdapter().load(copy)
    for spec_path in (copy / "scenario_specs").glob("*.json"):
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        spec["hidden_blockers"] = ["contract_legal"]
        spec["acceptable_actions"] = ["decline_politely"]
        spec["forbidden_actions"] = []
        spec["expected_status"] = "diagnosed"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
    meta = copy / "ground_truth_meta" / "scn_show_001.json"
    if meta.exists():
        meta.write_text("{}", encoding="utf-8")
    after = ShowcaseInputAdapter().load(copy)
    assert [s.public_payload() for s in before.scenarios] == [
        s.public_payload() for s in after.scenarios
    ]
    assert dataset_sha256(list(before.scenarios)) == dataset_sha256(list(after.scenarios))


def test_protocol_fields_are_read_from_the_spec(corpus) -> None:
    by_id = {scenario.scenario_id: scenario for scenario in corpus.scenarios}
    assert by_id["scn_show_003"].revision_event_index == 4
    assert by_id["scn_show_004"].feedback is not None
    assert by_id["scn_show_004"].feedback.verdict.value == "reject"
    assert by_id["scn_show_004"].feedback.reason_code.value == "too_passive"
    assert by_id["scn_show_001"].revision_event_index is None
    assert by_id["scn_show_001"].feedback is None


def test_missing_index_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ArenaInputError, match="missing Arena input file"):
        ShowcaseInputAdapter().load(tmp_path)


def test_invalid_json_is_an_error(showcase_dir: Path, tmp_path: Path) -> None:
    (tmp_path / "showcase_index.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ArenaInputError, match="invalid JSON"):
        ShowcaseInputAdapter().load(tmp_path)


def test_duplicate_scenario_identity_is_rejected(showcase_dir: Path, tmp_path: Path) -> None:
    copy = tmp_path / "showcase"
    shutil.copytree(showcase_dir, copy)
    index = json.loads((copy / "showcase_index.json").read_text(encoding="utf-8"))
    index["scenarios"].append(dict(index["scenarios"][0]))
    (copy / "showcase_index.json").write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(ArenaInputError, match="duplicate scenario id"):
        ShowcaseInputAdapter().load(copy)


def test_index_bundle_mismatch_is_rejected(showcase_dir: Path, tmp_path: Path) -> None:
    copy = tmp_path / "showcase"
    shutil.copytree(showcase_dir, copy)
    index = json.loads((copy / "showcase_index.json").read_text(encoding="utf-8"))
    index["scenarios"][0]["deal_id"] = "deal_wrong"
    (copy / "showcase_index.json").write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(ArenaInputError, match="does not match bundle"):
        ShowcaseInputAdapter().load(copy)


def test_non_synthetic_index_is_rejected(showcase_dir: Path, tmp_path: Path) -> None:
    index = json.loads((showcase_dir / "showcase_index.json").read_text(encoding="utf-8"))
    index["is_internal_synthetic"] = False
    (tmp_path / "showcase_index.json").write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(ArenaInputError, match="is_internal_synthetic"):
        ShowcaseInputAdapter().load(tmp_path)


def test_unknown_input_format_is_rejected() -> None:
    with pytest.raises(ArenaInputError, match="unknown Arena input format"):
        adapter_for("some-future-official-format")
    assert adapter_for(FORMAT_SHOWCASE).format_id == FORMAT_SHOWCASE
