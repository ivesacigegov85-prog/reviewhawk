"""Contracts for public reports and GitHub publishing."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote

from reviewhawk import __version__
from reviewhawk.action import run
from reviewhawk.ai import AIReview
from reviewhawk.cli import main
from reviewhawk.engine import analyze

SAMPLE = (Path(__file__).parents[1] / "examples/sample.patch").read_text(encoding="utf-8")


class TestReports(unittest.TestCase):
    def test_json_includes_only_scored_files_and_all_reasons(self):
        result = analyze(SAMPLE, no_ai=True)
        risk = json.loads(result.render("json"))["risk"]
        self.assertEqual(
            [(f["path"], f["points"]) for f in risk["per_file"]],
            [("src/auth.py", 53), ("assets/logo.png", 5)],
        )
        self.assertEqual(risk["per_file"][0]["reasons"], risk["reasons"][:3])
        self.assertEqual(risk["points"], 73)

    def test_markdown_keeps_untrusted_text_literal(self):
        path = "src/``![img](url)@team`.py"
        source = f"--- a/{path}\n+++ b/{path}\n@@ -0,0 +1 @@\n+print(1)"
        result = analyze(source, no_ai=True)
        result.labels = ["`label`"]
        result.ai = AIReview("```\n![tracking](url)\n@reviewer", "ok")
        md = result.render("markdown")
        self.assertIn("``` " + path + " ```", md)
        self.assertIn("`` `label` ``", md)
        self.assertIn("\n    ![tracking](url)\n    @reviewer\n", md)
        self.assertNotIn("without any test changes: " + path, md)
        self.assertEqual(json.loads(result.render("json"))["files"][0]["path"], path)

    def test_control_characters_in_a_path_cannot_start_a_new_paragraph(self):
        source = (
            r'--- "a/name\n# heading.py"'
            "\n"
            r'+++ "b/name\n# heading.py"'
            "\n"
            "@@ -0,0 +1 @@\n+print(1)\n"
        )
        result = analyze(source, no_ai=True)
        md = result.render("markdown")
        self.assertNotIn("\n# heading", md)
        self.assertIn(r"name\n# heading", md)
        self.assertEqual(
            json.loads(result.render("json"))["files"][0]["path"], "name\n# heading.py"
        )

    def test_action_bounds_utf8_comment_and_preserves_complete_json(self):
        count = 1300
        source = f"--- a/审查.py\n+++ b/审查.py\n@@ -0,0 +1,{count + 1} @@\n"
        source += ("+" + "文" * 121 + "\n") * count
        source += f"+password = {json.dumps('abc' * 4)}\n"
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
            root = Path(tmp)
            output = root / "outputs"
            (root / "reviewhawk.patch").write_text(source, encoding="utf-8")
            self.assertEqual(run(root, root, "", "high", output), 1)
            values = dict(x.split("=", 1) for x in output.read_text(encoding="utf-8").splitlines())
            md = Path(values["report-path"]).read_text(encoding="utf-8")
            self.assertLessEqual(len(md.encode()), 60_000)
            self.assertIn("truncated", md)
            self.assertIn("possible-secret", md)
            self.assertNotIn("\ufffd", md)
            data = json.loads(Path(values["json-path"]).read_text(encoding="utf-8"))
            self.assertEqual(len(data["findings"]), count + 3)
            self.assertEqual(int(values["risk-points"]), data["risk"]["points"])
            sarif = json.loads(Path(values["sarif-path"]).read_text(encoding="utf-8"))
            self.assertEqual(len(sarif["runs"][0]["results"]), count + 1)
            self.assertGreater(len(analyze(source, no_ai=True).render("markdown")), 60_000)

    def test_oversized_provider_output_alone_does_not_hide_findings(self):
        result = analyze(SAMPLE, no_ai=True)
        result.ai = AIReview("条" * 30_000, "ok")
        comment = result.render("comment")
        self.assertIn("truncated", comment)
        self.assertIn("5 findings", comment)
        self.assertIn("todo-marker", comment)
        self.assertIn("possible-secret", comment)
        self.assertLess(len(comment.encode()), 60_000)
        self.assertEqual(json.loads(result.render("json"))["ai_review"], result.ai.text)

    def test_sarif_targets_only_added_lines_and_uses_consistent_rules(self):
        review = analyze(SAMPLE, no_ai=True)
        review.ai = AIReview("private provider text", "ok")
        text = review.render("sarif")
        self.assertNotIn("private provider text", text)
        self.assertNotIn("1234567890abcdefghij", text)
        doc = json.loads(text)
        self.assertEqual(doc["version"], "2.1.0")
        run_data = doc["runs"][0]
        driver = run_data["tool"]["driver"]
        self.assertEqual((driver["name"], driver["version"]), ("ReviewHawk", __version__))
        self.assertEqual([r["level"] for r in run_data["results"]], ["note", "warning", "error"])
        for line, result in enumerate(run_data["results"], 11):
            self.assertEqual(result["ruleId"], driver["rules"][result["ruleIndex"]]["id"])
            physical = result["locations"][0]["physicalLocation"]
            self.assertEqual(physical["region"]["startLine"], line)
            self.assertEqual(physical["artifactLocation"]["uri"], "src/auth.py")
        self.assertEqual(run_data["properties"]["riskPoints"], 73)
        self.assertEqual(run_data["properties"]["unlocatedFindings"], 2)

    def test_sarif_relative_uris_and_duplicate_rules(self):
        path = "src/例 子 #1%.ts"
        source = f"--- a/{path}\n+++ b/{path}\n@@ -0,0 +1,2 @@\n+debugger;\n+debugger;\n"
        data = json.loads(analyze(source, no_ai=True).render("sarif"))["runs"][0]
        for result in data["results"]:
            uri = result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
            self.assertEqual(unquote(uri), path)
            self.assertNotIn(" ", uri)
            self.assertNotIn("#", uri)
        self.assertEqual([r["ruleIndex"] for r in data["results"]], [0, 0])
        self.assertEqual(len(data["tool"]["driver"]["rules"]), 1)

    def test_sarif_never_points_outside_the_checkout(self):
        for path in ("../a.py", "/tmp/file.py", "C:/x.py", "src/../../x.py", r"..\x.py"):
            source = f"--- a/{path}\n+++ b/{path}\n@@ -0,0 +1 @@\n+print(123)\n"
            with self.subTest(path=path):
                review = analyze(source, no_ai=True)
                self.assertTrue(review.findings)
                self.assertEqual(json.loads(review.render("sarif"))["runs"][0]["results"], [])

    def test_cli_sarif_is_offline_and_respects_risk_gate(self):
        output = io.StringIO()
        with (
            patch("sys.stdin", io.StringIO(SAMPLE)),
            patch("reviewhawk.engine.ai_review") as ai,
            redirect_stdout(output),
        ):
            code = main(["review", "--diff", "-", "--format", "sarif", "--fail-on", "high"])
        ai.assert_not_called()
        self.assertEqual(code, 1)
        self.assertEqual(len(json.loads(output.getvalue())["runs"][0]["results"]), 3)

    def test_empty_sarif(self):
        run_data = json.loads(analyze("", no_ai=True).render("sarif"))["runs"][0]
        self.assertEqual(run_data["results"], [])
        self.assertEqual(run_data["tool"]["driver"]["rules"], [])
