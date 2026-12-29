"""Unit tests for repo-ready."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from repo_ready import checks, cli


def _populate_full_repo(root: Path) -> None:
    (root / "README.md").write_text("# Sample Project\n\n" + "Detailed docs. " * 20, encoding="utf-8")
    (root / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    (root / "CONTRIBUTING.md").write_text("# Contributing\n", encoding="utf-8")
    (root / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
    (root / "CODE_OF_CONDUCT.md").write_text("# Code of Conduct\n", encoding="utf-8")
    (root / "SECURITY.md").write_text("# Security\n", encoding="utf-8")
    (root / ".gitignore").write_text(".env\n__pycache__/\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_sample.py").write_text("", encoding="utf-8")
    issue_tpl = root / ".github" / "ISSUE_TEMPLATE"
    issue_tpl.mkdir(parents=True)
    (issue_tpl / "bug.md").write_text("Bug report\n", encoding="utf-8")
    (root / ".github" / "PULL_REQUEST_TEMPLATE.md").write_text("PR template\n", encoding="utf-8")
    wf = root / ".github" / "workflows"
    wf.mkdir(parents=True)
    (wf / "ci.yml").write_text("name: CI\n", encoding="utf-8")


class AuditTests(unittest.TestCase):
    def test_empty_repo_scores_only_security_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = checks.audit(tmp)
            self.assertEqual(report.score, 20)
            self.assertEqual(report.max_score, 100)
            self.assertEqual(report.grade, "F")

    def test_full_repo_scores_100(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _populate_full_repo(Path(tmp))
            report = checks.audit(tmp)
            self.assertEqual(report.score, 100)
            self.assertEqual(report.grade, "A+")
            self.assertTrue(all(r.passed for r in report.results))

    def test_short_readme_gets_partial_credit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "README.md").write_text("# Short\n", encoding="utf-8")
            result = checks.check_readme(Path(tmp))
            self.assertFalse(result.passed)
            self.assertEqual(result.points, 5)

    def test_secret_scan_detects_risky_filename(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".env").write_text("FOO=bar\n", encoding="utf-8")
            result = checks.check_secrets(Path(tmp))
            self.assertFalse(result.passed)
            self.assertIn(".env", result.message)

    def test_secret_scan_detects_synthetic_token(self) -> None:
        # Constructed at runtime so this test file itself does not trigger the scanner.
        fake_aws = "AKIA" + "0123456789ABCDEF"
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "config.py").write_text(f'KEY = "{fake_aws}"\n', encoding="utf-8")
            result = checks.check_secrets(Path(tmp))
            self.assertFalse(result.passed)
            self.assertIn("AWS Access Key", result.message)

    def test_templates_partial_credit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".github").mkdir()
            (Path(tmp) / ".github" / "PULL_REQUEST_TEMPLATE.md").write_text("PR\n", encoding="utf-8")
            result = checks.check_templates(Path(tmp))
            self.assertFalse(result.passed)
            self.assertEqual(result.points, 5)
            self.assertIn("issue template", result.message)

    def test_changelog_check_passes_and_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = checks.check_changelog(Path(tmp))
            self.assertFalse(missing.passed)
            self.assertEqual(missing.points, 0)
            self.assertEqual(missing.max_points, 5)

            (Path(tmp) / "NEWS.md").write_text("# News\n", encoding="utf-8")
            news = checks.check_changelog(Path(tmp))
            self.assertTrue(news.passed)
            self.assertEqual(news.points, 5)
            self.assertIn("NEWS.md", news.message)

            (Path(tmp) / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
            changelog = checks.check_changelog(Path(tmp))
            self.assertTrue(changelog.passed)
            self.assertIn("CHANGELOG.md", changelog.message)


class CliTests(unittest.TestCase):
    def test_json_format_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _populate_full_repo(Path(tmp))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main([tmp, "--format", "json"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["score"], 100)
            self.assertEqual(payload["grade"], "A+")

    def test_markdown_format_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _populate_full_repo(Path(tmp))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main([tmp, "--format", "markdown"])
            self.assertEqual(rc, 0)
            self.assertIn("## repo-ready audit", buf.getvalue())
            self.assertIn("| ✅ | README |", buf.getvalue())

    def test_fail_under_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main([tmp, "--fail-under", "50"])
            self.assertEqual(rc, 1)

    def test_missing_directory_returns_2(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            rc = cli.main(["/nonexistent-repo-ready-path-xyz"])
        self.assertEqual(rc, 2)
        self.assertIn("Not a directory", err.getvalue())

    def test_ignore_flag_excludes_checks_and_adjusts_max_score(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _populate_full_repo(Path(tmp))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main([tmp, "--format", "json", "--ignore", "code_of_conduct,ci_workflow", "--ignore", "tests"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            ids = {r["id"] for r in payload["results"]}
            self.assertNotIn("code_of_conduct", ids)
            self.assertNotIn("ci_workflow", ids)
            self.assertNotIn("tests", ids)
            self.assertEqual(payload["max_score"], 75)
            self.assertEqual(payload["score"], 75)

    def test_unknown_ignore_id_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            err = io.StringIO()
            with redirect_stderr(err):
                rc = cli.main([tmp, "--ignore", "does_not_exist"])
            self.assertEqual(rc, 2)
            self.assertIn("does_not_exist", err.getvalue())


if __name__ == "__main__":
    unittest.main()
