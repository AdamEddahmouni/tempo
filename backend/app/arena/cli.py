"""``python -m app.cli arena`` - generate or validate the Arena artifact.

Exit codes (documented in ``arena/README.md``):

* ``0`` success;
* ``2`` usage, input or configuration problem (nothing was run);
* ``3`` the export failed during execution, mapping, provenance, schema
  validation or writing (no artifact is replaced).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from app.arena.execution import ArenaExecutionError, ArenaInference
from app.arena.export import (
    DEFAULT_OUTPUT,
    DEFAULT_SCHEMA,
    HELDOUT_MANIFEST,
    DirtyWorktreeError,
    ExportResult,
    export_answers,
)
from app.arena.inputs import (
    FORMAT_SHOWCASE,
    SHOWCASE_INDEX,
    ArenaInputError,
    adapter_for,
)
from app.arena.mapping import ArenaMappingError
from app.arena.provenance import ArenaProvenanceError
from app.arena.validation import ArenaValidationError, load_schema, validate_document
from app.arena.writer import ArenaWriteError
from app.inference import InferenceConfigurationError, InferenceMode, configured_mode
from app.settings import ConfigurationError, get_settings

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_FAILED = 3


class ArenaCliError(RuntimeError):
    """A configuration combination the Arena command refuses to run."""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--input",
        default=str(SHOWCASE_INDEX),
        help="showcase directory or showcase_index.json (default: the public W3 showcase)",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUTPUT),
        help="artifact path (default: arena/answers.json in this checkout)",
    )
    parser.add_argument(
        "--schema",
        default=str(DEFAULT_SCHEMA),
        help="participant Arena JSON schema (default: arena/schema/...)",
    )
    parser.add_argument(
        "--validate-only",
        metavar="ANSWERS_JSON",
        default=None,
        help="validate an existing artifact against the schema and the loaded corpus; no engine run",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="development only: allow a dirty worktree (the artifact then names a commit "
        "that does not contain the running code)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite --out even when it is not a previous Arena artifact",
    )
    parser.add_argument(
        "--allow-model-assisted",
        action="store_true",
        help="paid path: only with TEMPO_INFERENCE_MODE=model_assisted, "
        "ADI_LLM_PROVIDER=adaption and explicit owner authorization",
    )


def _quote(argument: str) -> str:
    return f'"{argument}"' if any(char.isspace() for char in argument) else argument


def command_string(invocation: list[str]) -> str:
    return "python -m app.cli " + " ".join(_quote(part) for part in invocation)


def inference_from_environment(*, allow_model_assisted: bool) -> ArenaInference:
    """Build the inference configuration without ever spending silently.

    In the default ``rules_only`` mode no provider module is imported and no
    credential is read - the mere presence of ``ADAPTION_API_KEY`` changes
    nothing.
    """

    mode = configured_mode()
    if mode is InferenceMode.RULES_ONLY:
        return ArenaInference.rules_only()
    if mode is InferenceMode.MOCK:
        raise ArenaCliError(
            "TEMPO_INFERENCE_MODE=mock cannot produce an Arena artifact: the schema only "
            "admits rules_only or model_assisted, and a test double is not a model run"
        )
    if not allow_model_assisted:
        raise ArenaCliError(
            "TEMPO_INFERENCE_MODE=model_assisted is a paid, unqualified configuration; "
            "pass --allow-model-assisted only with explicit owner authorization"
        )
    settings = get_settings()
    if settings.llm_provider != "adaption":
        raise ArenaCliError(
            f"model_assisted requires ADI_LLM_PROVIDER=adaption (got {settings.llm_provider!r})"
        )
    # Deliberately last: nothing above this line can construct a provider.
    from app.providers.adaption import build_adaption_client

    client = build_adaption_client()
    model = getattr(client, "model", None)
    if not model:
        raise ArenaCliError("the Adaption client did not report a model id")
    return ArenaInference(
        mode=mode,
        llm=client,
        provider=getattr(client, "provider", "adaption"),
        models=(str(model),),
    )


def _print_summary(result: ExportResult) -> None:
    document = result.document
    provenance = document["provenance"]
    summary = document["summary"]
    entries = {entry["scenario_id"]: entry for entry in document["entries"]}
    sequences = {sequence.scenario_id: sequence for sequence in result.sequences}
    print("Arena export (participant-defined format, NOT an official OVO Arena result)")
    print(
        f"  engine: {provenance['engine_name']} @ {provenance['engine_commit_sha']} "
        f"({'clean tracked tree' if not result.git.tracked_dirty else 'DIRTY tracked tree'})"
    )
    models = ", ".join(provenance["models_used"]) or "none"
    print(
        f"  inference: {provenance['inference_mode']} "
        f"(provider {provenance['llm_provider']}, models {models})"
    )
    print(
        f"  dataset: {provenance['dataset_id']} sha256={provenance['dataset_sha256']} "
        f"from {provenance['dataset_path']}"
    )
    for scenario_id, entry in entries.items():
        diagnosis = entry["diagnosis"]
        if diagnosis["abstained"]:
            primary = "(abstained)"
        elif diagnosis["primary_blocker"]:
            primary = diagnosis["primary_blocker"]
        else:
            primary = "(no active blocker)"
        action = entry["recommended_action"]
        recommended = (
            f"{action['action_type']} ({action['candidate_id']})"
            if action is not None
            else "no unblocked candidate (null)"
        )
        sequence = sequences.get(scenario_id)
        stages = ""
        if sequence is not None:
            stages = f" stages={'->'.join(sequence.stages)} weights={sequence.weights_before}"
            if sequence.weights_after != sequence.weights_before:
                stages += f"->{sequence.weights_after}"
        print(
            f"  {scenario_id} [{entry['deal_id']}] {diagnosis['status']} "
            f"primary={primary} -> {recommended}{stages}"
        )
    quotes = sum(audit.quotes_total for audit in result.audits)
    exact = sum(audit.quotes_exact for audit in result.audits)
    normalized = sum(audit.quotes_normalized for audit in result.audits)
    print(f"  evidence: {quotes} refs verified ({exact} exact, {normalized} normalized)")
    print(
        f"  summary: {summary['total_deals']} deals, {summary['diagnosed_count']} diagnosed, "
        f"{summary['abstained_count']} abstained, "
        f"{summary['no_active_blocker_count']} no active blocker, "
        f"{summary['total_blocked_candidates']} blocked candidate checks, "
        f"invariants={'all passed' if summary['all_invariants_passed'] else 'FAILED'}"
    )
    print("  schema: valid against the participant Arena schema")
    cost = (
        "$0.00 (rules_only, no provider)"
        if result.inference_cost_usd == 0.0
        else "not reported by this exporter (model-assisted run)"
    )
    print(f"  wrote: {result.output_path} ({result.size_bytes} bytes)")
    print(f"  runtime: {result.runtime_seconds:.2f}s, inference cost: {cost}")


def _validate_only(path: Path, schema_path: Path, input_path: Path) -> int:
    if not path.exists():
        raise ArenaInputError(f"artifact to validate does not exist: {path}")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ArenaValidationError([f"{path} is not valid JSON: {exc}"]) from exc
    if not isinstance(document, dict):
        raise ArenaValidationError([f"{path} does not contain a JSON object"])
    corpus = adapter_for(FORMAT_SHOWCASE).load(input_path)
    validate_document(
        document,
        load_schema(schema_path),
        corpus=corpus,
        heldout_manifest=HELDOUT_MANIFEST,
    )
    print(
        f"Valid: {path} matches the participant Arena schema and the "
        f"{len(corpus.scenarios)}-scenario public corpus."
    )
    return EXIT_OK


def run(args: argparse.Namespace) -> int:
    if args.validate_only:
        return _validate_only(Path(args.validate_only), Path(args.schema), Path(args.input))
    inference = inference_from_environment(allow_model_assisted=bool(args.allow_model_assisted))
    invocation = list(getattr(args, "invocation", []) or [])
    result = export_answers(
        input_path=Path(args.input),
        output_path=Path(args.out),
        schema_path=Path(args.schema),
        inference=inference,
        generator_command=command_string(invocation),
        generated_at=datetime.now(timezone.utc),
        allow_dirty=bool(args.allow_dirty),
        force=bool(args.force),
    )
    _print_summary(result)
    return EXIT_OK


def main(args: argparse.Namespace) -> int:
    try:
        return run(args)
    except (ArenaInputError, ArenaCliError, InferenceConfigurationError, ConfigurationError) as exc:
        print(f"arena: invalid input or configuration: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except (
        ArenaExecutionError,
        ArenaMappingError,
        ArenaProvenanceError,
        ArenaValidationError,
        ArenaWriteError,
        DirtyWorktreeError,
    ) as exc:
        print(f"arena: export failed: {exc}", file=sys.stderr)
        if isinstance(exc, ArenaValidationError):
            for reason in exc.reasons:
                print(f"  - {reason}", file=sys.stderr)
        return EXIT_FAILED
