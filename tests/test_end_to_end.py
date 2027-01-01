"""Exercise the public command, report snapshots and composite adapter offline."""

from __future__ import annotations

import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from reviewhawk import __version__
from reviewhawk.action import run
from reviewhawk.ai import AIReview, ai_review
from reviewhawk.cli import main
from reviewhawk.config import load_config
from reviewhawk.diff import parse_unified_diff
from reviewhawk.engine import ReviewError, analyze

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SAMPLE = (EXAMPLES / "sample.patch").read_text(encoding="utf-8")


def invoke(*args: str, stdin: str = "") -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with (
        patch("sys.stdin", io.StringIO(stdin)),
        patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
        redirect_stdout(out),
        redirect_stderr(err),
    ):
        status = main(list(args))
    return status, out.getvalue(), err.getvalue()


class TestCommands(unittest.TestCase):
    def test_importing_entry_point_does_not_run_the_cli(self) -> None:
        with patch("reviewhawk.cli.main") as command:
            runpy.run_module("reviewhawk.__main__", run_name="imported_main")
        command.assert_not_called()

    def test_module_entry_point(self) -> None:
        out = io.StringIO()
        with (
            patch.object(sys, "argv", ["reviewhawk", "--version"]),
            redirect_stdout(out),
            self.assertRaises(SystemExit) as raised,
        ):
            runpy.run_module("reviewhawk", run_name="__main__")
        self.assertEqual(raised.exception.code, 0)
        self.assertEqual(out.getvalue(), f"reviewhawk {__version__}\n")

    def test_markdown_matches_public_example_even_when_gated(self) -> None:
        status, out, err = invoke("review", "--diff", "-", "--fail-on", "high", stdin=SAMPLE)
        self.assertEqual((status, err), (1, ""))
        self.assertEqual(out, (EXAMPLES / "sample-report.md").read_text(encoding="utf-8"))

    def test_json_no_ai_and_stable_output(self) -> None:
        with patch(
            "reviewhawk.engine.ai_review", return_value=AIReview("unexpected", "ok")
        ) as completion:
            status, out, err = invoke(
                "review", "--diff", "-", "--format", "json", "--no-ai", stdin=SAMPLE
            )
        completion.assert_not_called()
        self.assertEqual((status, err), (0, ""))
        report = json.loads(out)
        self.assertEqual(report["risk"]["points"], 73)
        self.assertEqual(report["labels"], ["size/S", "needs-tests", "security-review"])
        self.assertEqual(report["files"][0]["additions"], 4)
        self.assertIsNone(report["ai_review"])
        self.assertTrue(out.endswith("\n"))
        self.assertNotIn("1234567890abcdefghij", out)

    def test_empty_diff_and_no_findings(self) -> None:
        status, out, _ = invoke("review", "--diff", "-", "--fail-on", "medium")
        self.assertEqual(status, 0)
        self.assertIn("No heuristic findings", out)
        self.assertNotIn("Riskiest files", out)

    def test_non_patch_input_cannot_pass_a_gate_or_reach_a_provider(self) -> None:
        for text in (
            "src/main.py | 10 +++++-----\n",
            "diff --cc a.py\n--- a/a.py\n+++ b/a.py\n@@@ -1 -1 +1 @@@\n++some code\n",
        ):
            with self.subTest(text=text), patch("reviewhawk.engine.ai_review") as send:
                status, out, err = invoke("review", "--diff", "-", "--fail-on", "high", stdin=text)
                self.assertEqual((status, out), (2, ""))
                self.assertIn("unified diff", err)
                self.assertNotIn("some code", err)
                send.assert_not_called()

    def test_explicit_config_path_does_not_silently_select_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, patch("reviewhawk.engine.ai_review") as send:
            config = str(Path(tmp) / "missing.toml")
            status, out, err = invoke("review", "--diff", "-", "--config", config, stdin=SAMPLE)
            self.assertEqual((status, out), (2, ""))
            self.assertIn("cannot read config", err)
            send.assert_not_called()

    def test_triage_human_output(self) -> None:
        self.assertEqual(
            invoke("triage", "--title", "Crash"), (0, "label: bug\nconfidence: 1.000\n", "")
        )

    def test_output_directory_is_an_io_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            status, out, err = invoke("review", "--diff", "-", "--output", tmp)
        self.assertEqual((status, out), (2, ""))
        self.assertIn("cannot write output", err)

    def test_utf8_pipes_are_independent_of_windows_console_encoding(self) -> None:
        source = "--- a/文件.py\n+++ b/文件.py\n@@ -0,0 +1 @@\n+print('你好')\n"
        stdin = io.TextIOWrapper(io.BytesIO(source.encode()), encoding="ascii")
        stdout = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
        with stdin, stdout, patch("sys.stdin", stdin), redirect_stdout(stdout):
            status = main(["review", "--diff", "-", "--no-ai"])
            stdout.flush()
            rendered = stdout.buffer.getvalue().decode()
        self.assertEqual(status, 0)
        self.assertIn("文件.py", rendered)
        self.assertIn("🦅", rendered)

    @unittest.skipIf(sys.version_info < (3, 11), "Python 3.10 ignores TOML")
    def test_invalid_configs_report_an_error_without_echoing_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviewhawk.toml"
            for value in (
                "[bad",
                "reviewhawk = 1",
                "labels = 1",
                'ignore_paths = "*.py"',
                'large_pr_lines = "private"',
                "max_line_length = true",
                "large_pr_lines = -1",
                "max_line_length = 120.5",
                'disabled_checks = ["long-line", false]',
                'ignore_paths = [""]',
                "[labels]\nsize_s = 7",
                '[labels]\nsize_s = "small,other"',
                '[labels]\nsize_s = "  "',
                '[labels]\nsize_s = "bad\\tname"',
            ):
                with self.subTest(value=value):
                    path.write_text(value, encoding="utf-8")
                    status, out, err = invoke("review", "--diff", "-", "--config", str(path))
                    self.assertEqual((status, out), (2, ""))
                    self.assertIn("cannot read config", err)
                    self.assertNotIn("private", err)
                    self.assertNotIn("Traceback", err)

    @unittest.skipIf(sys.version_info < (3, 11), "Python 3.10 ignores TOML")
    def test_root_toml_and_unknown_labels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviewhawk.toml"
            path.write_text('large_pr_lines = 2\n[labels]\nunknown = "x"\n', encoding="utf-8")
            config = load_config(path)
        self.assertEqual(config.large_pr_lines, 2)
        self.assertNotIn("unknown", config.labels)

    def test_python_310_defaults(self) -> None:
        with patch.dict(sys.modules, {"tomllib": None}):
            module = runpy.run_path(str(EXAMPLES.parent / "reviewhawk" / "config.py"))
            self.assertEqual(module["load_config"](EXAMPLES / "reviewhawk.toml").ignore_paths, [])

    def test_empty_label_list_and_case_sensitive_ignores(self) -> None:
        result = analyze(SAMPLE, no_ai=True)
        result.labels.clear()
        self.assertNotIn("Suggested labels", result.render("markdown"))
        cfg = load_config()
        cfg.ignore_paths = ["vendor/*"]
        self.assertTrue(cfg.is_ignored("vendor/X.py"))
        self.assertFalse(cfg.is_ignored("Vendor/X.py"))

    def test_plain_diff_and_binary_and_disabled_rules(self) -> None:
        files = parse_unified_diff("--- old.py\n+++ new.py\n@@ -1 +1 @@\n-1\n+2")
        self.assertEqual(len(files), 1)
        self.assertTrue(files[0].is_rename)
        self.assertEqual(files[0].path, "new.py")
        config = load_config()
        config.disabled_checks.update(
            {"deleted-tests", "binary-file", "debug-print", "possible-secret"}
        )
        with patch("reviewhawk.engine.load_config", return_value=config):
            result = analyze(SAMPLE, no_ai=True)
        self.assertEqual([f.check_id for f in result.findings], ["todo-marker", "missing-tests"])
        self.assertEqual(result.score.points, 18)


class TestProvider(unittest.TestCase):
    def test_credentials_in_context_or_removed_lines_prevent_transmission(self) -> None:
        value = json.dumps("cred-" + "a" * 28)
        provider_key = "only-for-provider-tests"
        pem_type = "PRIVATE KEY"
        for diff in (
            SAMPLE,
            f"-password = {value}",
            f" token = {value}",
            f"+-----BEGIN {pem_type}-----",
            f"+{provider_key}",
        ):
            with (
                self.subTest(diff=diff),
                patch.dict(os.environ, {"OPENAI_API_KEY": provider_key}, clear=True),
                patch("urllib.request.urlopen") as send,
            ):
                result = ai_review(diff)
                send.assert_not_called()
                self.assertIsNone(result.text)
                self.assertIn("skipped", result.note)
                self.assertNotIn(value, result.note)
                self.assertNotIn(provider_key, result.note)

    def test_ignored_files_and_renames_stay_local(self) -> None:
        cfg = load_config()
        cfg.ignore_paths = ["private/*"]
        with (
            patch("reviewhawk.engine.load_config", return_value=cfg),
            patch("reviewhawk.engine.ai_review") as review,
        ):
            result = analyze(
                "diff --git a/private/a b/public/a\nrename from private/a\nrename to public/a\n"
            )
        review.assert_not_called()
        self.assertIn("ignored", result.ai.note)

    def test_disabling_a_local_rule_never_weakens_provider_screening(self) -> None:
        cfg = load_config()
        cfg.disabled_checks.add("possible-secret")
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "only-for-provider-tests"}, clear=True),
            patch("reviewhawk.engine.load_config", return_value=cfg),
            patch("urllib.request.urlopen") as send,
        ):
            result = analyze(SAMPLE)
        send.assert_not_called()
        self.assertNotIn("possible-secret", {f.check_id for f in result.findings})
        self.assertIn("possible credentials", result.ai.note)

    def test_unsafe_endpoint_falls_back_before_network_io(self) -> None:
        for url in (
            "invalid",
            "http://example.com/v1",
            "https://user:pass@example.com/v1",
            "https://host/v1?api_key=private",
            "file:///tmp",
            "https://",
            "https://host/#x",
        ):
            with (
                self.subTest(url=url),
                patch.dict(
                    os.environ, {"OPENAI_API_KEY": "only-test", "OPENAI_BASE_URL": url}, clear=True
                ),
                patch("urllib.request.urlopen") as send,
            ):
                result = ai_review("ordinary input")
                send.assert_not_called()
                self.assertIsNone(result.text)
                self.assertNotIn("private", result.note)
                self.assertIn("falling back", result.note)

    def test_bounded_payload_credentials_and_response(self) -> None:
        key = "provider-test-only"
        env = {"OPENAI_API_KEY": key, "OPENAI_BASE_URL": "http://127.0.0.1:9000/v1/"}
        reply = json.dumps({"choices": [{"message": {"content": f"result {key}"}}]}).encode()
        with (
            patch.dict(os.environ, env, clear=True),
            patch("urllib.request.urlopen", return_value=io.BytesIO(reply)) as send,
        ):
            result = ai_review("+ok\n" * 15_000 + "cut off", timeout=8)
        request = send.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:9000/v1/chat/completions")
        self.assertEqual(send.call_args.kwargs["timeout"], 8)
        self.assertNotIn("Authorization", request.headers)
        self.assertEqual(request.unredirected_hdrs["Authorization"], "Bearer " + key)
        message = json.loads(request.data)["messages"][1]["content"]
        self.assertTrue(message.endswith("+ok\n" * 15_000))
        self.assertNotIn("cut off", message)
        self.assertNotIn(key, result.text or "")
        self.assertIn("truncated", result.note)

    def test_does_not_send_a_partial_last_line(self) -> None:
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "only-test"}, clear=True),
            patch("urllib.request.urlopen") as send,
        ):
            result = ai_review("x" * 60_001)
        send.assert_not_called()
        self.assertIn("skipped", result.note)

    def test_oversized_or_recursive_response_stays_off_the_report(self) -> None:
        for body in (b"[" * 5000 + b"]" * 5000, b"x" * (1_048_576 + 1024)):
            stream = io.BytesIO(body)
            with (
                patch.dict(os.environ, {"OPENAI_API_KEY": "test-only"}, clear=True),
                patch("urllib.request.urlopen", return_value=stream),
            ):
                result = ai_review("normal")
            self.assertIsNone(result.text)
            self.assertIn("falling back", result.note)
            self.assertTrue(stream.closed)

    def test_empty_and_malformed_provider_replies(self) -> None:
        for body in [
            b"{",
            b"{}",
            b'{"choices":[]}',
            b'{"choices":[{"message":{"content":null}}]}',
            b'{"choices":[{"message":{"content":"\\ud800"}}]}',
            b'{"choices":[{"message":{"content":"  "}}]}',
        ]:
            with (
                self.subTest(body=body),
                patch.dict(os.environ, {"OPENAI_API_KEY": "test-only"}, clear=True),
                patch("urllib.request.urlopen", return_value=io.BytesIO(body)),
            ):
                review = ai_review("hello")
                self.assertIsNone(review.text)
                self.assertIn("falling back", review.note)
                self.assertNotIn("test-only", review.note)

    def test_bad_url_does_not_abort_report(self) -> None:
        env = {"OPENAI_API_KEY": "test-only", "OPENAI_BASE_URL": "invalid"}
        with patch.dict(os.environ, env, clear=True), patch("urllib.request.urlopen") as send:
            result = analyze(SAMPLE)
        send.assert_not_called()
        self.assertEqual(result.score.points, 73)
        self.assertIsNone(result.ai.text)


class TestAction(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.output = self.directory / "outputs"
        (self.directory / "reviewhawk.patch").write_text(SAMPLE, encoding="utf-8")

    def test_sensitive_test_fixture_still_fails_the_gate_and_never_leaves_the_runner(self):
        # Build three distinct synthetic assignments, all inside a test file.
        values = [f"synthetic-{i:04d}" for i in range(3)]
        body = "".join(f"+settings = {json.dumps({'password': value})}\n" for value in values)
        patch_text = "--- /dev/null\n+++ b/tests/fixture.py\n@@ -0,0 +1,3 @@\n" + body
        (self.directory / "reviewhawk.patch").write_text(patch_text, encoding="utf-8")
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": "only-for-provider-tests"}, clear=True),
            patch("urllib.request.urlopen") as send,
        ):
            status = run(self.directory, self.directory, "", "high", self.output)
        send.assert_not_called()
        self.assertEqual(status, 1)
        outputs = dict(
            row.split("=", 1) for row in self.output.read_text(encoding="utf-8").splitlines()
        )
        self.assertEqual((outputs["risk"], outputs["risk-points"]), ("high", "120"))
        self.assertIn("security-review", outputs["labels"])
        reports = {
            key: Path(outputs[key]).read_text(encoding="utf-8")
            for key in ("json-path", "report-path", "sarif-path")
        }
        for text in reports.values():
            for value in values:
                self.assertNotIn(value, text)
        data = json.loads(reports["json-path"])
        self.assertEqual([f["line"] for f in data["findings"]], [1, 2, 3])
        self.assertEqual(len(json.loads(reports["sarif-path"])["runs"][0]["results"]), 3)

    def test_one_provider_call_both_reports_and_gated_outputs(self) -> None:
        self.output.write_text("previous=value\n", encoding="utf-8")
        with patch("reviewhawk.engine.ai_review", return_value=AIReview("Checked", "ok")) as ai:
            status = run(self.directory, self.directory, "", "high", self.output)
        ai.assert_called_once_with(SAMPLE)
        self.assertEqual(status, 1)
        outputs = dict(
            line.split("=", 1) for line in self.output.read_text(encoding="utf-8").splitlines()
        )
        data = json.loads((self.directory / "reviewhawk-report.json").read_text(encoding="utf-8"))
        self.assertEqual(outputs["previous"], "value")
        self.assertEqual(outputs["risk"], data["risk"]["level"])
        self.assertEqual(outputs["labels"], ",".join(data["labels"]))
        self.assertEqual(data["ai_review"], "Checked")
        self.assertIn("Checked", Path(outputs["report-path"]).read_text(encoding="utf-8"))

    def test_bad_input_writes_no_outputs(self) -> None:
        for config, fail_on in (("", "bad"), ("../config.toml", "never")):
            with self.subTest(config=config), self.assertRaises(ReviewError):
                run(self.directory, self.directory, config, fail_on, self.output)
        self.assertFalse(self.output.exists())

    def test_report_path_must_be_single_line(self) -> None:
        with (
            patch.object(Path, "read_text", return_value=SAMPLE),
            patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
            self.assertRaisesRegex(ReviewError, "single-line"),
        ):
            run(self.directory / "bad\npath", self.directory, "", "never", self.output)
        self.assertFalse(self.output.exists())

    @unittest.skipIf(sys.version_info < (3, 11), "Python 3.10 ignores TOML")
    def test_config_with_spaces_and_single_line_outputs(self) -> None:
        config = self.directory / "my config.toml"
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            config.write_text('[reviewhawk.labels]\nsize_s = "small"\n', encoding="utf-8")
            self.assertEqual(
                run(self.directory, self.directory, config.name, "never", self.output), 0
            )
            before = self.output.read_text(encoding="utf-8")
            self.assertIn("labels=small,", before)
            config.write_text('[reviewhawk.labels]\nsize_s = "bad\\nvalue"\n', encoding="utf-8")
            with self.assertRaises(ReviewError):
                run(self.directory, self.directory, config.name, "never", self.output)
            self.assertEqual(self.output.read_text(encoding="utf-8"), before)

    def test_entry_point_error(self) -> None:
        stderr = io.StringIO()
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.dict(sys.modules),
            redirect_stderr(stderr),
            self.assertRaises(SystemExit) as raised,
        ):
            sys.modules.pop("reviewhawk.action", None)
            runpy.run_module("reviewhawk.action", run_name="__main__")
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("REVIEW_DIR", stderr.getvalue())

    def test_entry_point_writes_outputs_before_exiting_at_threshold(self) -> None:
        env = {
            "REVIEW_DIR": str(self.directory),
            "GITHUB_WORKSPACE": str(self.directory),
            "REVIEW_CONFIG": "",
            "REVIEW_FAIL_ON": "medium",
            "GITHUB_OUTPUT": str(self.output),
        }
        with (
            patch.dict(os.environ, env, clear=True),
            patch.dict(sys.modules),
            self.assertRaises(SystemExit) as raised,
        ):
            sys.modules.pop("reviewhawk.action", None)
            runpy.run_module("reviewhawk.action", run_name="__main__")
        self.assertEqual(raised.exception.code, 1)
        self.assertIn("risk-points=73", self.output.read_text(encoding="utf-8"))
