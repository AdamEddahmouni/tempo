"""Provenance for the Arena artifact, computed from the actual run.

Nothing here is a constant that claims something that did not happen: the
commit is read from git, the dataset digest from the inputs the run consumed,
the models from the inference configuration that actually executed (empty in
rules-only), and the command from the invocation.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.arena.execution import ArenaExecution, ArenaInference
from app.arena.inputs import PROJECT_ROOT, ArenaCorpus, repo_relative
from app.inference import InferenceMode
from app.integration.engine import ENGINE_NAME

SCHEMA_KIND = "participant_defined_not_official_ovo_schema"
SCHEMA_VERSION = "tempo.arena.participant.v1"
COMPETITION = {
    "event": "OVO Hack 48",
    "track": "Track 3 — Rescue the Stalled Deal",
    "portal_track_key": "Rescue",
    "official_arena_schema_available": False,
    "notice": (
        "Participant-defined format. No official OVO Arena input corpus or answers "
        "schema was released; this file is generated from Tempo's own public synthetic "
        "showcase deals and is not an official OVO Arena result."
    ),
}


class ArenaProvenanceError(RuntimeError):
    """Git or configuration provenance could not be established honestly."""


@dataclass(frozen=True)
class GitState:
    commit: str
    tracked_dirty: bool


def git_state(root: Path = PROJECT_ROOT) -> GitState:
    """The exact commit and whether tracked files have uncommitted changes."""

    def _git(*args: str) -> str:
        try:
            completed = subprocess.run(
                ["git", *args],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ArenaProvenanceError(f"git is unavailable: {exc}") from exc
        if completed.returncode != 0:
            raise ArenaProvenanceError(
                f"git {' '.join(args)} failed: {completed.stderr.strip() or completed.returncode}"
            )
        return completed.stdout.strip()

    commit = _git("rev-parse", "HEAD")
    if len(commit) != 40 or any(char not in "0123456789abcdef" for char in commit):
        raise ArenaProvenanceError(f"git rev-parse HEAD returned {commit!r}, not a 40-char SHA")
    status = _git("status", "--porcelain", "--untracked-files=no")
    return GitState(commit=commit, tracked_dirty=bool(status))


def utc_timestamp(moment: datetime | None = None) -> str:
    moment = (moment or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return moment.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _versions(executions: list[ArenaExecution], attribute: str) -> str:
    values = sorted({getattr(execution.decision, attribute) for execution in executions})
    return ",".join(values)


def build_provenance(
    *,
    corpus: ArenaCorpus,
    dataset_sha256: str,
    executions: list[ArenaExecution],
    inference: ArenaInference,
    generator_command: str,
    generated_at: datetime | None = None,
    git: GitState | None = None,
) -> dict:
    """The schema's provenance object, filled from this run's real values."""

    if not executions:
        raise ArenaProvenanceError("cannot write provenance for an empty run")
    if inference.mode is InferenceMode.RULES_ONLY:
        inference_mode = "rules_only"
        llm_provider = "mock"
        models_used: list[str] = []
    elif inference.mode is InferenceMode.MODEL_ASSISTED:
        inference_mode = "model_assisted"
        llm_provider = inference.provider
        models_used = list(inference.models)
    else:  # pragma: no cover - ArenaInference already refuses 'mock'
        raise ArenaProvenanceError(f"inference mode {inference.mode.value!r} cannot be exported")
    state = git or git_state()
    return {
        "dataset_id": corpus.dataset_id,
        "dataset_path": repo_relative(corpus.index_path),
        "dataset_sha256": dataset_sha256,
        "is_internal_synthetic": True,
        "not_official_arena": True,
        "engine_name": ENGINE_NAME,
        "engine_commit_sha": state.commit,
        "inference_mode": inference_mode,
        "llm_provider": llm_provider,
        "models_used": models_used,
        "policy_version": _versions(executions, "policy_version"),
        "weights_version": _versions(executions, "weights_version"),
        "generated_at_utc": utc_timestamp(generated_at),
        "generator_command": generator_command,
    }
