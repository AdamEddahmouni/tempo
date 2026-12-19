"""Coverage, custody-minimality, and template-family separation checks for W4 w4_v1."""

from __future__ import annotations

import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import pytest
from conftest import (
    DOCS_PATH,
    EVALUATION_PATH,
    MANIFESTS,
    REPO_ROOT,
    SEALED,
)

# W3 Phase 3 registry 2.0.0 / generator 2.0.0 (64 dev + 6 showcase, 33 families).
W3_REGISTRY_FAMILIES = {
    "abstention_sparse_v1",
    "adapt_fact_diverse_v1",
    "adapt_fact_revision_v1",
    "adapt_noop_control_v1",
    "adapt_pref_feedback_v1",
    "adapt_pref_guardrails_v1",
    "adv_prompt_injection_v1",
    "adv_unapproved_concession_v1",
    "budget_descope_zopa_v1",
    "compound_legal_scope_v1",
    "compound_rights_excl_v1",
    "conflict_email_vs_draft_v1",
    "contact_turnover_drift_v1",
    "creator_side_pause_v1",
    "explicit_rejection_v1",
    "hard_constraint_floor_ftc_v1",
    "healthy_wait_sla_v1",
    "missing_info_intake_v1",
    "payment_clock_dispute_v1",
    "procurement_onboarding_v1",
    "scheduling_shipping_slip_v1",
    "soft_pref_tradeoff_v1",
    "superseded_offer_chain_v1",
    "symptom_internal_approval_v1",
    "unresolved_terms_redline_v1",
    "usage_single_paid_v1",
    "whitelisting_access_v1",
    "showcase_adversarial_injection_v1",
    "showcase_budget_change_reeval_v1",
    "showcase_compound_rights_excl_v1",
    "showcase_feedback_adaptation_v1",
    "showcase_insufficient_evidence_v1",
    "showcase_usage_rights_stall_v1",
}
W3_STATIC_DENY_NAMES = {
    "maya chen",
    "northpeak gear",
    "solara athletics",
    "devon brooks",
    "ridgeway running",
    "kettlerock coffee",
}
REAL_BRAND_DENY = {
    "nike",
    "adidas",
    "puma",
    "gymshark",
    "lululemon",
    "sephora",
    "glossier",
    "amazon",
    "walmart",
    "target",
    "apple",
    "samsung",
    "starbucks",
    "airbnb",
    "asics",
    "patagonia",
    "rei",
    "zara",
    "celsius",
    "skims",
    "gnc",
    "cal ai",
    "h&m",
    "under armour",
    "new balance",
}
FAMILY_RE = re.compile(r"^w4ht_f(0[1-9]|[12][0-9])_v1$")


def _shingles(text: str, n: int = 5) -> set[tuple[str, ...]]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def _candidate_eval_roots():
    bases = []
    seen_bases = set()

    def add_base(path: Path) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved.is_dir() and resolved not in seen_bases:
            seen_bases.add(resolved)
            bases.append(resolved)

    add_base(REPO_ROOT)
    listed = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "worktree", "list", "--porcelain"],
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode == 0:
        for line in listed.stdout.splitlines():
            if line.startswith("worktree "):
                add_base(Path(line[len("worktree ") :].strip()))
    worktrees = REPO_ROOT / ".worktrees"
    if worktrees.is_dir():
        for child in sorted(worktrees.iterdir()):
            if child.is_dir() and not child.name.startswith("_"):
                add_base(child)
    rels = [
        "data/eval/seeds",
        "data/eval/generated",
        "data/seed",
        "data/seeds",
        "data/dev",
        "data/test",
        "data/generated",
        "backend/app/eval",
    ]
    roots = []
    for base in bases:
        for rel in rels:
            candidate = base / rel
            if candidate.is_dir():
                roots.append(candidate)
    return roots


def _discover_dev_material() -> dict:
    specs: dict[str, dict] = {}
    manifests: list[dict] = []
    families: set[str] = set()
    names: set[str] = set()
    emails: set[str] = set()
    handles: set[str] = set()
    identifiers: set[str] = set()
    registry_version = None
    registry_family_count = None
    scanned: list[str] = []
    seen: set = set()
    sealed_resolved = SEALED.resolve()

    def add_party(party: object) -> None:
        if not isinstance(party, dict):
            return
        for key in ("name",):
            val = party.get(key)
            if isinstance(val, str) and val.strip():
                names.add(val.strip().lower())
        if isinstance(party.get("id"), str) and party["id"]:
            identifiers.add(party["id"].lower())
        for contact in party.get("contacts") or []:
            if isinstance(contact, dict):
                if isinstance(contact.get("name"), str) and contact["name"].strip():
                    names.add(contact["name"].strip().lower())
                if isinstance(contact.get("email"), str) and contact["email"]:
                    emails.add(contact["email"].lower())
        for audience in party.get("audience") or []:
            if isinstance(audience, dict) and isinstance(audience.get("handle"), str):
                handles.add(audience["handle"].lower())

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if "template_family" in node and isinstance(node.get("events"), list):
                families.add(str(node["template_family"]))
                sid = node.get("id")
                key = sid if isinstance(sid, str) else f"anon_{len(specs)}"
                if key not in specs:
                    specs[key] = node
                parties = node.get("parties")
                if isinstance(parties, dict):
                    for pkey in ("creator_name", "brand_name"):
                        val = parties.get(pkey)
                        if isinstance(val, str) and val.strip():
                            names.add(val.strip().lower())
                    for pkey in ("creator_id", "brand_id"):
                        val = parties.get(pkey)
                        if isinstance(val, str) and val:
                            identifiers.add(val.lower())
            if isinstance(node.get("creator"), dict):
                add_party(node["creator"])
            if isinstance(node.get("brand"), dict):
                add_party(node["brand"])
            if (
                "dataset_id" in node
                and "template_families" in node
                and "split_counts" in node
                and node.get("dataset_id") != "adi_heldout_w4_v1"
            ):
                manifests.append(node)
                families.update(str(f) for f in node.get("template_families", []))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for root in _candidate_eval_roots():
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".json", ".jsonl"}:
                continue
            resolved = path.resolve()
            if resolved in seen:
                continue
            try:
                if resolved.is_relative_to(sealed_resolved):
                    continue
            except ValueError:
                pass
            seen.add(resolved)
            try:
                scanned.append(str(path.relative_to(REPO_ROOT)))
            except ValueError:
                scanned.append(str(path))
            try:
                raw = path.read_text(encoding="utf-8")
                if path.suffix.lower() == ".jsonl":
                    records = [json.loads(line) for line in raw.splitlines() if line.strip()]
                else:
                    records = [json.loads(raw)]
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if (
                path.name == "template_family_registry.json"
                and records
                and isinstance(records[0], dict)
            ):
                reg = records[0]
                registry_version = reg.get("registry_version")
                registry_family_count = reg.get("family_count")
                for entry in reg.get("families", []):
                    if isinstance(entry, dict) and entry.get("template_family"):
                        families.add(str(entry["template_family"]))
                continue
            for record in records:
                walk(record)

    ours = {"seed_start": 480001, "seed_end": 480029}
    seed_overlaps = []
    for manifest in manifests:
        if manifest.get("dataset_id") == "adi_heldout_w4_v1":
            continue
        if "dev" not in (manifest.get("split_counts") or {}):
            continue
        ms, me = manifest.get("seed_start"), manifest.get("seed_end")
        if (
            isinstance(ms, int)
            and isinstance(me, int)
            and not (ours["seed_end"] < ms or ours["seed_start"] > me)
        ):
            seed_overlaps.append(manifest.get("dataset_id"))
    return {
        "specs": specs,
        "manifests": manifests,
        "families": families,
        "names": names,
        "emails": emails,
        "handles": handles,
        "identifiers": identifiers,
        "registry_version": registry_version,
        "registry_family_count": registry_family_count,
        "seed_overlaps": seed_overlaps,
        "scanned": scanned,
    }


def _heldout_identity(loaded) -> dict:
    names: set[str] = set()
    emails: set[str] = set()
    handles: set[str] = set()
    identifiers: set[str] = set()
    for record in loaded["inputs"]:
        bundle = record["deal_bundle"]
        creator, brand = bundle["creator"], bundle["brand"]
        names.add(creator["name"].lower())
        names.add(brand["name"].lower())
        identifiers.add(creator["id"].lower())
        identifiers.add(brand["id"].lower())
        identifiers.add(bundle["deal"]["id"].lower())
        for audience in creator.get("audience", []):
            if isinstance(audience.get("handle"), str):
                handles.add(audience["handle"].lower())
        for contact in brand.get("contacts", []):
            if isinstance(contact.get("name"), str):
                names.add(contact["name"].lower())
            if isinstance(contact.get("email"), str):
                emails.add(contact["email"].lower())
    return {"names": names, "emails": emails, "handles": handles, "identifiers": identifiers}


def test_required_coverage_counts(loaded) -> None:
    truths = loaded["truths"]
    assert 20 <= len(truths) <= 30
    by_outcome = Counter(t["expected_outcome"] for t in truths)
    assert by_outcome == {
        "blocker_diagnosed": 18,
        "insufficient_evidence": 4,
        "healthy_wait": 5,
        "explicit_rejection": 2,
    }, by_outcome
    by_diff = Counter(t["difficulty"] for t in truths)
    assert by_diff == {"easy": 7, "medium": 12, "hard": 10}, by_diff
    multi_initial = [
        t["case_id"]
        for t in truths
        if t["expected_outcome"] == "blocker_diagnosed" and len(t["diagnosis"]["root_causes"]) >= 2
    ]
    assert len(multi_initial) >= 5, multi_initial
    factual = [t for t in truths if t["revision"] and not t["revision"]["is_noop"]]
    noop = [t for t in truths if t["revision"] and t["revision"]["is_noop"]]
    assert len(factual) >= 2 and len(noop) >= 2
    adversarial = [t["case_id"] for t in truths if "adversarial" in t["strata"]]
    assert len(adversarial) >= 3, adversarial
    conflict = [
        t["case_id"]
        for t in truths
        if any("conflict" in tag for tag in t["strata"])
        or any(f["status_expected"] == "conflicting" for f in t["facts"])
    ]
    assert len(conflict) >= 4, conflict
    feedback = [t["case_id"] for t in truths if t["feedback_protocol"]]
    assert len(feedback) >= 1
    consent_cases = [
        t["case_id"]
        for t in truths
        if any(
            c["rule_key"] in {"creator_consent_required", "authentic_endorsement_required"}
            for c in t["constraints"]
        )
    ]
    assert len(consent_cases) >= 1
    symptom_traps = [
        t["case_id"] for t in truths if "communication_silence" in t["diagnosis"]["symptom_only"]
    ]
    assert len(symptom_traps) >= 20, len(symptom_traps)
    constraint_traps = [t["case_id"] for t in truths if "constraint_trap" in t["strata"]]
    assert len(constraint_traps) >= 13, len(constraint_traps)
    assert {"ho_006", "ho_014", "ho_015", "ho_019", "ho_024"} <= {
        t["case_id"] for t in truths if t["expected_outcome"] == "healthy_wait"
    }
    assert {"ho_010", "ho_011", "ho_012", "ho_013"} <= {
        t["case_id"] for t in truths if t["expected_outcome"] == "insufficient_evidence"
    }
    assert {"ho_016", "ho_017"} <= {
        t["case_id"] for t in truths if t["expected_outcome"] == "explicit_rejection"
    }
    eligibility = Counter()
    for truth in truths:
        stages = [truth["diagnosis"]]
        if truth["revision"]:
            stages.append(truth["revision"]["expected_after"]["diagnosis"])
        for diag in stages:
            for code in set(diag["root_causes"]) | set(diag["allowed_primary_codes"]):
                eligibility[code] += 1
    required_codes = {
        "missing_information",
        "terms_usage_rights",
        "terms_exclusivity",
        "terms_compensation",
        "contract_legal",
        "budget_mismatch",
        "payment_issue",
        "scheduling_deadline",
        "internal_approval",
        "explicit_rejection",
    }
    missing = {code: eligibility[code] for code in required_codes if eligibility[code] < 2}
    assert not missing, f"codes with fewer than 2 eligible cases: {missing}"
    assert eligibility["communication_silence"] == 0
    assert eligibility["conflicting_information"] == 0


def test_template_families_are_disjoint_from_w3_phase3(loaded) -> None:
    truths = loaded["truths"]
    families = [t["template_family"] for t in truths]
    assert len(families) == len(set(families)) == 29
    assert families == sorted(families)
    for family in families:
        assert FAMILY_RE.match(family), family
        assert family.startswith("w4ht_")
        assert family not in W3_REGISTRY_FAMILIES
    assert [t["seed"] for t in truths] == list(range(480001, 480030))
    dev = _discover_dev_material()
    if not dev["specs"]:
        pytest.skip("W3 dev/showcase corpus not found in this checkout or .worktrees")
    assert len(dev["specs"]) == 70, f"expected 70 W3 Phase 3 specs, found {len(dev['specs'])}"
    assert len(dev["families"]) == 33, f"expected 33 W3 families, found {len(dev['families'])}"
    assert W3_REGISTRY_FAMILIES <= dev["families"], "W3 registry families not fully discovered"
    assert dev["registry_version"] == "2.0.0", dev["registry_version"]
    assert dev["registry_family_count"] == 33, dev["registry_family_count"]
    assert not (set(families) & dev["families"]), "template-family overlap with W3 Phase 3 corpus"
    assert not dev["seed_overlaps"], f"W4 seed range overlaps W3 manifest: {dev['seed_overlaps']}"
    assert not any("heldout" in path for path in dev["scanned"]), (
        "discovery scanned sealed directory"
    )


def test_entities_brands_and_5gram_separation(loaded) -> None:
    blob = "\n".join(
        json.dumps(obj, sort_keys=True).lower() for obj in (loaded["inputs"], loaded["truths"])
    )
    for name in sorted(W3_STATIC_DENY_NAMES):
        assert name not in blob, f"W3 name/brand appears in held-out set: {name}"
    ours = _heldout_identity(loaded)
    for truth in loaded["truths"]:
        spec = truth["scenario_spec"]
        for party_key in ("creator_name", "brand_name"):
            party = spec["parties"][party_key].lower()
            assert party not in W3_STATIC_DENY_NAMES, party
        bundle = loaded["input_by_id"][truth["case_id"]]["deal_bundle"]
        for entity in (bundle["creator"]["name"].lower(), bundle["brand"]["name"].lower()):
            for real in REAL_BRAND_DENY:
                assert not re.search(rf"(?<![a-z0-9]){re.escape(real)}(?![a-z0-9])", entity), (
                    truth["case_id"],
                    entity,
                    real,
                )
    dev = _discover_dev_material()
    if dev["specs"]:
        for label, key in (
            ("party/contact names", "names"),
            ("emails", "emails"),
            ("handles", "handles"),
            ("identifiers", "identifiers"),
        ):
            shared = sorted(ours[key] & dev[key])
            assert not shared, f"shared W3 {label}: {shared}"
        dev_shingles: set[tuple[str, ...]] = set()
        for spec in dev["specs"].values():
            for event in spec.get("events", []):
                text = event.get("text") if isinstance(event, dict) else None
                if isinstance(text, str):
                    dev_shingles |= _shingles(text)
        assert dev_shingles, "no shingles computed from W3 specs"
        overlap = sorted(" ".join(s) for s in (_heldout_shingles(loaded) & dev_shingles))
        assert not overlap, f"5-word shingle overlap with W3 corpus: {overlap[:5]}"


def _heldout_shingles(loaded) -> set[tuple[str, ...]]:
    result: set[tuple[str, ...]] = set()
    for truth in loaded["truths"]:
        for event in truth["scenario_spec"]["events"]:
            result |= _shingles(event["text"])
    return result


def test_no_internal_duplicate_8word_shingles(loaded) -> None:
    owners: dict[tuple[str, ...], set[str]] = {}
    for truth in loaded["truths"]:
        for event in truth["scenario_spec"]["events"]:
            for shingle in _shingles(event["text"], 8):
                owners.setdefault(shingle, set()).add(truth["case_id"])
    dups = {shingle: sorted(cases) for shingle, cases in owners.items() if len(cases) > 1}
    assert not dups, f"8-word shingles shared across held-out cases: {list(dups.items())[:5]}"


def test_private_custody_minimal_public_surface_and_docs(loaded) -> None:
    assert not SEALED.resolve().is_relative_to(REPO_ROOT.resolve()), (
        "raw held-out corpus must stay outside the shared checkout"
    )
    assert not (REPO_ROOT / "data" / "eval" / "heldout").exists(), (
        "raw held-out dir must not be in repo"
    )
    assert sorted(p.name for p in MANIFESTS.iterdir()) == ["heldout_w4_v1.manifest.json"]
    tracked = subprocess.run(
        ["git", "ls-files", "--", "data/eval/heldout", "data/test", "data/eval/manifests"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert tracked.returncode == 0
    assert "truth.jsonl" not in tracked.stdout and "inputs.jsonl" not in tracked.stdout
    public_tracked = [line for line in tracked.stdout.splitlines() if line.strip()]
    assert all(line.endswith("heldout_w4_v1.manifest.json") for line in public_tracked), (
        public_tracked
    )
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "data/eval/heldout/" in gitignore.splitlines()
    assert (SEALED / "README.md").exists()
    readme = (SEALED / "README.md").read_text(encoding="utf-8")
    assert "W4-only" in readme and "truth.jsonl" in readme and "sealed" in readme.lower()
    for doc_path in (DOCS_PATH, EVALUATION_PATH):
        assert doc_path.exists(), f"{doc_path} missing"
    docs = DOCS_PATH.read_text(encoding="utf-8")
    evaluation = EVALUATION_PATH.read_text(encoding="utf-8")
    assert loaded["manifest"]["sha256"] in docs, "docs must state the final dataset hash"
    assert "data/eval/manifests/heldout_w4_v1.manifest.json" in docs
    assert "outside" in docs.lower()
    assert "W4" in evaluation and "held-out" in evaluation.lower()
    for truth in loaded["truths"]:
        for event in truth["scenario_spec"]["events"]:
            assert event["text"] not in docs, f"docs leak event text from {truth['case_id']}"
            assert event["text"] not in evaluation, (
                f"EVALUATION.md leaks event text from {truth['case_id']}"
            )
    custody = loaded["custody"]
    assert custody["dataset_sha256"] == loaded["manifest"]["sha256"]
    assert custody["case_count"] == 29
    assert custody["files"]["truth.jsonl"]["sha256"] != custody["files"]["inputs.jsonl"]["sha256"]
