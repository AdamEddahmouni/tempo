"""Custody controls for the W4 fresh-blind benchmark.

This module is public-safe: it contains no corpus content, no case text and no
truth. Raw inputs, truth, generators and case-level predictions live outside
the shared checkout in private W4 custody. Access is gated behind an explicit
authorization flag and the ``W4_QUALIFICATION_RUN=1`` opt-in, and truth access
additionally requires that prediction artifacts are already frozen.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from app.eval.dataset import heldout_home

FRESH_BLIND_DIR = "w4_fresh_blind"
PUBLIC_MANIFEST_REL = Path("data") / "eval" / "fresh_blind" / "heldout_w4_fresh_blind.manifest.json"
QUALIFICATION_ENV = "W4_QUALIFICATION_RUN"


class FreshBlindCustodyError(RuntimeError):
    """Raised when fresh-blind custody access is not authorized or not intact."""


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def fresh_blind_home() -> Path:
    # Reuse the single custody-location source of truth in the W4 loader.
    return heldout_home()


def fresh_blind_custody_dir() -> Path:
    return fresh_blind_home() / FRESH_BLIND_DIR


def public_manifest_path(root: Path | None = None) -> Path:
    return (root or repo_root()) / PUBLIC_MANIFEST_REL


def load_public_manifest(root: Path | None = None) -> dict:
    path = public_manifest_path(root)
    if not path.exists():
        raise FreshBlindCustodyError(f"fresh-blind public manifest missing at {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _require_qualification_authorization(authorize: bool, purpose: str) -> None:
    if not authorize:
        raise FreshBlindCustodyError(
            f"fresh-blind {purpose} is locked: pass authorize=True from an authorized W4 run"
        )
    if os.environ.get(QUALIFICATION_ENV) != "1":
        raise FreshBlindCustodyError(
            f"fresh-blind {purpose} is locked: set {QUALIFICATION_ENV}=1 only for an "
            "owner-authorized qualification run"
        )


def _read_sealed(name: str) -> bytes:
    path = fresh_blind_custody_dir() / name
    if not path.exists():
        raise FreshBlindCustodyError(
            f"fresh-blind custody file missing at {path}; set the W4 custody-home "
            "environment variable to the private custody directory"
        )
    return path.read_bytes()


def _custody_record() -> dict:
    path = fresh_blind_custody_dir() / "custody.json"
    if not path.exists():
        raise FreshBlindCustodyError(f"fresh-blind custody record missing at {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _verify() -> dict:
    manifest = load_public_manifest()
    custody = _custody_record()
    inputs = _read_sealed("inputs.jsonl")
    truth = _read_sealed("truth.jsonl")
    computed = hashlib.sha256(inputs + truth).hexdigest()
    problems: list[str] = []
    if computed != manifest.get("sha256"):
        problems.append("dataset hash does not match the public manifest")
    if computed != custody.get("dataset_sha256"):
        problems.append("dataset hash does not match the custody record")
    files = custody.get("files", {})
    for name, payload in (("inputs.jsonl", inputs), ("truth.jsonl", truth)):
        expected = files.get(name, {})
        if hashlib.sha256(payload).hexdigest() != expected.get("sha256"):
            problems.append(f"{name} hash mismatch")
        if len(payload) != expected.get("bytes"):
            problems.append(f"{name} size mismatch")
    case_count = sum(1 for line in inputs.decode("utf-8").splitlines() if line.strip())
    if case_count != custody.get("case_count"):
        problems.append("case count mismatch")
    if problems:
        raise FreshBlindCustodyError(f"fresh-blind custody integrity failed: {problems}")
    return {
        "dataset_id": manifest["dataset_id"],
        "dataset_sha256": computed,
        "cases": case_count,
        "verified": True,
    }


def verify_custody(authorize: bool = False) -> dict:
    """Hash-check the sealed corpus without returning any content."""
    _require_qualification_authorization(authorize, "custody verification")
    return _verify()


def load_inputs(authorize: bool = False) -> list[dict]:
    """Load sanitized system inputs only."""
    _require_qualification_authorization(authorize, "input access")
    _verify()
    return [
        json.loads(line)
        for line in _read_sealed("inputs.jsonl").decode("utf-8").splitlines()
        if line.strip()
    ]


def load_truth(authorize: bool = False, *, predictions_frozen: bool = False) -> list[dict]:
    """Load sealed truth only after prediction artifacts are frozen and hashed."""
    if not predictions_frozen:
        raise FreshBlindCustodyError(
            "fresh-blind truth access requires predictions_frozen=True with a recorded "
            "prediction hash"
        )
    _require_qualification_authorization(authorize, "truth access")
    _verify()
    return [
        json.loads(line)
        for line in _read_sealed("truth.jsonl").decode("utf-8").splitlines()
        if line.strip()
    ]
