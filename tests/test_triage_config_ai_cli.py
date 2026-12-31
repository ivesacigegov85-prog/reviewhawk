import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from reviewhawk.ai import ai_review
from reviewhawk.cli import main
from reviewhawk.config import load_config
from reviewhawk.triage import classify_issue

PATCH = """\
diff --git a/src/a.py b/src/a.py
--- a/src/a.py
+++ b/src/a.py
@@ -1,1 +1,2 @@
 x = 1
+print("debug")
"""


class TestTriage(unittest.TestCase):
    def test_bug(self):
        r = classify_issue("Crash on startup", "Traceback: exception raised")
        self.assertEqual(r.label, "bug")
        self.assertGreater(r.confidence, 0.5)

    def test_security(self):
        r = classify_issue("Security vulnerability: XSS in comment field")
        self.assertEqual(r.label, "security")

    def test_enhancement_docs_question(self):
        self.assertEqual(
            classify_issue("Feature request: add support for CSV").label, "enhancement"
        )
        self.assertEqual(classify_issue("Typo in README documentation").label, "documentation")
        self.assertEqual(classify_issue("How do I configure this?").label, "question")

    def test_no_match(self):
        r = classify_issue("Hello there")
        self.assertEqual(r.confidence, 0.0)


class TestConfig(unittest.TestCase):
    @unittest.skipUnless(sys.version_info >= (3, 11), "tomllib requires Python 3.11+")
    def test_load_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviewhawk.toml"
            path.write_text(
                "[reviewhawk]\nmax_line_length = 80\n"
                "ignore_paths = ['vendor/*']\n"
                "disabled_checks = ['long-line']\n"
                "[reviewhawk.labels]\nneeds_tests = 'tests-needed'\n",
                encoding="utf-8",
            )
            cfg = load_config(path)
        self.assertEqual(cfg.max_line_length, 80)
        self.assertTrue(cfg.is_ignored("vendor/lib.py"))
        self.assertFalse(cfg.check_enabled("long-line"))
        self.assertEqual(cfg.labels["needs_tests"], "tests-needed")

    def test_missing_file_defaults(self):
        cfg = load_config("/nonexistent/reviewhawk.toml")
        self.assertEqual(cfg.max_line_length, 120)


class TestAI(unittest.TestCase):
    def test_no_key_fallback(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            result = ai_review(PATCH)
        self.assertIsNone(result.text)
        self.assertIn("heuristics-only", result.note)

    def test_ai_success_mocked(self):
        payload = json.dumps({"choices": [{"message": {"content": "- Looks risky."}}]}).encode()

        class FakeResponse:
            def read(self):
                return payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        env = {"OPENAI_API_KEY": "test-key-not-real", "REVIEWHAWK_MODEL": "test-model"}
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch("urllib.request.urlopen", return_value=FakeResponse()) as mocked,
        ):
            result = ai_review(PATCH)
        self.assertEqual(result.text, "- Looks risky.")
        request = mocked.call_args[0][0]
        self.assertIn("test-model", request.data.decode())

    def test_ai_error_fallback(self):
        env = {"OPENAI_API_KEY": "test-key-not-real"}
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch("urllib.request.urlopen", side_effect=OSError("boom")),
        ):
            result = ai_review(PATCH)
        self.assertIsNone(result.text)
        self.assertIn("falling back", result.note)


class TestCLI(unittest.TestCase):
    def run_cli(self, argv, stdin_text=None):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch("sys.stdin", io.StringIO(stdin_text or "")),
            redirect_stdout(out),
        ):
            code = main(argv)
        return code, out.getvalue()

    def test_review_markdown_from_stdin(self):
        code, out = self.run_cli(["review", "--diff", "-"], PATCH)
        self.assertEqual(code, 0)
        self.assertIn("ReviewHawk report", out)
        self.assertIn("debug-print", out)

    def test_review_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            patch = Path(tmp) / "x.patch"
            patch.write_text(PATCH, encoding="utf-8")
            code, out = self.run_cli(["review", "--diff", str(patch), "--format", "json"])
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertIn(data["risk"]["level"], ("low", "medium", "high"))
        self.assertTrue(data["labels"])

    def test_review_output_file_and_fail_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            patch = Path(tmp) / "x.patch"
            patch.write_text(PATCH, encoding="utf-8")
            report = Path(tmp) / "report.md"
            code, _ = self.run_cli(
                ["review", "--diff", str(patch), "--output", str(report), "--fail-on", "medium"]
            )
            self.assertTrue(report.is_file())
        # debug-print (10) + missing-tests (15) = 25 -> medium -> exit 1
        self.assertEqual(code, 1)

    def test_missing_diff_exit_2(self):
        with redirect_stderr(io.StringIO()) as err:
            code, _ = self.run_cli(["review", "--diff", "/nope/missing.patch"])
        self.assertIn("cannot read diff", err.getvalue())
        self.assertEqual(code, 2)

    def test_triage_cli(self):
        code, out = self.run_cli(["triage", "--title", "Bug: crash on save", "--format", "json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["label"], "bug")


if __name__ == "__main__":
    unittest.main()
