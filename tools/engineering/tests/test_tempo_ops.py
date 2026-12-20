"""Tests for tools/engineering/tempo_ops.py.

Standard library only. Run from the repository root:

    python -m unittest discover -s tools/engineering/tests -v
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOL_DIR))

import tempo_ops  # noqa: E402


def run_cli(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = tempo_ops.main(list(args))
    return code, out.getvalue(), err.getvalue()


def read_json(output: str) -> dict:
    return json.loads(output)


def handoff_document(block: dict | None = None) -> str:
    lines = [
        "# Handoff: W25 - demo",
        "## Status",
        "PARTIAL - demo",
        "## Workstream",
        "W25",
        "## Branch",
        "`wp/w25-demo`",
        "## Worktree",
        "`.worktrees/w25-demo`",
        "## Base commit",
        "`05cc088`",
        "## Head commit",
        "`ab4df22`",
        "## Changed paths",
        "`docs/a.md`",
        "## What changed",
        "- demo",
        "## Verification",
        "| Check | Result |",
        "|---|---|",
        "| docs | PASS |",
        "## Resources",
        "- none held",
        "## Not verified",
        "- nothing",
        "## Remaining work",
        "1. none",
        "## Blockers",
        "- none",
        "## Owner decisions needed",
        "- none",
        "## Next agent instructions",
        "Continue.",
    ]
    if block is not None:
        lines += ["", "```handoff", json.dumps(block, indent=2), "```"]
    return "\n".join(lines) + "\n"


def valid_block(**overrides) -> dict:
    block = {
        "baseline": "05cc088facf6217af5ddd6283c1c1919dfdc3032",
        "head": "ab4df22",
        "readiness": "REVIEW_READY",
        "verification": [
            {"check": "tool tests", "result": "PASS", "evidence": "Ran 44 tests, OK"}
        ],
        "limitations": ["not independently reviewed"],
        "rollback": "git revert ab4df22",
        "changed_paths": ["docs/a.md"],
        "owned_paths": ["docs/**"],
    }
    block.update(overrides)
    return block


class PatternTests(unittest.TestCase):
    def test_overlap_same(self):
        self.assertTrue(
            tempo_ops.patterns_overlap(
                "backend/app/actions/**", "backend/app/actions/**"
            )
        )

    def test_overlap_parent_child(self):
        self.assertTrue(
            tempo_ops.patterns_overlap("backend/**", "backend/app/actions/**")
        )

    def test_overlap_respects_segment_boundary(self):
        self.assertFalse(tempo_ops.patterns_overlap("docs/w2/**", "docs/w25/**"))

    def test_overlap_wildcard_everything(self):
        self.assertTrue(tempo_ops.patterns_overlap("**", "frontend/**"))

    def test_overlap_unrelated(self):
        self.assertFalse(tempo_ops.patterns_overlap("frontend/**", "backend/**"))

    def test_path_matches_glob(self):
        self.assertTrue(
            tempo_ops.path_matches(
                "docs/engineering/WORKFLOW.md", "docs/engineering/**"
            )
        )

    def test_path_matches_directory(self):
        self.assertTrue(
            tempo_ops.path_matches("docs/engineering/sops/BUILD.md", "docs/engineering")
        )

    def test_path_matches_exact(self):
        self.assertTrue(tempo_ops.path_matches("AGENTS.md", "AGENTS.md"))
        self.assertFalse(tempo_ops.path_matches("docs/AGENTS.md", "AGENTS.md"))


class ClassifyTests(unittest.TestCase):
    def test_forbidden_heldout(self):
        self.assertEqual(
            tempo_ops.classify_path("data/eval/heldout/secret.json"), ["forbidden"]
        )

    def test_forbidden_env(self):
        self.assertEqual(tempo_ops.classify_path(".env"), ["forbidden"])
        self.assertEqual(tempo_ops.classify_path("backend/.env.local"), ["forbidden"])

    def test_contracts(self):
        self.assertIn(
            "contracts", tempo_ops.classify_path("contracts/schemas/deal.json")
        )

    def test_frontend(self):
        self.assertIn("frontend", tempo_ops.classify_path("frontend/src/App.tsx"))

    def test_policy_safety(self):
        categories = tempo_ops.classify_path("backend/app/actions/policy.py")
        self.assertIn("backend", categories)
        self.assertIn("policy-safety", categories)

    def test_docs(self):
        self.assertIn("docs", tempo_ops.classify_path("docs/README.md"))

    def test_tooling(self):
        self.assertIn(
            "tooling", tempo_ops.classify_path("tools/engineering/tempo_ops.py")
        )

    def test_other(self):
        self.assertEqual(tempo_ops.classify_path("mystery.xyz"), ["other"])


class PathSafetyTests(unittest.TestCase):
    def test_within_root(self):
        with tempfile.TemporaryDirectory(prefix="tempo ops ") as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            inside = root / "docs" / "a.md"
            inside.parent.mkdir()
            inside.write_text("x", encoding="utf-8")
            self.assertEqual(tempo_ops.require_within(root, inside), inside.resolve())

    def test_escape_rejected(self):
        with tempfile.TemporaryDirectory(prefix="tempo ops ") as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            outside = Path(tmp) / "outside.txt"
            outside.write_text("x", encoding="utf-8")
            with self.assertRaises(tempo_ops.RepoError):
                tempo_ops.require_within(root, outside)


class WorktreeParseTests(unittest.TestCase):
    def test_parse_porcelain(self):
        text = (
            "worktree C:/repo\n"
            "HEAD 1111111111111111111111111111111111111111\n"
            "branch refs/heads/main\n"
            "\n"
            "worktree C:/repo/.worktrees/w25\n"
            "HEAD 2222222222222222222222222222222222222222\n"
            "detached\n"
            "\n"
        )
        entries = tempo_ops.parse_worktrees(text)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0]["branch"], "main")
        self.assertTrue(entries[1]["detached"])
        self.assertEqual(entries[1]["head"][:4], "2222")


class NonGitCommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="tempo ops ")
        self.root = Path(self.tmp.name)
        (self.root / ".git").mkdir()  # marker only; no real repository needed
        (self.root / "docs" / "engineering").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    # docs-check ---------------------------------------------------------
    def test_docs_check_clean(self):
        self.write("AGENTS.md", "# Agents\n\nShort.\n")
        self.write("docs/engineering/a.md", "# A\n\nSee [B](b.md).\n")
        self.write("docs/engineering/b.md", "# B\n")
        code, out, _ = run_cli("docs-check", "--root", str(self.root))
        self.assertEqual(code, 0, out)
        self.assertIn("all relative links resolve", out)

    def test_docs_check_broken_link_fails(self):
        self.write("docs/engineering/a.md", "# A\n\nSee [missing](nope.md).\n")
        code, out, _ = run_cli("docs-check", "--root", str(self.root), "--json")
        self.assertEqual(code, 1)
        payload = read_json(out)
        self.assertEqual(payload["status"], "FAIL")
        self.assertTrue(any("broken link" in c["detail"] for c in payload["checks"]))

    def test_docs_check_privacy_fails(self):
        self.write("docs/engineering/a.md", "# A\n\nPath: C:\\Users\\someone\\repo\n")
        code, out, _ = run_cli("docs-check", "--root", str(self.root), "--json")
        self.assertEqual(code, 1)
        payload = read_json(out)
        self.assertTrue(
            any("machine-specific" in c["detail"] for c in payload["checks"])
        )

    def test_docs_check_secret_fails(self):
        self.write("docs/engineering/a.md", "# A\n\ntoken = 'ghp_" + "a" * 24 + "'\n")
        code, out, _ = run_cli("docs-check", "--root", str(self.root), "--json")
        self.assertEqual(code, 1)
        payload = read_json(out)
        self.assertTrue(any("possible" in c["detail"] for c in payload["checks"]))

    # handoff-check ------------------------------------------------------
    def valid_handoff(self) -> str:
        return "\n".join(
            [
                "# Handoff: W25 - demo",
                "## Status",
                "COMPLETE - done",
                "## Workstream",
                "W25",
                "## Branch",
                "`wp/w25-demo`",
                "## Worktree",
                "`.worktrees/w25-demo`",
                "## Base commit",
                "`05cc088`",
                "## Head commit",
                "`05cc088`",
                "## Changed paths",
                "`docs/engineering/a.md`",
                "## What changed",
                "- demo",
                "## Verification",
                "| Check | Result |",
                "|---|---|",
                "| docs | PASS |",
                "## Resources",
                "- none held",
                "## Not verified",
                "- nothing",
                "## Remaining work",
                "1. none",
                "## Blockers",
                "- none",
                "## Owner decisions needed",
                "- none",
                "## Next agent instructions",
                "Read this, run that.",
                "",
            ]
        )

    def test_handoff_complete(self):
        path = self.write("handoff.md", self.valid_handoff())
        code, out, _ = run_cli("handoff-check", str(path), "--root", str(self.root))
        self.assertEqual(code, 0, out)

    def test_handoff_missing_section_fails(self):
        text = self.valid_handoff().replace("## Blockers", "## Something else")
        path = self.write("handoff.md", text)
        code, out, _ = run_cli(
            "handoff-check", str(path), "--root", str(self.root), "--json"
        )
        self.assertEqual(code, 1)
        payload = read_json(out)
        self.assertTrue(
            any(
                c["check"] == "blockers" and c["status"] == "FAIL"
                for c in payload["checks"]
            )
        )

    def test_handoff_placeholders_warn(self):
        text = self.valid_handoff().replace("`05cc088`", "`<sha>`")
        path = self.write("handoff.md", text)
        code, out, _ = run_cli(
            "handoff-check", str(path), "--root", str(self.root), "--json"
        )
        self.assertEqual(code, 0)
        payload = read_json(out)
        self.assertEqual(payload["status"], "WARN")

    def test_handoff_outside_root_fails(self):
        with tempfile.TemporaryDirectory(prefix="tempo ops other ") as other:
            outside = Path(other) / "handoff.md"
            outside.write_text(self.valid_handoff(), encoding="utf-8")
            code, out, _ = run_cli(
                "handoff-check", str(outside), "--root", str(self.root), "--json"
            )
            self.assertEqual(code, 1)
            self.assertEqual(read_json(out)["status"], "FAIL")

    # status -------------------------------------------------------------
    def test_status_valid_and_stale(self):
        records = self.root / "records"
        records.mkdir()
        (records / "w1.json").write_text(
            json.dumps(
                {
                    "id": "W1",
                    "state": "ACTIVE",
                    "updated_at": "2026-12-19T10:00:00-05:00",
                }
            ),
            encoding="utf-8",
        )
        (records / "w2.json").write_text(
            json.dumps(
                {
                    "id": "W2",
                    "state": "ACTIVE",
                    "updated_at": "2020-01-01T00:00:00+00:00",
                }
            ),
            encoding="utf-8",
        )
        code, out, _ = run_cli(
            "status", "--root", str(self.root), "--records", str(records), "--json"
        )
        self.assertEqual(code, 0)
        payload = read_json(out)
        self.assertEqual(payload["status"], "WARN")
        self.assertTrue(any("stale" in c["detail"] for c in payload["checks"]))

    def test_status_invalid_json_fails(self):
        records = self.root / "records"
        records.mkdir()
        (records / "bad.json").write_text("{not json", encoding="utf-8")
        code, out, _ = run_cli(
            "status", "--root", str(self.root), "--records", str(records), "--json"
        )
        self.assertEqual(code, 1)

    def test_status_missing_directory_unknown(self):
        code, out, _ = run_cli("status", "--root", str(self.root), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(read_json(out)["status"], "UNKNOWN")

    # context ------------------------------------------------------------
    def test_context_known_role_json(self):
        code, out, _ = run_cli(
            "context", "--role", "reviewer", "--root", str(self.root), "--json"
        )
        self.assertEqual(code, 0)
        payload = read_json(out)
        self.assertEqual(payload["command"], "context")
        self.assertEqual(payload["checks"][0]["detail"], "reviewer")

    def test_context_unknown_role_fails(self):
        code, out, _ = run_cli(
            "context", "--role", "wizard", "--root", str(self.root), "--json"
        )
        self.assertEqual(code, 1)
        self.assertEqual(read_json(out)["status"], "FAIL")

    # conflicts ----------------------------------------------------------
    def test_conflicts_detects_overlap(self):
        registry = self.write(
            "registry.json",
            json.dumps(
                {
                    "records": [
                        {
                            "id": "A",
                            "status": "active",
                            "owns": ["backend/app/actions/**"],
                        },
                        {
                            "id": "B",
                            "status": "active",
                            "owns": ["backend/app/actions/policy.py"],
                        },
                        {
                            "id": "C",
                            "status": "inactive",
                            "owns": ["backend/app/actions/**"],
                        },
                    ]
                }
            ),
        )
        code, out, _ = run_cli(
            "conflicts", "--root", str(self.root), "--registry", str(registry), "--json"
        )
        self.assertEqual(code, 1)
        payload = read_json(out)
        self.assertTrue(
            any(c["check"].startswith("overlap A / B") for c in payload["checks"])
        )
        self.assertFalse(any("A / C" in c["check"] for c in payload["checks"]))

    def test_conflicts_clean(self):
        registry = self.write(
            "registry.json",
            json.dumps(
                {
                    "records": [
                        {"id": "A", "status": "active", "owns": ["docs/w2/**"]},
                        {"id": "B", "status": "active", "owns": ["docs/w25/**"]},
                    ]
                }
            ),
        )
        code, out, _ = run_cli(
            "conflicts", "--root", str(self.root), "--registry", str(registry)
        )
        self.assertEqual(code, 0, out)

    def test_conflicts_malformed_registry_fails(self):
        registry = self.write("registry.json", json.dumps({"records": "nope"}))
        code, out, _ = run_cli(
            "conflicts", "--root", str(self.root), "--registry", str(registry), "--json"
        )
        self.assertEqual(code, 1)

    # doctor -------------------------------------------------------------
    def test_doctor_in_marker_repo_reports_missing_agents(self):
        code, out, _ = run_cli("doctor", "--root", str(self.root))
        self.assertEqual(code, 1, out)
        self.assertIn("AGENTS.md", out)

    def test_doctor_outside_repo_fails(self):
        with tempfile.TemporaryDirectory(prefix="tempo ops bare ") as bare:
            code, out, _ = run_cli("doctor", "--root", bare, "--json")
            self.assertEqual(code, 1)
            self.assertEqual(read_json(out)["status"], "FAIL")

    # ---- phase 2: resources ------------------------------------------------
    def resource_manifest(self, resources: list[dict]) -> Path:
        return self.write(
            "resources.json",
            json.dumps(
                {
                    "schema_version": 1,
                    "workstream": "W25",
                    "updated_at": "2026-12-19T20:00:00-05:00",
                    "resources": resources,
                }
            ),
        )

    def test_resources_valid(self):
        manifest = self.resource_manifest(
            [
                {
                    "kind": "browser-session",
                    "id": "w25-browser-01",
                    "owner": "W25",
                    "release": "agent-browser close --session w25-browser-01",
                },
                {
                    "kind": "port",
                    "id": "5174",
                    "owner": "W25",
                    "release": "Stop-Process -Id 4242",
                },
                {
                    "kind": "process",
                    "id": "vite-5174",
                    "pid": 4242,
                    "owner": "W25",
                    "release": "Stop-Process -Id 4242",
                },
                {
                    "kind": "temp-dir",
                    "id": "tempo-w25-abc",
                    "owner": "W25",
                    "release": "Remove-Item -Recurse tempo-w25-abc",
                },
            ],
        )
        code, out, _ = run_cli(
            "resources", "--root", str(self.root), "--manifest", str(manifest)
        )
        self.assertEqual(code, 0, out)

    def test_resources_duplicate_port_fails(self):
        manifest = self.resource_manifest(
            [
                {
                    "kind": "port",
                    "id": "5174",
                    "owner": "A",
                    "release": "Stop-Process -Id 1",
                },
                {
                    "kind": "port",
                    "id": "5174",
                    "owner": "B",
                    "release": "Stop-Process -Id 2",
                },
            ]
        )
        code, out, _ = run_cli(
            "resources", "--root", str(self.root), "--manifest", str(manifest), "--json"
        )
        self.assertEqual(code, 1)
        self.assertTrue(
            any("also declared" in c["detail"] for c in read_json(out)["checks"])
        )

    def test_resources_global_cleanup_fails(self):
        manifest = self.resource_manifest(
            [
                {
                    "kind": "browser-session",
                    "id": "default",
                    "owner": "W19",
                    "release": "agent-browser close --all",
                }
            ]
        )
        code, out, _ = run_cli(
            "resources", "--root", str(self.root), "--manifest", str(manifest), "--json"
        )
        self.assertEqual(code, 1)
        details = " ".join(c["detail"] for c in read_json(out)["checks"])
        self.assertIn("prohibited indiscriminate cleanup", details)
        self.assertIn("unique identifier", details)

    def test_resources_missing_owner_fails(self):
        manifest = self.resource_manifest(
            [{"kind": "port", "id": "5175", "release": "Stop-Process -Id 1"}]
        )
        code, out, _ = run_cli(
            "resources", "--root", str(self.root), "--manifest", str(manifest), "--json"
        )
        self.assertEqual(code, 1)
        self.assertTrue(
            any("missing 'owner'" in c["detail"] for c in read_json(out)["checks"])
        )

    # ---- phase 2: readiness classification ----------------------------------
    def test_readiness_never_claims_release_pass(self):
        code, out, _ = run_cli("readiness", "--root", str(self.root), "--json")
        self.assertEqual(code, 0, out)
        payload = read_json(out)
        self.assertNotEqual(payload["status"], "PASS")
        self.assertTrue(
            any(
                c["check"] == "release readiness" and c["status"] == "WARN"
                for c in payload["checks"]
            )
        )
        self.assertTrue(any(c["status"] == "UNKNOWN" for c in payload["checks"]))

    # ---- phase 2: conflict semantics ----------------------------------------
    def write_registry(self, records: list[dict]) -> Path:
        return self.write(
            "registry.json",
            json.dumps({"updated_at": "2026-12-19T20:00:00-05:00", "records": records}),
        )

    def test_conflicts_case_only_warns(self):
        registry = self.write_registry(
            [
                {"id": "A", "status": "active", "owns": ["Docs/Engineering/**"]},
                {"id": "B", "status": "active", "owns": ["docs/engineering/**"]},
            ]
        )
        code, out, _ = run_cli(
            "conflicts", "--root", str(self.root), "--registry", str(registry), "--json"
        )
        self.assertEqual(code, 0, out)
        payload = read_json(out)
        self.assertEqual(payload["status"], "WARN")
        self.assertTrue(any("case-only" in c["detail"] for c in payload["checks"]))

    def test_conflicts_invalid_pattern_fails(self):
        registry = self.write_registry(
            [{"id": "A", "status": "active", "owns": ["../outside/**"]}]
        )
        code, out, _ = run_cli(
            "conflicts", "--root", str(self.root), "--registry", str(registry), "--json"
        )
        self.assertEqual(code, 1)
        self.assertTrue(
            any("path traversal" in c["detail"] for c in read_json(out)["checks"])
        )

    def test_conflicts_empty_ownership_is_not_clean(self):
        registry = self.write_registry([{"id": "A", "status": "active", "owns": []}])
        code, out, _ = run_cli(
            "conflicts", "--root", str(self.root), "--registry", str(registry), "--json"
        )
        self.assertEqual(code, 0, out)
        payload = read_json(out)
        self.assertEqual(payload["status"], "WARN")
        self.assertTrue(any("no owned paths" in c["detail"] for c in payload["checks"]))

    def test_conflicts_exclusion_overlap_warns(self):
        registry = self.write_registry(
            [
                {
                    "id": "A",
                    "status": "active",
                    "owns": ["docs/a/**"],
                    "excludes": ["backend/**"],
                },
                {"id": "B", "status": "active", "owns": ["backend/app/**"]},
            ]
        )
        code, out, _ = run_cli(
            "conflicts", "--root", str(self.root), "--registry", str(registry), "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(
            any("excludes" in c["detail"] for c in read_json(out)["checks"])
        )

    def test_conflicts_stale_registry_warns(self):
        registry = self.write(
            "registry.json",
            json.dumps({"updated_at": "2020-01-01T00:00:00+00:00", "records": []}),
        )
        code, out, _ = run_cli(
            "conflicts", "--root", str(self.root), "--registry", str(registry), "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(any("stale" in c["detail"] for c in read_json(out)["checks"]))

    # ---- phase 2: structured handoff evidence ------------------------------
    def assert_handoff_failure(self, block: dict, needle: str) -> None:
        path = self.write("handoff.md", handoff_document(block))
        code, out, _ = run_cli(
            "handoff-check", str(path), "--root", str(self.root), "--json"
        )
        self.assertEqual(code, 1, out)
        payload = read_json(out)
        self.assertTrue(
            any(
                needle in c["check"] and c["status"] == "FAIL"
                for c in payload["checks"]
            ),
            payload["checks"],
        )

    def test_handoff_structured_valid(self):
        path = self.write("handoff.md", handoff_document(valid_block()))
        code, out, _ = run_cli(
            "handoff-check", str(path), "--root", str(self.root), "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(
            any(
                c["check"] == "structured evidence" and c["status"] == "PASS"
                for c in read_json(out)["checks"]
            )
        )

    def test_handoff_missing_baseline_fails(self):
        block = valid_block()
        block.pop("baseline")
        self.assert_handoff_failure(block, "original baseline")

    def test_handoff_invalid_checkpoint_fails(self):
        self.assert_handoff_failure(valid_block(head="branch-tip"), "final checkpoint")

    def test_handoff_missing_verification_fails(self):
        self.assert_handoff_failure(
            valid_block(verification=[]), "verification evidence"
        )

    def test_handoff_missing_limitations_fails(self):
        block = valid_block()
        block.pop("limitations")
        self.assert_handoff_failure(block, "limitations")

    def test_handoff_unexplained_failure_fails(self):
        self.assert_handoff_failure(
            valid_block(
                verification=[{"check": "x", "result": "FAIL", "evidence": "log"}]
            ),
            "verification[0]",
        )

    def test_handoff_missing_rollback_fails(self):
        block = valid_block()
        block.pop("rollback")
        self.assert_handoff_failure(block, "rollback")

    def test_handoff_owned_path_violation_fails(self):
        self.assert_handoff_failure(
            valid_block(changed_paths=["backend/x.py"]), "owned-path"
        )

    def test_handoff_release_claim_without_evidence_fails(self):
        self.assert_handoff_failure(
            valid_block(readiness="RELEASE_VERIFIED"), "readiness classification"
        )

    def test_handoff_review_claim_without_evidence_fails(self):
        self.assert_handoff_failure(
            valid_block(independent_review={"verdict": "APPROVE"}), "independent review"
        )

    # ---- phase 2: pure parsers ---------------------------------------------
    def test_parse_name_status_rename(self):
        entries = tempo_ops.parse_name_status_z("R100\0old.md\0new.md\0M\0x.md\0")
        self.assertEqual(
            entries[0], {"status": "R100", "old_path": "old.md", "path": "new.md"}
        )
        self.assertEqual(entries[1], {"status": "M", "path": "x.md"})

    def test_entry_paths_include_rename_both_sides(self):
        entries = [
            {"status": "R100", "old_path": "old.md", "path": "new.md"},
            {"status": "?", "path": "untracked.md"},
        ]
        self.assertEqual(
            tempo_ops.entry_paths(entries), ["new.md", "old.md", "untracked.md"]
        )

    def test_parse_porcelain_paths(self):
        text = " M docs/a.md\n?? new.md\nR  old.md -> renamed.md\n"
        paths = tempo_ops.parse_porcelain_paths(text)
        for expected in ("docs/a.md", "new.md", "old.md", "renamed.md"):
            self.assertIn(expected, paths)

    def test_validate_pattern(self):
        self.assertIsNone(tempo_ops.validate_pattern("docs/**"))
        self.assertIsNotNone(tempo_ops.validate_pattern("/abs"))
        self.assertIsNotNone(tempo_ops.validate_pattern("C:/abs"))
        self.assertIsNotNone(tempo_ops.validate_pattern("a/../b"))

    def test_multiple_wildcard_segments_conservative(self):
        self.assertIs(
            tempo_ops.patterns_overlap_state("docs/*/a.md", "docs/w25/a.md"), True
        )


@unittest.skipUnless(shutil.which("git"), "git is required for these tests")
class GitBackedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="tempo ops git ")
        self.root = Path(self.tmp.name)

        def git(*args: str) -> str:
            proc = subprocess.run(
                ["git", *args],
                cwd=self.root,
                capture_output=True,
                text=True,
                check=True,
            )
            return proc.stdout.strip()

        self.git = git
        git("init", "-q")
        git("config", "user.email", "test@example.invalid")
        git("config", "user.name", "Tempo Test")
        (self.root / "docs").mkdir()
        (self.root / "docs" / "a.md").write_text("# A\n", encoding="utf-8")
        (self.root / "AGENTS.md").write_text("# Agents\n\nShort.\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-q", "-m", "init")
        self.base = git("rev-parse", "HEAD")

    def tearDown(self):
        self.tmp.cleanup()

    def test_verify_plan_invalid_base_fails(self):
        code, out, _ = run_cli(
            "verify-plan", "--root", str(self.root), "--base", "deadbeef", "--json"
        )
        self.assertEqual(code, 1)
        self.assertEqual(read_json(out)["status"], "FAIL")

    def test_verify_plan_classifies_changes(self):
        frontend = self.root / "frontend" / "src"
        frontend.mkdir(parents=True)
        (frontend / "App.tsx").write_text("export {};\n", encoding="utf-8")
        (self.root / "docs" / "a.md").write_text("# A changed\n", encoding="utf-8")
        code, out, _ = run_cli(
            "verify-plan", "--root", str(self.root), "--base", self.base, "--json"
        )
        self.assertEqual(code, 0, out)
        payload = read_json(out)
        areas = [
            c["check"] for c in payload["checks"] if c["check"].startswith("area ")
        ]
        self.assertTrue(any("frontend" in a for a in areas))
        self.assertTrue(any("docs" in a for a in areas))

    def test_verify_plan_flags_forbidden_path(self):
        forbidden = self.root / "data" / "eval" / "heldout"
        forbidden.mkdir(parents=True)
        (forbidden / "secret.json").write_text("{}\n", encoding="utf-8")
        code, out, _ = run_cli(
            "verify-plan", "--root", str(self.root), "--base", self.base, "--json"
        )
        self.assertEqual(code, 1)
        payload = read_json(out)
        self.assertTrue(any(c["check"] == "forbidden path" for c in payload["checks"]))

    def test_readiness_ownership_pass(self):
        (self.root / "docs" / "a.md").write_text("# A2\n", encoding="utf-8")
        code, out, _ = run_cli(
            "readiness",
            "--root",
            str(self.root),
            "--baseline",
            self.base,
            "--owns",
            "docs/**",
            "--json",
        )
        self.assertEqual(code, 0, out)
        payload = read_json(out)
        ownership = [c for c in payload["checks"] if c["check"] == "ownership"][0]
        self.assertEqual(ownership["status"], "PASS")

    def test_readiness_ownership_fail(self):
        (self.root / "outside.txt").write_text("x\n", encoding="utf-8")
        code, out, _ = run_cli(
            "readiness",
            "--root",
            str(self.root),
            "--baseline",
            self.base,
            "--owns",
            "docs/**",
            "--json",
        )
        self.assertEqual(code, 1)
        payload = read_json(out)
        ownership = [c for c in payload["checks"] if c["check"] == "ownership"][0]
        self.assertEqual(ownership["status"], "FAIL")

    def test_readiness_bad_baseline(self):
        code, out, _ = run_cli(
            "readiness", "--root", str(self.root), "--baseline", "deadbeef", "--json"
        )
        self.assertEqual(code, 1)

    def test_worktrees_lists_current(self):
        code, out, _ = run_cli("worktrees", "--root", str(self.root), "--json")
        self.assertEqual(code, 0, out)
        payload = read_json(out)
        self.assertTrue(any("current" in c["detail"] for c in payload["checks"]))

    # ---- phase 2: baseline and continuation semantics -----------------------
    def check_named(self, payload: dict, name: str) -> dict:
        matches = [c for c in payload["checks"] if c["check"] == name]
        self.assertTrue(matches, f"missing check {name}: {payload['checks']}")
        return matches[0]

    def test_readiness_fresh_worktree(self):
        code, out, _ = run_cli(
            "readiness", "--root", str(self.root), "--baseline", self.base, "--json"
        )
        payload = read_json(out)
        lane = self.check_named(payload, "lane")
        self.assertEqual(lane["status"], "PASS")
        self.assertIn("fresh worktree", lane["detail"])

    def test_readiness_legitimate_continuation(self):
        (self.root / "docs" / "b.md").write_text("b\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "docs: add b")
        code, out, _ = run_cli(
            "readiness",
            "--root",
            str(self.root),
            "--baseline",
            self.base,
            "--checkpoint",
            self.base,
            "--owns",
            "docs/**",
            "--json",
        )
        self.assertEqual(code, 0, out)
        payload = read_json(out)
        self.assertIn("continuation", self.check_named(payload, "lane")["detail"])
        self.assertEqual(self.check_named(payload, "checkpoint")["status"], "PASS")
        self.assertEqual(self.check_named(payload, "commits")["status"], "PASS")

    def test_readiness_unexpected_commits_fail(self):
        (self.root / "outside.txt").write_text("x\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "outside")
        code, out, _ = run_cli(
            "readiness",
            "--root",
            str(self.root),
            "--baseline",
            self.base,
            "--owns",
            "docs/**",
            "--json",
        )
        self.assertEqual(code, 1, out)
        self.assertEqual(self.check_named(read_json(out), "commits")["status"], "FAIL")

    def test_readiness_diverged_ancestry_fails(self):
        self.git("checkout", "-q", "--orphan", "diverged")
        self.git("commit", "-q", "--allow-empty", "-m", "orphan")
        code, out, _ = run_cli(
            "readiness", "--root", str(self.root), "--baseline", self.base, "--json"
        )
        self.assertEqual(code, 1, out)
        self.assertEqual(self.check_named(read_json(out), "lane")["status"], "FAIL")

    def test_readiness_dirty_from_other_process_fails(self):
        (self.root / "outside.txt").write_text("x\n", encoding="utf-8")
        code, out, _ = run_cli(
            "readiness",
            "--root",
            str(self.root),
            "--baseline",
            self.base,
            "--owns",
            "docs/**",
            "--json",
        )
        self.assertEqual(code, 1, out)
        self.assertEqual(
            self.check_named(read_json(out), "working tree")["status"], "FAIL"
        )

    def test_readiness_missing_baseline_fails(self):
        code, out, _ = run_cli(
            "readiness", "--root", str(self.root), "--baseline", "deadbeef", "--json"
        )
        self.assertEqual(code, 1, out)
        self.assertEqual(self.check_named(read_json(out), "baseline")["status"], "FAIL")

    def test_readiness_detached_checkout(self):
        self.git("checkout", "-q", "--detach")
        code, out, _ = run_cli(
            "readiness", "--root", str(self.root), "--baseline", self.base, "--json"
        )
        self.assertEqual(code, 0, out)
        payload = read_json(out)
        self.assertEqual(self.check_named(payload, "branch")["status"], "WARN")
        self.assertIn("detached", self.check_named(payload, "branch")["detail"])

    def test_readiness_target_relation(self):
        code, out, _ = run_cli(
            "readiness",
            "--root",
            str(self.root),
            "--baseline",
            self.base,
            "--target",
            self.base,
            "--json",
        )
        self.assertEqual(code, 0, out)
        self.assertEqual(
            self.check_named(read_json(out), "integration target")["status"], "PASS"
        )

    # ---- phase 2: verification routing --------------------------------------
    def test_verify_plan_flags_test_outside_discovery(self):
        (self.root / "frontend" / "src").mkdir(parents=True)
        (self.root / "frontend" / "src" / "feature.test.ts").write_text(
            "// test\n", encoding="utf-8"
        )
        code, out, _ = run_cli(
            "verify-plan", "--root", str(self.root), "--base", self.base, "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(
            any(
                c["check"] == "test discovery (frontend)" and c["status"] == "WARN"
                for c in read_json(out)["checks"]
            )
        )

    def test_verify_plan_flags_runner_config(self):
        (self.root / "frontend").mkdir(exist_ok=True)
        (self.root / "frontend" / "vitest.config.ts").write_text(
            "export default {}\n", encoding="utf-8"
        )
        code, out, _ = run_cli(
            "verify-plan", "--root", str(self.root), "--base", self.base, "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(
            any(c["check"] == "test runner config" for c in read_json(out)["checks"])
        )

    def test_verify_plan_docs_only(self):
        (self.root / "docs" / "a.md").write_text("# changed\n", encoding="utf-8")
        code, out, _ = run_cli(
            "verify-plan", "--root", str(self.root), "--base", self.base, "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(
            any(
                c["check"] == "test discovery" and "documentation-only" in c["detail"]
                for c in read_json(out)["checks"]
            )
        )

    def test_verify_plan_flags_feature_config(self):
        (self.root / "frontend" / "src").mkdir(parents=True, exist_ok=True)
        (self.root / "frontend" / "src" / "vitest.config.ts").write_text(
            "x\n", encoding="utf-8"
        )
        (self.root / "frontend" / "src" / "foo.test.ts").write_text(
            "x\n", encoding="utf-8"
        )
        code, out, _ = run_cli(
            "verify-plan", "--root", str(self.root), "--base", self.base, "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(
            any("feature-specific" in c["detail"] for c in read_json(out)["checks"])
        )

    def test_verify_plan_flags_backend_test_outside(self):
        (self.root / "backend" / "feature").mkdir(parents=True)
        (self.root / "backend" / "feature" / "test_x.py").write_text(
            "x\n", encoding="utf-8"
        )
        code, out, _ = run_cli(
            "verify-plan", "--root", str(self.root), "--base", self.base, "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(
            any(
                c["check"] == "test discovery (backend)" and c["status"] == "WARN"
                for c in read_json(out)["checks"]
            )
        )


if __name__ == "__main__":
    unittest.main()
