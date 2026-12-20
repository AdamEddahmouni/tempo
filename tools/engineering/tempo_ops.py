#!/usr/bin/env python3
"""tempo_ops.py - read-only engineering operations for Tempo.

Standard library only. No network. No writes. Every command reports
PASS / FAIL / WARN / UNKNOWN with evidence.

Exit codes: 0 = PASS, WARN or UNKNOWN; 1 = FAIL; 2 = usage error.

Usage (from a worktree):
    python tools/engineering/tempo_ops.py doctor
    python tools/engineering/tempo_ops.py worktrees
    python tools/engineering/tempo_ops.py conflicts
    python tools/engineering/tempo_ops.py status --records docs/engineering/records
    python tools/engineering/tempo_ops.py context --role backend
    python tools/engineering/tempo_ops.py verify-plan --base <sha>
    python tools/engineering/tempo_ops.py handoff-check docs/w25/HANDOFF.md
    python tools/engineering/tempo_ops.py docs-check
    python tools/engineering/tempo_ops.py readiness --baseline <sha> --owns "docs/engineering/**"
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.1.0"

PASS = "PASS"
FAIL = "FAIL"
WARN = "WARN"
UNKNOWN = "UNKNOWN"

# Extended evidence vocabulary for workstream records, handoffs and reports.
SKIPPED = "SKIPPED"
INCONCLUSIVE = "INCONCLUSIVE"
NOT_RUN = "NOT RUN"
BLOCKED = "BLOCKED"
NOT_QUALIFIED = "NOT QUALIFIED"

EVIDENCE_VOCABULARY = (
    PASS,
    FAIL,
    SKIPPED,
    INCONCLUSIVE,
    NOT_RUN,
    BLOCKED,
    NOT_QUALIFIED,
    UNKNOWN,
    WARN,
)

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2

FORBIDDEN_PATH_PATTERNS = (
    "data/eval/heldout",
    "heldout",
    ".env",
    "id_rsa",
    ".pem",
    ".key",
)

SECRET_PATTERNS = (
    (re.compile(r"AKIA[0-9A-Z]{16}"), "possible AWS access key"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "possible GitHub token"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "possible API secret key"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key block"),
)

MACHINE_PATH_PATTERNS = (
    (re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+"), "Windows user-profile path"),
    (re.compile(r"[A-Za-z]:/Users/[^/\s]+"), "Windows user-profile path"),
    (re.compile(r"/home/[^/\s]+"), "POSIX home path"),
    (re.compile(r"/Users/[^/\s]+"), "macOS user-profile path"),
)

MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------
def check(name: str, status: str, detail: str = "") -> dict:
    return {"check": name, "status": status, "detail": detail}


def overall_status(checks: list[dict]) -> str:
    statuses = [c["status"] for c in checks]
    if FAIL in statuses:
        return FAIL
    if WARN in statuses:
        return WARN
    if statuses and all(s == UNKNOWN for s in statuses):
        return UNKNOWN
    return PASS


def emit(command: str, checks: list[dict], as_json: bool) -> int:
    status = overall_status(checks)
    if as_json:
        print(
            json.dumps(
                {"command": command, "status": status, "checks": checks},
                indent=2,
                sort_keys=False,
            )
        )
    else:
        widths = max((len(c["check"]) for c in checks), default=0)
        for c in checks:
            print(f"{c['status']:<7} {c['check']:<{widths}}  {c['detail']}".rstrip())
        counts = {
            s: sum(1 for c in checks if c["status"] == s)
            for s in (PASS, WARN, FAIL, UNKNOWN)
        }
        print(
            f"\n=> {status}  "
            f"({counts[PASS]} pass, {counts[WARN]} warn, {counts[FAIL]} fail, {counts[UNKNOWN]} unknown)"
        )
    return EXIT_FAIL if status == FAIL else EXIT_OK


def read_text(path: Path, max_bytes: int = 512_000) -> str:
    if path.stat().st_size > max_bytes:
        raise ValueError(f"file too large (>{max_bytes} bytes): {path}")
    return path.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Repository and path safety
# ---------------------------------------------------------------------------
class RepoError(RuntimeError):
    pass


def require_within(root: Path, candidate: Path) -> Path:
    """Resolve a path and refuse anything outside the repository root."""
    resolved_root = root.resolve()
    resolved = candidate.resolve()
    if resolved != resolved_root and resolved_root not in resolved.parents:
        raise RepoError(f"path escapes repository root: {candidate}")
    return resolved


def find_repo_root(start: Path) -> Path:
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return candidate
    raise RepoError(f"not inside a git repository: {start}")


def git_executable() -> str | None:
    return shutil.which("git")


def run_git(
    root: Path, args: list[str], timeout: int = 30
) -> subprocess.CompletedProcess | None:
    git = git_executable()
    if not git:
        return None
    try:
        return subprocess.run(
            [git, "-C", str(root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def git_text(root: Path, args: list[str]) -> str | None:
    proc = run_git(root, args)
    if proc is None or proc.returncode != 0:
        return None
    return proc.stdout.strip()


def current_branch(root: Path) -> str | None:
    text = git_text(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    return text


def resolve_root(args_root: str | None) -> Path:
    return find_repo_root(Path(args_root) if args_root else Path.cwd())


def normalize_pattern(pattern: str) -> str:
    p = pattern.replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p.rstrip("/") if p not in ("/", "**") else p


def pattern_base(pattern: str) -> str:
    """The literal path prefix before the first wildcard."""
    p = normalize_pattern(pattern)
    match = re.search(r"[*?\[]", p)
    base = p[: match.start()] if match else p
    return base.rstrip("/")


def validate_pattern(pattern: str) -> str | None:
    """Return an error message for an unsafe or invalid ownership pattern."""
    p = pattern.replace("\\", "/").strip()
    if not p:
        return "empty pattern"
    if p.startswith("/"):
        return "absolute path"
    if re.match(r"^[A-Za-z]:", p):
        return "drive-qualified path"
    if any(segment == ".." for segment in p.split("/")):
        return "path traversal ('..')"
    return None


def _overlap_core(a: str, b: str) -> bool:
    if a == b or a == "**" or b == "**":
        return True
    if re.search(r"[*?\[]", a) or re.search(r"[*?\[]", b):
        base_a, base_b = pattern_base(a), pattern_base(b)
        if not base_a or not base_b:
            return True
        if base_a == base_b:
            return True
        return base_b.startswith(base_a + "/") or base_a.startswith(base_b + "/")
    return a == b


def patterns_overlap_state(a: str, b: str) -> bool | None:
    """Tri-state overlap: True, False, or None when it cannot be determined.

    Invalid patterns (absolute, traversal) return None: the caller must
    report UNKNOWN rather than claiming a conflict-free state.
    """
    if validate_pattern(a) or validate_pattern(b):
        return None
    a, b = normalize_pattern(a), normalize_pattern(b)
    return _overlap_core(a, b)


def case_only_difference(a: str, b: str) -> bool:
    """True when two patterns overlap only because Windows is case-insensitive."""
    a, b = normalize_pattern(a), normalize_pattern(b)
    return not _overlap_core(a, b) and _overlap_core(a.lower(), b.lower())


def patterns_overlap(a: str, b: str) -> bool:
    """Conservative boolean wrapper around patterns_overlap_state.

    None (undeterminable) and case-only overlaps are reported as an overlap,
    so callers that only accept a boolean never conclude 'conflict-free'
    from missing or case-sensitive information.
    """
    state = patterns_overlap_state(a, b)
    if state is None or state:
        return True
    return case_only_difference(a, b)


def path_matches(path: str, pattern: str) -> bool:
    path = path.replace("\\", "/")
    pattern = normalize_pattern(pattern)
    if fnmatch.fnmatchcase(path, pattern):
        return True
    # A directory pattern like "docs/engineering" also owns everything below it.
    return not re.search(r"[*?\[]", pattern) and (
        path == pattern or path.startswith(pattern + "/")
    )


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------
def cmd_doctor(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("doctor", [check("repository", FAIL, str(exc))], args.json)

    checks.append(check("repository", PASS, str(root)))
    git = git_executable()
    checks.append(check("git", PASS if git else FAIL, git or "git not found on PATH"))
    py_ok = sys.version_info >= (3, 10)
    checks.append(
        check(
            "python",
            PASS if py_ok else FAIL,
            sys.version.split()[0] + " (requires >= 3.10)",
        )
    )

    if not git:
        checks.append(check("branch", UNKNOWN, "git unavailable"))
        checks.append(check("working tree", UNKNOWN, "git unavailable"))
        checks.append(check("checkout role", UNKNOWN, "git unavailable"))
    else:
        branch = current_branch(root)
        checks.append(
            check(
                "branch",
                WARN if branch in (None, "HEAD") else PASS,
                branch or "detached/unknown",
            )
        )

        porcelain = git_text(root, ["status", "--porcelain"])
        if porcelain is None:
            checks.append(check("working tree", UNKNOWN, "git status failed"))
        elif porcelain:
            count = len([ln for ln in porcelain.splitlines() if ln.strip()])
            checks.append(
                check(
                    "working tree",
                    WARN,
                    f"dirty ({count} entries) - expected only if it is your work",
                )
            )
        else:
            checks.append(check("working tree", PASS, "clean"))

        listing = git_text(root, ["worktree", "list", "--porcelain"])
        entries = parse_worktrees(listing or "")
        if entries:
            main_path = Path(entries[0]["path"]).resolve()
            if root.resolve() == main_path:
                checks.append(
                    check(
                        "checkout role",
                        WARN,
                        "this is the shared root checkout - create/enter your worktree before development",
                    )
                )
            else:
                checks.append(check("checkout role", PASS, "linked worktree"))
        else:
            checks.append(check("checkout role", UNKNOWN, "worktree list unavailable"))

    agents = root / "AGENTS.md"
    if agents.is_file():
        text = read_text(agents)
        lines = text.count("\n") + (0 if text.endswith("\n") else 1)
        if lines > 500:
            checks.append(
                check("AGENTS.md", FAIL, f"{lines} lines (root file must stay lean)")
            )
        elif lines > 250:
            checks.append(check("AGENTS.md", WARN, f"{lines} lines (target 100-200)"))
        else:
            checks.append(check("AGENTS.md", PASS, f"{lines} lines"))
        if len(text.encode("utf-8")) > 24_000:
            checks.append(
                check(
                    "AGENTS.md bytes",
                    WARN,
                    "> 24 KB (Antigravity truncates rule files at 24 KB)",
                )
            )
    else:
        checks.append(check("AGENTS.md", FAIL, "missing at repository root"))

    for rel in (
        "docs/engineering/README.md",
        "docs/engineering/AUTHORITY.md",
        "tools/engineering/tempo_ops.py",
    ):
        target = root / rel
        checks.append(
            check(
                rel,
                PASS if target.is_file() else WARN,
                "present" if target.is_file() else "missing",
            )
        )

    # Instruction inventory: report every instruction file visible to a harness.
    instruction_names = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        if ".git" in rel_dir.parts or ".worktrees" in rel_dir.parts:
            dirnames[:] = []
            continue
        dirnames[:] = [
            d
            for d in dirnames
            if d not in {".git", ".worktrees", "node_modules", ".venv", "dist"}
        ]
        for name in instruction_names:
            if name in filenames:
                found.append(str((rel_dir / name).as_posix()))
    checks.append(
        check(
            "instruction inventory",
            PASS,
            ", ".join(found) if found else "no instruction files found",
        )
    )
    return emit("doctor", checks, args.json)


# ---------------------------------------------------------------------------
# worktrees
# ---------------------------------------------------------------------------
def parse_worktrees(porcelain: str) -> list[dict]:
    entries: list[dict] = []
    current: dict = {}
    for raw in porcelain.splitlines():
        if not raw.strip():
            if current:
                entries.append(current)
                current = {}
            continue
        key, _, value = raw.partition(" ")
        if key == "worktree":
            if current:
                entries.append(current)
            current = {"path": value}
        elif key == "HEAD":
            current["head"] = value
        elif key == "branch":
            current["branch"] = value.removeprefix("refs/heads/")
        elif key in ("detached", "bare", "prunable", "locked"):
            current[key] = value or True
    if current:
        entries.append(current)
    return entries


def cmd_worktrees(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("worktrees", [check("repository", FAIL, str(exc))], args.json)
    if not git_executable():
        return emit(
            "worktrees", [check("git", FAIL, "git not found on PATH")], args.json
        )
    listing = git_text(root, ["worktree", "list", "--porcelain"])
    if listing is None:
        return emit(
            "worktrees", [check("git", FAIL, "git worktree list failed")], args.json
        )
    entries = parse_worktrees(listing)
    branches: dict[str, int] = {}
    for entry in entries:
        path = Path(entry["path"])
        exists = path.is_dir()
        branch = entry.get("branch", "detached")
        branches[branch] = branches.get(branch, 0) + 1
        marker = " (current)" if path.resolve() == root.resolve() else ""
        detail = f"{branch} @ {entry.get('head', '?')[:10]}{marker}"
        if not exists:
            checks.append(
                check(
                    entry["path"], WARN, f"{detail} - registered but directory missing"
                )
            )
        else:
            checks.append(check(entry["path"], PASS, detail))
    for branch, count in branches.items():
        if count > 1 and branch != "detached":
            checks.append(
                check(f"branch {branch}", FAIL, f"checked out in {count} worktrees")
            )
    if not entries:
        checks.append(check("worktrees", UNKNOWN, "none reported"))
    return emit("worktrees", checks, args.json)


# ---------------------------------------------------------------------------
# conflicts
# ---------------------------------------------------------------------------
def load_json_file(path: Path) -> tuple[object | None, str | None]:
    try:
        return json.loads(read_text(path)), None
    except FileNotFoundError:
        return None, f"missing: {path}"
    except (ValueError, OSError) as exc:
        return None, f"invalid JSON in {path}: {exc}"


def ownership_findings(records: list[dict]) -> tuple[list[dict], dict]:
    """Shared ownership analysis for `conflicts` and `readiness`.

    Reports confirmed overlaps as FAIL, case-only or undeterminable ones as
    WARN, and active records with no declared paths as UNKNOWN. Never reports
    a conflict-free state when information is incomplete.
    """
    checks: list[dict] = []
    stats = {"confirmed": 0, "potential": 0, "undetermined": 0, "undeclared": 0}
    active = [r for r in records if r.get("status") == "active"]
    for record in active:
        owns = record.get("owns") or []
        if not owns:
            stats["undeclared"] += 1
            checks.append(
                check(
                    f"ownership {record.get('id', '?')}",
                    WARN,
                    "UNKNOWN: active record declares no owned paths; ownership cannot be established",
                )
            )
        for pattern in owns:
            error = validate_pattern(pattern)
            if error:
                checks.append(
                    check(
                        f"pattern {record.get('id', '?')}",
                        FAIL,
                        f"{pattern!r}: {error}",
                    )
                )
    for index, first in enumerate(active):
        for second in active[index + 1 :]:
            for a in first.get("owns") or []:
                for b in second.get("owns") or []:
                    if validate_pattern(a) or validate_pattern(b):
                        continue
                    state = patterns_overlap_state(a, b)
                    if state is None:
                        stats["undetermined"] += 1
                        checks.append(
                            check(
                                f"overlap? {first['id']} / {second['id']}",
                                WARN,
                                f"cannot determine: {a} <-> {b}; treat as potential conflict",
                            )
                        )
                    elif state:
                        stats["confirmed"] += 1
                        checks.append(
                            check(
                                f"overlap {first['id']} / {second['id']}",
                                FAIL,
                                f"{a} <-> {b}",
                            )
                        )
                    elif case_only_difference(a, b):
                        stats["potential"] += 1
                        checks.append(
                            check(
                                f"overlap? {first['id']} / {second['id']}",
                                WARN,
                                f"case-only difference (Windows treats these as the same path): {a} <-> {b}",
                            )
                        )
            for exclusion in first.get("excludes") or []:
                for own in second.get("owns") or []:
                    if patterns_overlap_state(exclusion, own) is True:
                        checks.append(
                            check(
                                f"exclusion {first['id']} / {second['id']}",
                                WARN,
                                f"{first['id']} excludes {exclusion} while {second['id']} owns {own}; clarify",
                            )
                        )
    if not checks:
        checks.append(
            check(
                "ownership overlaps", PASS, f"none among {len(active)} active records"
            )
        )
    return checks, stats


def cmd_conflicts(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("conflicts", [check("repository", FAIL, str(exc))], args.json)
    registry = (
        Path(args.registry)
        if args.registry
        else root / "docs/engineering/registry/ownership-map.json"
    )
    try:
        registry = require_within(root, registry)
    except RepoError as exc:
        return emit("conflicts", [check("registry path", FAIL, str(exc))], args.json)
    data, error = load_json_file(registry)
    if error:
        return emit("conflicts", [check("registry", FAIL, error)], args.json)
    records = data.get("records") if isinstance(data, dict) else None
    if not isinstance(records, list):
        return emit(
            "conflicts",
            [check("registry", FAIL, "expected an object with a 'records' list")],
            args.json,
        )

    parsed: list[dict] = []
    for index, record in enumerate(records):
        if (
            not isinstance(record, dict)
            or not record.get("id")
            or not isinstance(record.get("owns", []), list)
        ):
            checks.append(
                check(f"record[{index}]", FAIL, "needs 'id' and a list 'owns'")
            )
            continue
        owns = [p for p in record.get("owns", []) if isinstance(p, str)]
        excludes = [p for p in record.get("excludes", []) if isinstance(p, str)]
        bad = [p for p in record.get("owns", []) if not isinstance(p, str)]
        if bad:
            checks.append(
                check(
                    f"record {record['id']}",
                    WARN,
                    f"ignored non-string owns entries: {bad!r}",
                )
            )
        parsed.append(
            {
                "id": record["id"],
                "status": record.get("status", "unknown"),
                "owns": owns,
                "excludes": excludes,
                "worktree": record.get("worktree"),
            }
        )

    entries = parse_worktrees(git_text(root, ["worktree", "list", "--porcelain"]) or "")
    existing = {Path(e["path"]).resolve() for e in entries}
    for record in parsed:
        worktree = record.get("worktree")
        if worktree:
            target = (root / worktree).resolve()
            checks.append(
                check(
                    f"worktree {record['id']}",
                    PASS if target in existing else WARN,
                    worktree
                    + (
                        " present"
                        if target in existing
                        else " declared but not checked out"
                    ),
                )
            )

    active = [r for r in parsed if r["status"] == "active"]
    findings, stats = ownership_findings(parsed)
    checks.extend(findings)
    updated = (
        parse_timestamp(str(data.get("updated_at", "")))
        if isinstance(data, dict)
        else None
    )
    if updated is None:
        checks.append(
            check("registry freshness", WARN, "missing or unreadable updated_at")
        )
    else:
        age_days = (datetime.now(timezone.utc) - updated).total_seconds() / 86400
        checks.append(
            check(
                "registry freshness",
                WARN if age_days > args.stale_days else PASS,
                f"updated_at is {age_days:.1f} day(s) old"
                + (" - stale, re-verify owners" if age_days > args.stale_days else ""),
            )
        )
    checks.append(
        check(
            "records",
            PASS,
            f"{len(parsed)} parsed, {len(active)} active, "
            f"{stats['confirmed']} confirmed overlap(s), {stats['potential']} case-only, "
            f"{stats['undetermined']} undetermined",
        )
    )
    return emit("conflicts", checks, args.json)


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------
def parse_timestamp(value: str) -> datetime | None:
    try:
        normalized = value.replace("Z", "+00:00")
        stamp = datetime.fromisoformat(normalized)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return stamp
    except (ValueError, AttributeError):
        return None


def cmd_status(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("status", [check("repository", FAIL, str(exc))], args.json)
    records_dir = (
        Path(args.records) if args.records else root / "docs/engineering/records"
    )
    try:
        records_dir = require_within(root, records_dir)
    except RepoError as exc:
        return emit("status", [check("records path", FAIL, str(exc))], args.json)
    if not records_dir.is_dir():
        return emit(
            "status",
            [
                check(
                    "records",
                    UNKNOWN,
                    f"no records directory yet: {records_dir} (create per-workstream records when needed)",
                )
            ],
            args.json,
        )
    now = datetime.now(timezone.utc)
    files = sorted(records_dir.glob("*.json"))
    if not files:
        checks.append(
            check("records", UNKNOWN, "directory exists but contains no *.json records")
        )
    for path in files:
        data, error = load_json_file(path)
        if error:
            checks.append(check(path.name, FAIL, error))
            continue
        if not isinstance(data, dict) or not data.get("id") or not data.get("state"):
            checks.append(check(path.name, FAIL, "missing required 'id' or 'state'"))
            continue
        stamp = parse_timestamp(str(data.get("updated_at", "")))
        if stamp is None:
            checks.append(
                check(
                    f"{data['id']} {data['state']}",
                    WARN,
                    f"{path.name}: unreadable updated_at",
                )
            )
            continue
        age_days = (now - stamp).total_seconds() / 86400
        stale = age_days > args.stale_days
        detail = f"{path.name}: {data.get('branch', 'no branch')} @ {str(data.get('head_commit', '?'))[:10]}"
        checks.append(
            check(
                f"{data['id']} {data['state']}",
                WARN if stale else PASS,
                detail + (f" - stale ({age_days:.1f} days)" if stale else ""),
            )
        )
    return emit("status", checks, args.json)


# ---------------------------------------------------------------------------
# context
# ---------------------------------------------------------------------------
ROLE_CONTEXT: dict[str, dict] = {
    "general": {
        "required": [
            "AGENTS.md",
            "docs/engineering/README.md",
            "docs/engineering/WORKFLOW.md",
        ],
        "conditional": ["docs/PROJECT_STATE.md", "docs/engineering/AGENT_PROTOCOL.md"],
        "optional": ["docs/README.md", "docs/GETTING_STARTED.md"],
        "excluded": ["docs/w4/", "docs/w7/", "data/eval/heldout/"],
        "commands": ["python tools/engineering/tempo_ops.py doctor"],
    },
    "frontend": {
        "required": [
            "AGENTS.md",
            "frontend/README.md",
            "docs/engineering/VERIFICATION.md",
        ],
        "conditional": ["docs/NAMING_CONVENTIONS.md", "frontend/design/README.md"],
        "optional": ["docs/PRODUCT_LANGUAGE.md"],
        "excluded": ["docs/w4/", "docs/w7/", "data/eval/heldout/"],
        "commands": ["cd frontend; npm run typecheck; npm test"],
    },
    "backend": {
        "required": [
            "AGENTS.md",
            "backend/pyproject.toml",
            "contracts/README.md",
            "docs/engineering/VERIFICATION.md",
        ],
        "conditional": ["docs/W0_FOUNDATION.md", "docs/w5/"],
        "optional": ["docs/EVALUATION.md"],
        "excluded": ["frontend/design/", "data/eval/heldout/"],
        "commands": ["cd backend; .\\.venv\\Scripts\\python.exe -m pytest"],
    },
    "domain": {
        "required": ["AGENTS.md", "contracts/README.md", "docs/PRODUCT_LANGUAGE.md"],
        "conditional": ["docs/w3/", "docs/EVALUATION.md"],
        "optional": ["docs/W0_FOUNDATION.md"],
        "excluded": ["data/eval/heldout/"],
        "commands": ["cd backend; .\\.venv\\Scripts\\python.exe -m pytest tests -q"],
    },
    "ai-provider": {
        "required": ["AGENTS.md", "docs/ADAPTION.md", "backend/app/inference.py"],
        "conditional": ["docs/w7/", "docs/engineering/RESOURCES.md"],
        "optional": ["docs/EVALUATION.md"],
        "excluded": ["data/eval/heldout/", ".env"],
        "commands": [
            "cd backend; .\\.venv\\Scripts\\python.exe -m pytest tests/providers -q"
        ],
    },
    "evaluation": {
        "required": ["AGENTS.md", "docs/EVALUATION.md", "docs/w4/EVAL_PROTOCOL.md"],
        "conditional": ["docs/PROJECT_STATE.md", "docs/engineering/VERIFICATION.md"],
        "optional": ["docs/w4/METRICS.md"],
        "excluded": ["data/eval/heldout/ (W4 custody only)"],
        "commands": [
            "cd backend; .\\.venv\\Scripts\\python.exe -m pytest tests/eval -q"
        ],
    },
    "reviewer": {
        "required": [
            "AGENTS.md",
            "docs/engineering/VERIFICATION.md",
            "docs/engineering/templates/REVIEW.md",
        ],
        "conditional": ["docs/w25/REVIEW_CHECKLIST.md", "docs/PROJECT_STATE.md"],
        "optional": ["docs/engineering/AUTHORITY.md"],
        "excluded": ["data/eval/heldout/"],
        "commands": ["python tools/engineering/tempo_ops.py verify-plan --base <sha>"],
    },
    "integration": {
        "required": [
            "AGENTS.md",
            "docs/engineering/PARALLEL_DEVELOPMENT.md",
            "docs/engineering/RELEASE_AND_RECOVERY.md",
        ],
        "conditional": [
            "docs/PROJECT_STATE.md",
            "docs/w8/RUNBOOK.md",
            "docs/engineering/sops/INTEGRATE.md",
        ],
        "optional": ["docs/w8/W8_R6_RELEASE_REPORT.md"],
        "excluded": ["data/eval/heldout/", "other worktrees"],
        "commands": ["python tools/engineering/tempo_ops.py conflicts"],
    },
    "release": {
        "required": [
            "AGENTS.md",
            "docs/PROJECT_STATE.md",
            "docs/engineering/RELEASE_AND_RECOVERY.md",
        ],
        "conditional": ["docs/w8/W8_R6_RELEASE_REPORT.md", "docs/SUBMISSION.md"],
        "optional": ["docs/EVALUATION.md"],
        "excluded": ["data/eval/heldout/", "experimental branches"],
        "commands": ["python tools/engineering/tempo_ops.py readiness"],
    },
    "docs": {
        "required": ["AGENTS.md", "docs/README.md", "docs/NAMING_CONVENTIONS.md"],
        "conditional": ["docs/engineering/KNOWLEDGE.md", "docs/PROJECT_STATE.md"],
        "optional": ["docs/PRODUCT_LANGUAGE.md"],
        "excluded": ["data/eval/heldout/"],
        "commands": ["python tools/engineering/tempo_ops.py docs-check"],
    },
    "product": {
        "required": ["README.md", "docs/PROPOSAL.md", "docs/PRODUCT_LANGUAGE.md"],
        "conditional": ["docs/EVALUATION.md", "docs/DISCLOSURES.md"],
        "optional": ["docs/w6/"],
        "excluded": ["data/eval/heldout/"],
        "commands": [],
    },
    "media": {
        "required": ["README.md", "docs/w8/W10_DEMO_HANDOFF.md"],
        "conditional": ["frontend/verification/", "docs/PRODUCT_LANGUAGE.md"],
        "optional": ["docs/w10/"],
        "excluded": ["data/eval/heldout/", ".env"],
        "commands": [],
    },
    "compliance": {
        "required": [
            "docs/SUBMISSION.md",
            "docs/DISCLOSURES.md",
            "docs/PROJECT_STATE.md",
        ],
        "conditional": ["docs/w9/", "arena/README.md", "AGENTS.md"],
        "optional": ["docs/PROPOSAL.md"],
        "excluded": ["data/eval/heldout/", ".env"],
        "commands": ["python tools/engineering/tempo_ops.py docs-check"],
    },
}

ROLE_ALIASES = {
    "new": "general",
    "engineer": "general",
    "frontend-engineer": "frontend",
    "backend-engineer": "backend",
    "domain-intelligence": "domain",
    "ai": "ai-provider",
    "provider": "ai-provider",
    "eval": "evaluation",
    "integrate": "integration",
    "integrator": "integration",
    "release-engineer": "release",
    "documentation": "docs",
    "researcher": "product",
    "demo": "media",
    "submission": "compliance",
}


def cmd_context(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("context", [check("repository", FAIL, str(exc))], args.json)
    role = (args.role or "").strip().lower()
    role = ROLE_ALIASES.get(role, role)
    if role not in ROLE_CONTEXT:
        return emit(
            "context",
            [
                check(
                    "role",
                    FAIL,
                    f"unknown role '{args.role}'. Available: {', '.join(sorted(ROLE_CONTEXT))}",
                )
            ],
            args.json,
        )
    spec = ROLE_CONTEXT[role]
    checks.append(check("role", PASS, role))
    for group in ("required", "conditional", "optional"):
        for rel in spec[group]:
            target = root / rel.split(" ")[0]
            exists = target.exists()
            status = PASS if exists else (WARN if group == "required" else UNKNOWN)
            checks.append(
                check(f"{group}: {rel}", status, "exists" if exists else "not present")
            )
    for rel in spec["excluded"]:
        checks.append(check(f"excluded: {rel}", PASS, "do not read"))
    for command in spec["commands"]:
        checks.append(check("command", PASS, command))
    return emit("context", checks, args.json)


# ---------------------------------------------------------------------------
# verify-plan
# ---------------------------------------------------------------------------
CATEGORY_CHECKS: dict[str, list[str]] = {
    "contracts": [
        "Regenerate: cd backend; python scripts/export_schemas.py",
        "Contract tests: cd backend; python -m pytest tests/test_contracts.py",
        "Frontend consumer check: cd frontend; npm run typecheck; npm test",
        "Notify dependent workstreams before merge",
    ],
    "frontend": [
        "cd frontend; npm run typecheck",
        "cd frontend; npm test",
        "cd frontend; npm run build",
    ],
    "backend": ["cd backend; python -m pytest", "cd backend; python -m ruff check ."],
    "policy-safety": [
        "cd backend; python -m pytest (policy/consent suites)",
        "Negative controls: forbidden action still blocked, consent still enforced",
        "Independent review required",
    ],
    "evaluation": [
        "Protocol conformance and leakage checks",
        "Never run private benchmarks in a shared checkout (W4 custody)",
    ],
    "ai-provider": [
        "Mock tests and offline fallback tests",
        "No paid calls without explicit authorization and a cost estimate",
    ],
    "docs": [
        "python tools/engineering/tempo_ops.py docs-check",
        "Check commands and claims against the code",
    ],
    "tooling": ["python -m unittest discover -s tools/engineering/tests -v"],
    "infra": ["Inspect configuration diff; no global configuration changes"],
    "other": ["Classify manually; justify why no standard check applies"],
}


def classify_path(path: str) -> list[str]:
    p = path.replace("\\", "/")
    segments = p.split("/")
    env_like = any(
        seg == ".env" or (seg.startswith(".env.") and not seg.endswith(".example"))
        for seg in segments
    )
    if (
        p == "data/eval/heldout"
        or p.startswith("data/eval/heldout/")
        or env_like
        or p.endswith((".pem", ".key"))
    ):
        return ["forbidden"]
    categories: list[str] = []
    if p.startswith(("contracts/", "backend/app/domain/")):
        categories.append("contracts")
    if p.startswith("frontend/"):
        categories.append("frontend")
    if p.startswith("backend/"):
        categories.append("backend")
    if (
        p.startswith(
            (
                "backend/app/actions/",
                "backend/app/intelligence/",
                "backend/app/context/",
                "backend/app/api/",
            )
        )
        or p == "backend/app/inference.py"
    ):
        categories.append("policy-safety")
    if p.startswith(("backend/app/eval/", "data/eval/")) or p == "docs/EVALUATION.md":
        categories.append("evaluation")
    if (
        p.startswith(("backend/app/providers/", "backend/app/llm/"))
        or p in ("docs/ADAPTION.md",)
        or p.startswith("data/adaption/")
    ):
        categories.append("ai-provider")
    if p.endswith((".md", ".txt")) or p.startswith("docs/"):
        categories.append("docs")
    if p.startswith(("tools/", "scripts/")):
        categories.append("tooling")
    if (
        p.startswith((".github/",))
        or p.endswith((".toml", ".cfg", ".ini"))
        or p in (".gitignore", ".gitattributes")
    ):
        categories.append("infra")
    if not categories:
        categories.append("other")
    # de-duplicate, keep order
    return list(dict.fromkeys(categories))


def parse_name_status_z(text: str) -> list[dict]:
    """Parse `git diff --name-status -z -M` output (handles renames)."""
    fields = text.split("\0")
    entries: list[dict] = []
    index = 0
    while index < len(fields):
        status = fields[index]
        index += 1
        if not status:
            continue
        if index >= len(fields):
            break
        if status[0] in ("R", "C"):
            old = fields[index]
            index += 1
            new = fields[index] if index < len(fields) else old
            index += 1
            entries.append({"status": status, "old_path": old, "path": new})
        else:
            entries.append({"status": status, "path": fields[index]})
            index += 1
    return entries


def parse_porcelain_paths(text: str) -> list[str]:
    """Extract paths from `git status --porcelain` (v1), including both sides of renames.

    Tolerates leading whitespace being stripped from the first line.
    """
    paths: list[str] = []
    for line in text.splitlines():
        if len(line) < 3:
            continue
        payload = line[2:].lstrip()
        if " -> " in payload:
            old, new = payload.split(" -> ", 1)
            paths.extend([old.strip('"'), new.strip('"')])
        elif payload:
            paths.append(payload.strip('"'))
    return paths


def entry_paths(entries: list[dict]) -> list[str]:
    """Every path an entry touches; both sides of a rename count for ownership."""
    paths: list[str] = []
    for entry in entries:
        if entry.get("old_path"):
            paths.append(entry["old_path"])
        paths.append(entry["path"])
    return sorted(dict.fromkeys(paths))


def changed_entries(root: Path, base: str) -> tuple[list[dict] | None, str | None]:
    proc = run_git(root, ["diff", "--name-status", "-z", "-M", base])
    if proc is None or proc.returncode != 0:
        return None, (
            proc.stderr.strip() if proc and proc.stderr.strip() else "git diff failed"
        )
    entries = parse_name_status_z(proc.stdout)
    untracked = run_git(root, ["ls-files", "--others", "--exclude-standard", "-z"])
    if untracked is not None and untracked.returncode == 0:
        for path in untracked.stdout.split("\0"):
            if path:
                entries.append({"status": "?", "path": path})
    return entries, None


def changed_paths(root: Path, base: str) -> tuple[list[str] | None, str | None]:
    entries, error = changed_entries(root, base)
    if entries is None:
        return None, error
    return entry_paths(entries), None


FRONTEND_TEST = re.compile(r"^frontend/.*\.test\.(ts|tsx)$")
DEFAULT_FRONTEND_TEST = re.compile(r"^frontend/tests/.*\.test\.(ts|tsx)$")
RUNNER_CONFIG = re.compile(
    r"(^|/)(vitest|vite|jest|playwright)\.config\.[cm]?[jt]s$"
    r"|(^|/)conftest\.py$|(^|/)pytest\.ini$"
)


def is_backend_test(path: str) -> bool:
    if not path.startswith("backend/") or not path.endswith(".py"):
        return False
    name = path.rsplit("/", 1)[-1]
    return name.startswith("test_") or name.endswith("_test.py")


def test_discovery_checks(root: Path, paths: list[str]) -> list[dict]:
    """Flag tests that a default runner command may not discover, and runner changes."""
    checks: list[dict] = []
    if paths and all(p.endswith((".md", ".txt", ".rst")) for p in paths):
        checks.append(
            check(
                "test discovery",
                PASS,
                "documentation-only change: no code suites required",
            )
        )
        return checks
    outside_frontend = [
        p
        for p in paths
        if FRONTEND_TEST.match(p) and not DEFAULT_FRONTEND_TEST.match(p)
    ]
    if outside_frontend:
        checks.append(
            check(
                "test discovery (frontend)",
                WARN,
                f"{len(outside_frontend)} test file(s) outside the default Vitest discovery "
                f"(frontend/tests/**/*.test.{{ts,tsx}}): {', '.join(outside_frontend[:5])}. "
                "Confirm the project config or package script actually runs them.",
            )
        )
    backend_outside = [
        p for p in paths if is_backend_test(p) and not p.startswith("backend/tests/")
    ]
    if backend_outside:
        checks.append(
            check(
                "test discovery (backend)",
                WARN,
                f"{len(backend_outside)} backend test file(s) outside pytest testpaths ['tests']: "
                f"{', '.join(backend_outside[:5])}. Run them explicitly.",
            )
        )
    runner_changes = [
        p
        for p in paths
        if RUNNER_CONFIG.search(p)
        or p in ("frontend/package.json", "backend/pyproject.toml")
    ]
    if runner_changes:
        checks.append(
            check(
                "test runner config",
                WARN,
                f"{', '.join(runner_changes[:5])} changed: state which suites it discovers and run them explicitly; "
                "a default command may not cover feature-specific projects.",
            )
        )
    if any(p.startswith("frontend/") for p in paths):
        main_config = root / "frontend" / "vitest.config.ts"
        extra = [
            p
            for p in sorted((root / "frontend").glob("**/vitest.config.*"))
            if p.is_file() and p.resolve() != main_config.resolve()
        ]
        if extra:
            checks.append(
                check(
                    "test discovery (frontend)",
                    WARN,
                    "feature-specific Vitest configs present: "
                    + ", ".join(p.relative_to(root).as_posix() for p in extra[:5])
                    + "; ordinary `npm test` may omit them.",
                )
            )
        if not (root / "frontend" / "tests").is_dir():
            checks.append(
                check(
                    "test discovery (frontend)",
                    UNKNOWN,
                    "frontend/tests not present in this checkout; discovery unverified",
                )
            )
    if (
        any(p.startswith("backend/") for p in paths)
        and not (root / "backend" / "tests").is_dir()
    ):
        checks.append(
            check(
                "test discovery (backend)",
                UNKNOWN,
                "backend/tests not present in this checkout; discovery unverified",
            )
        )
    challenge = [
        p
        for p in paths
        if p.startswith(("backend/tests/eval/", "data/eval/"))
        or "challenge" in p.lower()
        or "resilience" in p.lower()
    ]
    if challenge:
        checks.append(
            check(
                "evaluation/challenge",
                PASS,
                f"{len(challenge)} evaluation/challenge path(s): not ordinary regressions; follow the W4 protocol and "
                "never treat them as release qualification.",
            )
        )
    return checks


def cmd_verify_plan(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("verify-plan", [check("repository", FAIL, str(exc))], args.json)
    if not git_executable():
        return emit(
            "verify-plan", [check("git", FAIL, "git not found on PATH")], args.json
        )
    base = args.base
    resolved = git_text(
        root, ["rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"]
    )
    if not resolved:
        return emit(
            "verify-plan",
            [check("base", FAIL, f"not a commit in this repository: {base}")],
            args.json,
        )
    checks.append(check("base", PASS, f"{base} -> {resolved[:12]}"))
    entries, error = changed_entries(root, resolved)
    if entries is None:
        return emit(
            "verify-plan",
            checks + [check("changed files", FAIL, error or "unknown error")],
            args.json,
        )
    paths = entry_paths(entries)
    if not paths:
        checks.append(
            check("changed files", PASS, "none (working tree matches the base)")
        )
        return emit("verify-plan", checks, args.json)
    checks.append(check("changed files", PASS, f"{len(paths)} changed since base"))
    for entry in entries:
        if entry.get("old_path"):
            checks.append(
                check(
                    "rename",
                    PASS,
                    f"{entry['old_path']} -> {entry['path']} (check both sides for ownership)",
                )
            )
    grouped: dict[str, list[str]] = {}
    for path in paths:
        for category in classify_path(path):
            grouped.setdefault(category, []).append(path)
    for path in grouped.get("forbidden", []):
        checks.append(
            check(
                "forbidden path",
                FAIL,
                f"{path} - private/credential material; stop and review custody",
            )
        )
    for category, files in grouped.items():
        if category == "forbidden":
            continue
        checks.append(
            check(
                f"area {category}",
                PASS,
                f"{len(files)} file(s): {', '.join(files[:6])}{' ...' if len(files) > 6 else ''}",
            )
        )
        for recommendation in CATEGORY_CHECKS.get(category, []):
            checks.append(check(f"  run ({category})", PASS, recommendation))
    checks.extend(test_discovery_checks(root, paths))
    return emit("verify-plan", checks, args.json)


# ---------------------------------------------------------------------------
# handoff-check
# ---------------------------------------------------------------------------
REQUIRED_HANDOFF_SECTIONS = (
    "status",
    "workstream",
    "branch",
    "worktree",
    "base commit",
    "head commit",
    "changed paths",
    "what changed",
    "verification",
    "resources",
    "not verified",
    "remaining work",
    "blockers",
    "owner decisions needed",
    "next agent instructions",
)

OPERATIONAL_STATES = (
    "PROPOSED",
    "APPROVED",
    "ASSIGNED",
    "ACTIVE",
    "BLOCKED",
    "IMPLEMENTED",
    "SELF_VERIFIED",
    "REVIEW_READY",
    "REVIEWED",
    "INTEGRATION_READY",
    "INTEGRATED",
    "RELEASE_VERIFIED",
    "PUBLISHED",
    "DEFERRED",
    "REJECTED",
    "SUPERSEDED",
    "ABANDONED",
    "STALE",
)

HANDOFF_BLOCK = re.compile(r"```handoff\s*\n(.*?)```", re.DOTALL)
SHA_PATTERN = re.compile(r"^[0-9a-f]{7,40}$")


def headings(text: str) -> list[str]:
    found = []
    for line in text.splitlines():
        match = re.match(r"^#{1,6}\s+(.*)$", line.strip())
        if match:
            title = match.group(1).lower()
            title = re.sub(r"[`*_]", "", title)
            found.append(title)
    return found


def validate_structured_handoff(text: str) -> list[dict]:
    """Validate the optional ```handoff JSON evidence block.

    Structure over natural language: claims are only checked where they are
    machine-readable. Absence of the block is a WARN, not a PASS.
    """
    match = HANDOFF_BLOCK.search(text)
    if not match:
        return [
            check(
                "structured evidence",
                WARN,
                "no ```handoff JSON block; only heading structure was validated",
            )
        ]
    try:
        data = json.loads(match.group(1))
    except ValueError as exc:
        return [check("structured evidence", FAIL, f"invalid JSON: {exc}")]
    if not isinstance(data, dict):
        return [
            check(
                "structured evidence",
                FAIL,
                "the ```handoff block must be a JSON object",
            )
        ]
    checks = [check("structured evidence", PASS, "parsed")]
    baseline = data.get("baseline")
    if not (isinstance(baseline, str) and SHA_PATTERN.match(baseline)):
        checks.append(
            check(
                "original baseline",
                FAIL,
                "missing or invalid 'baseline' (expected a commit SHA)",
            )
        )
    head = data.get("head")
    if not (
        isinstance(head, str) and (SHA_PATTERN.match(head) or head == "uncommitted")
    ):
        checks.append(
            check(
                "final checkpoint",
                FAIL,
                "missing or invalid 'head' (commit SHA or 'uncommitted')",
            )
        )
    verification = data.get("verification")
    if not isinstance(verification, list) or not verification:
        checks.append(
            check(
                "verification evidence", FAIL, "missing non-empty 'verification' list"
            )
        )
    else:
        for index, item in enumerate(verification):
            if not isinstance(item, dict) or not item.get("check"):
                checks.append(check(f"verification[{index}]", FAIL, "needs 'check'"))
                continue
            result = item.get("result")
            if result not in EVIDENCE_VOCABULARY:
                checks.append(
                    check(
                        f"verification[{index}]",
                        FAIL,
                        f"result {result!r} not in {', '.join(EVIDENCE_VOCABULARY)}",
                    )
                )
            if result == FAIL and not item.get("explanation"):
                checks.append(
                    check(
                        f"verification[{index}]",
                        FAIL,
                        "a FAIL result needs an 'explanation'",
                    )
                )
            if not item.get("evidence"):
                checks.append(
                    check(f"verification[{index}]", WARN, "no 'evidence' string")
                )
    if not isinstance(data.get("limitations"), list):
        checks.append(
            check("limitations", FAIL, "missing 'limitations' list (may be empty)")
        )
    rollback = data.get("rollback")
    if not (isinstance(rollback, str) and rollback.strip()):
        checks.append(check("rollback", FAIL, "missing 'rollback'"))
    readiness = str(data.get("readiness", "")).upper()
    if readiness and readiness not in OPERATIONAL_STATES:
        checks.append(
            check(
                "readiness classification",
                WARN,
                f"unrecognized readiness {readiness!r}",
            )
        )
    elif readiness in ("RELEASE_VERIFIED", "PUBLISHED") and not data.get(
        "release_evidence"
    ):
        checks.append(
            check(
                "readiness classification",
                FAIL,
                f"{readiness} requires 'release_evidence'; operational handoff readiness is not release acceptance",
            )
        )
    changed = data.get("changed_paths")
    owned = data.get("owned_paths")
    if isinstance(changed, list) and isinstance(owned, list) and owned:
        outside = [
            p for p in changed if not any(path_matches(str(p), str(o)) for o in owned)
        ]
        if outside:
            checks.append(
                check(
                    "owned-path violations",
                    FAIL,
                    f"{len(outside)} changed path(s) outside owned globs: {', '.join(map(str, outside[:6]))}",
                )
            )
        else:
            checks.append(
                check(
                    "owned-path violations",
                    PASS,
                    f"{len(changed)} changed path(s) inside ownership",
                )
            )
    else:
        checks.append(
            check(
                "owned-path violations",
                WARN,
                "cannot check: provide both 'changed_paths' and 'owned_paths'",
            )
        )
    review = data.get("independent_review")
    if review is None:
        checks.append(
            check("independent review", WARN, "no independent review claimed")
        )
    elif not isinstance(review, dict):
        checks.append(check("independent review", FAIL, "must be an object"))
    else:
        verdict = review.get("verdict")
        if verdict not in ("APPROVE", "APPROVE WITH FINDINGS", "REJECT"):
            checks.append(
                check("independent review", FAIL, f"invalid verdict {verdict!r}")
            )
        if not review.get("reviewer") or not review.get("evidence"):
            checks.append(
                check(
                    "independent review",
                    FAIL,
                    "a review verdict requires 'reviewer' and 'evidence'",
                )
            )
        elif verdict == "REJECT":
            checks.append(
                check("independent review", WARN, "reviewer rejected the change")
            )
        else:
            checks.append(
                check("independent review", PASS, f"{verdict} by {review['reviewer']}")
            )
    return checks


def cmd_handoff_check(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("handoff-check", [check("repository", FAIL, str(exc))], args.json)
    try:
        path = require_within(root, Path(args.file))
    except RepoError as exc:
        return emit("handoff-check", [check("path", FAIL, str(exc))], args.json)
    if not path.is_file():
        return emit(
            "handoff-check",
            [check("handoff", FAIL, f"not a file: {args.file}")],
            args.json,
        )
    try:
        text = read_text(path, max_bytes=200_000)
    except (OSError, ValueError) as exc:
        return emit("handoff-check", [check("handoff", FAIL, str(exc))], args.json)

    found = headings(text)
    checks.append(check("file", PASS, str(path.relative_to(root))))
    missing = [
        section
        for section in REQUIRED_HANDOFF_SECTIONS
        if not any(section in heading for heading in found)
    ]
    for section in REQUIRED_HANDOFF_SECTIONS:
        checks.append(
            check(
                section,
                FAIL if section in missing else PASS,
                "missing heading" if section in missing else "present",
            )
        )

    placeholder_lines = []
    for number, line in enumerate(text.splitlines(), start=1):
        if "```" in line:
            continue
        if re.search(r"<[A-Za-z][^>]{1,60}>", line) or re.search(
            r"\b(TBD|TODO|FIXME)\b", line
        ):
            placeholder_lines.append(number)
    if placeholder_lines:
        checks.append(
            check(
                "placeholders",
                WARN,
                f"unfilled template markers on lines: {placeholder_lines[:12]}",
            )
        )
    checks.extend(validate_structured_handoff(text))
    if len(text.splitlines()) < 15:
        checks.append(check("length", WARN, "suspiciously short for a handoff"))
    return emit("handoff-check", checks, args.json)


# ---------------------------------------------------------------------------
# docs-check
# ---------------------------------------------------------------------------
def default_doc_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for rel in ("AGENTS.md", "CONTRIBUTING.md"):
        target = root / rel
        if target.is_file():
            files.append(target)
    for directory in ("docs/engineering", "docs/w25"):
        base = root / directory
        if base.is_dir():
            files.extend(sorted(base.glob("**/*.md")))
    return files


def resolve_link(source: Path, target: str) -> str | None:
    if (
        target.startswith(("http://", "https://", "mailto:", "#", "data:"))
        or "<" in target
    ):
        return None
    cleaned = target.split("#", 1)[0].split("?", 1)[0]
    if not cleaned:
        return None
    from urllib.parse import unquote

    return unquote(cleaned)


def case_insensitive_match(path: Path) -> Path | None:
    if path.exists():
        return path
    parent = path.parent
    if not parent.is_dir():
        return None
    wanted = path.name.lower()
    for entry in parent.iterdir():
        if entry.name.lower() == wanted:
            return entry
    return None


def cmd_docs_check(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("docs-check", [check("repository", FAIL, str(exc))], args.json)
    files = default_doc_files(root)
    if args.paths:
        for raw in args.paths:
            try:
                target = require_within(root, Path(raw))
            except RepoError as exc:
                checks.append(check(f"path {raw}", FAIL, str(exc)))
                continue
            if target.is_file():
                files.append(target)
            elif target.is_dir():
                files.extend(sorted(target.glob("**/*.md")))
            else:
                checks.append(check(f"path {raw}", FAIL, "does not exist"))
    files = sorted(set(files))
    if not files:
        return emit(
            "docs-check", [check("documents", UNKNOWN, "no documents found")], args.json
        )
    checks.append(check("documents", PASS, f"{len(files)} file(s) scanned"))

    broken = 0
    case_mismatch = 0
    escaped = 0
    privacy = 0
    for source in files:
        try:
            text = read_text(source)
        except (OSError, ValueError) as exc:
            checks.append(check(str(source.relative_to(root)), FAIL, str(exc)))
            continue
        rel_source = source.relative_to(root).as_posix()
        for raw_target in MARKDOWN_LINK.findall(text):
            target = resolve_link(source, raw_target)
            if target is None:
                continue
            candidate = source.parent / target
            try:
                resolved = require_within(root, candidate)
            except RepoError:
                escaped += 1
                checks.append(
                    check(rel_source, FAIL, f"link escapes repository: {raw_target}")
                )
                continue
            if resolved.exists():
                continue
            alternative = case_insensitive_match(candidate)
            if alternative is not None:
                case_mismatch += 1
                checks.append(
                    check(
                        rel_source,
                        WARN,
                        f"case mismatch (breaks on Linux): {raw_target}",
                    )
                )
            else:
                broken += 1
                checks.append(check(rel_source, FAIL, f"broken link: {raw_target}"))
        for number, line in enumerate(text.splitlines(), start=1):
            for pattern, label in MACHINE_PATH_PATTERNS:
                if pattern.search(line):
                    privacy += 1
                    checks.append(
                        check(
                            rel_source,
                            FAIL,
                            f"line {number}: machine-specific {label}; keep local details out of tracked docs",
                        )
                    )
                    break
            for pattern, label in SECRET_PATTERNS:
                if pattern.search(line):
                    privacy += 1
                    checks.append(
                        check(
                            rel_source,
                            FAIL,
                            f"line {number}: {label} - possible secret",
                        )
                    )
                    break
    if not broken and not escaped:
        checks.append(check("links", PASS, "all relative links resolve"))
    if case_mismatch:
        checks.append(check("link casing", WARN, f"{case_mismatch} case mismatch(es)"))
    if not privacy:
        checks.append(
            check("privacy", PASS, "no machine-specific paths or secret patterns")
        )
    agents = root / "AGENTS.md"
    if agents.is_file():
        text = read_text(agents)
        lines = text.count("\n") + (0 if text.endswith("\n") else 1)
        checks.append(
            check("AGENTS.md budget", WARN if lines > 250 else PASS, f"{lines} lines")
        )
    return emit("docs-check", checks, args.json)


# ---------------------------------------------------------------------------
# readiness
# ---------------------------------------------------------------------------
def cmd_readiness(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("readiness", [check("repository", FAIL, str(exc))], args.json)
    if not git_executable():
        return emit(
            "readiness", [check("git", FAIL, "git not found on PATH")], args.json
        )

    branch = current_branch(root)
    if branch in (None, "HEAD"):
        checks.append(
            check(
                "branch",
                WARN,
                "detached checkout - valid for verification/review; do not commit here",
            )
        )
    elif branch in ("main", "master"):
        checks.append(
            check("branch", WARN, f"on shared branch {branch}; use a workstream branch")
        )
    else:
        checks.append(check("branch", PASS, branch))

    porcelain = git_text(root, ["status", "--porcelain"]) or ""
    dirty_paths = parse_porcelain_paths(porcelain)
    if porcelain:
        outside_dirty = [
            p
            for p in dirty_paths
            if args.owns and not any(path_matches(p, pattern) for pattern in args.owns)
        ]
        if outside_dirty:
            checks.append(
                check(
                    "working tree",
                    FAIL,
                    "dirty paths outside owned globs (another process?): "
                    + ", ".join(outside_dirty[:6]),
                )
            )
        else:
            checks.append(
                check(
                    "working tree",
                    WARN,
                    f"{len(porcelain.splitlines())} uncommitted entries",
                )
            )
    else:
        checks.append(check("working tree", PASS, "clean"))

    listing = parse_worktrees(git_text(root, ["worktree", "list", "--porcelain"]) or "")
    if listing and Path(listing[0]["path"]).resolve() == root.resolve():
        checks.append(check("checkout role", WARN, "shared root checkout"))
    else:
        checks.append(check("checkout role", PASS, "linked worktree"))

    if args.checkpoint and not args.baseline:
        checks.append(check("checkpoint", FAIL, "--checkpoint requires --baseline"))

    if args.baseline:
        resolved = git_text(
            root, ["rev-parse", "--verify", "--quiet", f"{args.baseline}^{{commit}}"]
        )
        head = git_text(root, ["rev-parse", "HEAD"])
        if not resolved:
            checks.append(check("baseline", FAIL, f"unknown commit: {args.baseline}"))
        else:
            checks.append(
                check("baseline", PASS, f"approved original baseline {resolved[:12]}")
            )
            ancestor = run_git(root, ["merge-base", "--is-ancestor", resolved, "HEAD"])
            is_ancestor = ancestor is not None and ancestor.returncode == 0
            if not is_ancestor:
                if branch in (None, "HEAD"):
                    checks.append(
                        check(
                            "lane",
                            WARN,
                            "detached checkout: baseline ancestry cannot be established; verify the commit manually and do not commit",
                        )
                    )
                else:
                    checks.append(
                        check(
                            "lane",
                            FAIL,
                            f"diverged ancestry: {resolved[:12]} is NOT an ancestor of HEAD; do not reset - escalate",
                        )
                    )
            elif head == resolved:
                checks.append(
                    check(
                        "lane", PASS, "fresh worktree at the approved original baseline"
                    )
                )
            else:
                ahead = (
                    git_text(root, ["rev-list", "--count", f"{resolved}..HEAD"]) or "?"
                )
                checks.append(
                    check(
                        "lane",
                        PASS,
                        f"legitimate continuation: {ahead} commit(s) ahead of baseline",
                    )
                )
            if is_ancestor and args.checkpoint:
                checkpoint = git_text(
                    root,
                    [
                        "rev-parse",
                        "--verify",
                        "--quiet",
                        f"{args.checkpoint}^{{commit}}",
                    ],
                )
                if not checkpoint:
                    checks.append(
                        check("checkpoint", FAIL, f"unknown commit: {args.checkpoint}")
                    )
                else:
                    cp = run_git(
                        root, ["merge-base", "--is-ancestor", checkpoint, "HEAD"]
                    )
                    cp_ok = cp is not None and cp.returncode == 0
                    checks.append(
                        check(
                            "checkpoint",
                            PASS if cp_ok else FAIL,
                            f"assigned continuation checkpoint {checkpoint[:12]} {'is' if cp_ok else 'is NOT'} an ancestor of HEAD",
                        )
                    )
            if is_ancestor and args.target:
                target = git_text(
                    root,
                    ["rev-parse", "--verify", "--quiet", f"{args.target}^{{commit}}"],
                )
                if not target:
                    checks.append(
                        check(
                            "integration target", FAIL, f"unknown commit: {args.target}"
                        )
                    )
                else:
                    head_in_target = run_git(
                        root, ["merge-base", "--is-ancestor", "HEAD", target]
                    )
                    target_in_head = run_git(
                        root, ["merge-base", "--is-ancestor", target, "HEAD"]
                    )
                    merge_base = git_text(root, ["merge-base", "HEAD", target])
                    if head_in_target is not None and head_in_target.returncode == 0:
                        checks.append(
                            check(
                                "integration target",
                                PASS,
                                "already contained in the target",
                            )
                        )
                    elif target_in_head is not None and target_in_head.returncode == 0:
                        checks.append(
                            check(
                                "integration target",
                                PASS,
                                "contains the target; fast-forward possible",
                            )
                        )
                    else:
                        checks.append(
                            check(
                                "integration target",
                                WARN,
                                f"diverged from target since {str(merge_base)[:12]}; merge/rebase decision needed",
                            )
                        )
            if is_ancestor and args.owns:
                committed = (
                    git_text(root, ["diff", "--name-only", f"{resolved}..HEAD"]) or ""
                )
                committed_paths = [p for p in committed.splitlines() if p]
                unexpected = [
                    p
                    for p in committed_paths
                    if not any(path_matches(p, pattern) for pattern in args.owns)
                ]
                if unexpected:
                    checks.append(
                        check(
                            "commits",
                            FAIL,
                            f"commits since baseline touch paths outside ownership: {', '.join(unexpected[:8])}",
                        )
                    )
                else:
                    checks.append(
                        check(
                            "commits",
                            PASS,
                            f"{len(committed_paths)} committed path(s) inside ownership",
                        )
                    )
                paths, error = changed_paths(root, resolved)
                if paths is None:
                    checks.append(check("ownership", UNKNOWN, error or "cannot diff"))
                else:
                    outside = [
                        p
                        for p in paths
                        if not any(path_matches(p, pattern) for pattern in args.owns)
                    ]
                    if outside:
                        checks.append(
                            check(
                                "ownership",
                                FAIL,
                                f"{len(outside)} changed path(s) outside owned globs: {', '.join(outside[:8])}",
                            )
                        )
                    else:
                        checks.append(
                            check(
                                "ownership",
                                PASS,
                                f"{len(paths)} changed path(s) all inside {len(args.owns)} owned glob(s)",
                            )
                        )
    else:
        checks.append(check("baseline", UNKNOWN, "not provided (--baseline <sha>)"))

    registry = root / "docs/engineering/registry/ownership-map.json"
    if registry.is_file():
        data, error = load_json_file(registry)
        if error or not isinstance(data, dict):
            checks.append(
                check("ownership registry", FAIL, error or "unexpected shape")
            )
        else:
            records = [r for r in data.get("records", []) if isinstance(r, dict)]
            findings, stats = ownership_findings(records)
            worst = (
                FAIL
                if stats["confirmed"]
                else (
                    WARN
                    if stats["potential"]
                    or stats["undetermined"]
                    or stats["undeclared"]
                    else PASS
                )
            )
            checks.append(
                check(
                    "ownership registry",
                    worst,
                    f"{len(records)} records: {stats['confirmed']} confirmed overlap(s), "
                    f"{stats['potential']} case-only, {stats['undetermined']} undetermined, "
                    f"{stats['undeclared']} with no declared paths",
                )
            )
    else:
        checks.append(check("ownership registry", UNKNOWN, "not present"))

    handoff = Path(args.handoff) if args.handoff else root / "docs/w25/HANDOFF.md"
    try:
        handoff = require_within(root, handoff)
    except RepoError as exc:
        checks.append(check("handoff", FAIL, str(exc)))
    else:
        if handoff.is_file():
            text = read_text(handoff)
            missing = [
                s
                for s in REQUIRED_HANDOFF_SECTIONS
                if not any(s in h for h in headings(text))
            ]
            checks.append(
                check(
                    "handoff",
                    FAIL if missing else PASS,
                    f"{handoff.name}: missing {missing}"
                    if missing
                    else f"{handoff.name} complete",
                )
            )
        else:
            checks.append(
                check(
                    "handoff",
                    WARN,
                    f"not written yet: {handoff.relative_to(root).as_posix()}",
                )
            )

    checks.append(
        check(
            "release readiness",
            WARN,
            "operational checks cannot establish release acceptance; classify each dimension explicitly",
        )
    )
    for dimension in (
        "product correctness",
        "safety qualification",
        "release acceptance",
        "publication authority",
        "submission completion",
    ):
        checks.append(
            check(
                dimension,
                UNKNOWN,
                "not established by this tool; see docs/engineering/templates/RELEASE_ACCEPTANCE.md",
            )
        )

    return emit("readiness", checks, args.json)


# ---------------------------------------------------------------------------
# resources
# ---------------------------------------------------------------------------
RESOURCE_KINDS = (
    "browser-session",
    "port",
    "server",
    "process",
    "database",
    "temp-dir",
    "cloud-job",
    "media-job",
    "build-cache",
)

DANGEROUS_RELEASE_PATTERNS = (
    (re.compile(r"--all\b"), "global '--all' cleanup"),
    (re.compile(r"\bkillall\b"), "killall"),
    (re.compile(r"taskkill.*(/IM|/im)"), "taskkill by image name"),
    (re.compile(r"\bpkill\s+-f\b"), "pkill -f"),
    (re.compile(r"Stop-Process\s+-Name"), "Stop-Process by process name"),
    (re.compile(r"git\s+worktree\s+remove\s+--force"), "forced worktree removal"),
    (re.compile(r"git\s+reset\s+--hard"), "hard reset"),
    (re.compile(r"git\s+clean\s+-[a-z]*f"), "git clean -f"),
    (re.compile(r"\bdrop\s+database\b", re.IGNORECASE), "dropping a database"),
    (re.compile(r"rm\s+-rf\s+[/~]"), "recursive delete from a shared root"),
)


def cmd_resources(args) -> int:
    checks: list[dict] = []
    try:
        root = resolve_root(args.root)
    except RepoError as exc:
        return emit("resources", [check("repository", FAIL, str(exc))], args.json)
    manifest = (
        Path(args.manifest)
        if args.manifest
        else root / "docs/engineering/records/resources.json"
    )
    try:
        manifest = require_within(root, manifest)
    except RepoError as exc:
        return emit("resources", [check("manifest path", FAIL, str(exc))], args.json)
    if not manifest.is_file():
        return emit(
            "resources",
            [
                check(
                    "manifest",
                    UNKNOWN,
                    f"no resource manifest at {manifest.relative_to(root).as_posix()} (optional until you hold local resources)",
                )
            ],
            args.json,
        )
    data, error = load_json_file(manifest)
    if error:
        return emit("resources", [check("manifest", FAIL, error)], args.json)
    if not isinstance(data, dict) or not isinstance(data.get("resources"), list):
        return emit(
            "resources",
            [check("manifest", FAIL, "expected an object with a 'resources' list")],
            args.json,
        )
    if not data.get("workstream"):
        checks.append(
            check("workstream", WARN, "manifest does not declare a workstream")
        )
    if not data.get("updated_at"):
        checks.append(check("updated_at", WARN, "manifest has no updated_at"))

    seen: set[tuple[str, str]] = set()
    ports: dict[str, str] = {}
    resources = data["resources"]
    for index, item in enumerate(resources):
        if not isinstance(item, dict):
            checks.append(check(f"resource[{index}]", FAIL, "must be an object"))
            continue
        kind = item.get("kind")
        rid = str(item.get("id", ""))
        owner = item.get("owner")
        release = item.get("release")
        label = f"{kind}:{rid}" if kind or rid else f"resource[{index}]"
        if kind not in RESOURCE_KINDS:
            checks.append(
                check(
                    label,
                    FAIL,
                    f"invalid kind {kind!r}; expected one of {', '.join(RESOURCE_KINDS)}",
                )
            )
            continue
        if not rid:
            checks.append(check(label, FAIL, "missing unique 'id'"))
            continue
        key = (kind, rid.lower())
        if key in seen:
            checks.append(check(label, FAIL, "duplicate resource id"))
        seen.add(key)
        if not owner:
            checks.append(check(label, FAIL, "missing 'owner'"))
        if not release:
            checks.append(check(label, FAIL, "missing precise 'release' command"))
        else:
            for pattern, danger in DANGEROUS_RELEASE_PATTERNS:
                if pattern.search(str(release)):
                    checks.append(
                        check(
                            label,
                            FAIL,
                            f"prohibited indiscriminate cleanup ({danger}) in release: {release}",
                        )
                    )
                    break
        if kind == "port":
            if not rid.isdigit() or not (1 <= int(rid) <= 65535):
                checks.append(
                    check(label, FAIL, "port must be an integer between 1 and 65535")
                )
            elif rid in ports:
                checks.append(check(label, FAIL, f"port also declared by {ports[rid]}"))
            else:
                ports[rid] = str(owner or "?")
        if kind == "process":
            pid = item.get("pid")
            if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
                checks.append(
                    check(
                        label, FAIL, "process resource needs a positive integer 'pid'"
                    )
                )
        if kind == "browser-session" and rid.lower() in ("default", "*", "all"):
            checks.append(
                check(
                    label,
                    FAIL,
                    "browser session needs a unique identifier, not a global alias",
                )
            )
        if kind in ("database", "temp-dir"):
            normalized = rid.replace("\\", "/")
            if ".." in normalized.split("/") or normalized in ("/", "~"):
                checks.append(check(label, FAIL, "unsafe shared path"))
        if kind in ("cloud-job", "media-job") and rid.strip() in ("*", "all"):
            checks.append(check(label, FAIL, "job id must be specific"))
    if not resources:
        checks.append(check("resources", WARN, "manifest declares no resources"))
    else:
        checks.append(
            check("resources", PASS, f"{len(resources)} declared resource(s)")
        )
    return emit("resources", checks, args.json)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tempo_ops.py", description="Read-only engineering operations for Tempo."
    )
    parser.add_argument("--version", action="version", version=f"tempo_ops {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    def shared(p: argparse.ArgumentParser) -> None:
        p.add_argument("--json", action="store_true", help="machine-readable output")
        p.add_argument(
            "--root", help="repository or worktree path (default: current directory)"
        )

    p = sub.add_parser("doctor", help="environment, checkout and instruction health")
    shared(p)
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("worktrees", help="read-only worktree inventory")
    shared(p)
    p.set_defaults(func=cmd_worktrees)

    p = sub.add_parser("conflicts", help="ownership overlap detection")
    shared(p)
    p.add_argument(
        "--registry",
        help="ownership map JSON (default: docs/engineering/registry/ownership-map.json)",
    )
    p.add_argument(
        "--stale-days",
        type=int,
        default=7,
        help="flag a registry older than this (default 7)",
    )
    p.set_defaults(func=cmd_conflicts)

    p = sub.add_parser("status", help="aggregate per-workstream records")
    shared(p)
    p.add_argument(
        "--records", help="records directory (default: docs/engineering/records)"
    )
    p.add_argument(
        "--stale-days",
        type=int,
        default=7,
        help="flag records older than this (default 7)",
    )
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("context", help="role-specific reading list")
    shared(p)
    p.add_argument(
        "--role",
        required=True,
        help="role name, e.g. backend, frontend, reviewer, integration",
    )
    p.set_defaults(func=cmd_context)

    p = sub.add_parser(
        "verify-plan", help="recommend checks for the files changed since a base commit"
    )
    shared(p)
    p.add_argument("--base", required=True, help="base commit SHA or ref")
    p.set_defaults(func=cmd_verify_plan)

    p = sub.add_parser("handoff-check", help="validate a handoff document")
    shared(p)
    p.add_argument("file", help="path to the handoff markdown file")
    p.set_defaults(func=cmd_handoff_check)

    p = sub.add_parser(
        "docs-check",
        help="validate links, privacy and context budget in engineering docs",
    )
    shared(p)
    p.add_argument("--paths", nargs="*", help="extra files or directories to scan")
    p.set_defaults(func=cmd_docs_check)

    p = sub.add_parser(
        "resources", help="validate an optional per-workstream resource manifest"
    )
    shared(p)
    p.add_argument(
        "--manifest",
        help="resource manifest JSON (default: docs/engineering/records/resources.json)",
    )
    p.set_defaults(func=cmd_resources)

    p = sub.add_parser(
        "readiness", help="aggregate handoff/integration readiness checks"
    )
    shared(p)
    p.add_argument("--baseline", help="approved original baseline commit")
    p.add_argument(
        "--checkpoint",
        help="assigned continuation / last accepted checkpoint (requires --baseline)",
    )
    p.add_argument("--target", help="proposed integration target commit (optional)")
    p.add_argument(
        "--owns", action="append", default=[], help="owned path glob (repeatable)"
    )
    p.add_argument(
        "--handoff", help="handoff file to validate (default: docs/w25/HANDOFF.md)"
    )
    p.set_defaults(func=cmd_readiness)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return EXIT_USAGE
    except RepoError as exc:
        print(f"FAIL  repository: {exc}", file=sys.stderr)
        return EXIT_FAIL


if __name__ == "__main__":
    raise SystemExit(main())
