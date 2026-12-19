"""Top-level backend CLI.

Currently one command group:

``python -m app.cli arena``
    Generate or validate the participant-defined Arena artifact
    (``arena/answers.json``) from the real integrated engine.

The detailed evaluation CLI stays where it was: ``python -m app.eval.cli``.
"""

from __future__ import annotations

import argparse
import sys

from app.arena import cli as arena_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subcommands = parser.add_subparsers(dest="command", required=True)
    arena = subcommands.add_parser(
        "arena",
        help="generate or validate the participant-defined Arena answers",
        description=(
            "Generate arena/answers.json from the real integrated Tempo engine over the "
            "public W3 showcase corpus, or validate an existing artifact."
        ),
    )
    arena_cli.add_arguments(arena)
    arena.set_defaults(func=arena_cli.main)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    # Keep the exact invocation for provenance without depending on sys.argv
    # (tests and library callers pass argv explicitly).
    args.invocation = list(argv) if argv is not None else sys.argv[1:]
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
