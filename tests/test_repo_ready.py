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

    def test_readme_relative_links_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = root / "docs"
            docs.mkdir()
            (docs / "setup.md").touch()
            (docs / "user guide.md").touch()
            (root / "README.md").write_text(
                "Detailed documentation. " * 10 + "\n"
                "[Guide](docs/setup.md#install)\n"
                '[Directory](docs/) [Title](docs/setup.md "Setup")\n'
                "[Spaces](docs/user%20guide.md) [Angle](<docs/user guide.md>)\n"
                "[Web](https://example.com/nonexistent) [HTTP](http://example.com/no)\n"
                "[Email](mailto:help@example.com) [Heading](#intro)\n"
                "[Network](//example.com/no) [Root path](/docs/no.md)\n"
                "`[Inline example](missing.md)`\n"
                "Not a link: abc](missing.md)\n"
                "[![badge](https://example.com/badge.svg)](docs/setup.md)\n"
                "```markdown\n[Example](not-present.md)\n~~~~\n[Still fenced](absent.md)\n```\n"
                "~~~markdown\n[Example](unavailable.md)\n~~~\n",
                encoding="utf-8",
            )
            result = checks.check_readme(root)
            self.assertTrue(result.passed, result.message)
            self.assertEqual(result.points, 10)

    def test_readme_broken_relative_links_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readme = root / "README.md"
            readme.write_text(
                "Detailed documentation. " * 10 + "\n"
                "[Missing](docs/nonexistent.md#install)\n"
                "[Another](docs/absent.md)\n",
                encoding="utf-8",
            )
            result = checks.check_readme(root)
            self.assertFalse(result.passed)
            self.assertEqual(result.points, 5)
            self.assertIn("docs/nonexistent.md", result.message)
            self.assertIn("docs/absent.md", result.message)
            self.assertEqual([f["line"] for f in result.findings], [2, 3])

    def test_readme_cli_reports_broken_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _populate_full_repo(root)
            with (root / "README.md").open("a", encoding="utf-8") as readme:
                readme.write("\n[Broken](missing.md)\n")
            output = io.StringIO()
            with redirect_stdout(output):
                cli.main([tmp, "--format", "json"])
            report = json.loads(output.getvalue())
            readme_result = next(r for r in report["results"] if r["id"] == "readme")
            self.assertFalse(readme_result["passed"])
            self.assertEqual(report["max_score"], 100)
            self.assertIn("missing.md", readme_result["message"])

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

    def test_active_git_hook_flagged_while_sample_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hooks = Path(tmp) / ".git" / "hooks"
            hooks.mkdir(parents=True)
            (hooks / "pre-commit.sample").write_text("#!/bin/sh\n", encoding="utf-8")
            self.assertTrue(checks.check_secrets(Path(tmp)).passed)

            (hooks / "post-checkout").write_text("#!/bin/sh\necho pwn\n", encoding="utf-8")
            res = checks.check_secrets(Path(tmp))
            self.assertFalse(res.passed)
            self.assertIn("active git hook", res.message)

    def test_secret_scan_detects_line_number_and_google_key(self) -> None:
        fake_google = "AIza" + "0123456789ABCDEFGHIJKLMNOPQRSTUVWX_"
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "app.py").write_text(f"a = 1\nb = 2\nKEY = '{fake_google}'\n", encoding="utf-8")
            res = checks.check_secrets(Path(tmp))
            self.assertFalse(res.passed)
            self.assertEqual(res.findings[0]["line"], 3)
            self.assertIn("app.py:3", res.message)

    def test_alt_ci_and_test_config_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".gitlab-ci.yml").write_text("stages: [test]\n", encoding="utf-8")
            (Path(tmp) / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
            self.assertTrue(checks.check_ci(Path(tmp)).passed)
            self.assertTrue(checks.check_tests(Path(tmp)).passed)

    def test_project_config_file_and_no_config_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _populate_full_repo(root)
            (root / ".repo-ready.json").write_text(
                json.dumps(
                    {
                        "ignore": ["changelog"],
                        "fail_under": 95,
                        "extra_secret_patterns": [{"name": "Internal Token", "pattern": "INTTOK_[0-9]{4}"}],
                    }
                ),
                encoding="utf-8",
            )
            (root / "notes.txt").write_text("token = INTTOK_" + "1234\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main([tmp, "--format", "json"])
            self.assertEqual(rc, 1)
            payload = json.loads(buf.getvalue())
            ids = {r["id"] for r in payload["results"]}
            self.assertNotIn("changelog", ids)
            self.assertEqual(payload["score"], 85)

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli.main([tmp, "--no-config", "--format", "json"])
            self.assertEqual(rc2, 0)

    def test_list_checks_prints_ids(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli.main(["--list-checks"])
        self.assertEqual(rc, 0)
        self.assertIn("agent_security", buf.getvalue())
        self.assertIn("secrets", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
