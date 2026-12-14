import unittest

from reviewhawk.checks import Finding, run_checks
from reviewhawk.config import Config
from reviewhawk.diff import parse_unified_diff
from reviewhawk.labels import suggest_labels
from reviewhawk.scoring import score_pr


def make_diff(path, n_added):
    body = "".join(f"+line{i} = {i}\n" for i in range(n_added))
    return (f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
            f"@@ -0,0 +1,{n_added} @@\n" + body)


class TestScoring(unittest.TestCase):
    def test_clean_pr_low_risk(self):
        files = parse_unified_diff(make_diff("README.md", 3))
        score = score_pr(files, run_checks(files, Config()))
        self.assertEqual(score.level, "low")
        self.assertEqual(score.points, 0)

    def test_secret_raises_risk(self):
        text = make_diff("src/a.py", 1).replace(
            "line0 = 0", 'password = "hunter2hunter2"')
        files = parse_unified_diff(text)
        score = score_pr(files, run_checks(files, Config()))
        self.assertGreaterEqual(score.points, 40)
        self.assertIn(score.level, ("medium", "high"))
        self.assertTrue(any("possible-secret" in r for r in score.reasons))
        self.assertEqual(score.per_file[0].path, "src/a.py")

    def test_repeated_findings_capped(self):
        findings = [Finding("long-line", "info", "a.py", "x", i)
                    for i in range(50)]
        score = score_pr([], findings)
        self.assertLessEqual(score.points, 10)


class TestLabels(unittest.TestCase):
    def labels_for(self, text):
        files = parse_unified_diff(text)
        findings = run_checks(files, Config())
        return suggest_labels(files, findings, Config())

    def test_size_labels(self):
        self.assertIn("size/S", self.labels_for(make_diff("a.md", 5)))
        self.assertIn("size/M", self.labels_for(make_diff("a.md", 100)))
        self.assertIn("size/L", self.labels_for(make_diff("a.md", 300)))
        self.assertIn("size/XL", self.labels_for(make_diff("a.md", 600)))

    def test_needs_tests_and_security(self):
        text = make_diff("src/a.py", 1).replace(
            "line0 = 0", 'token = "abcdefgh12345678"')
        labels = self.labels_for(text)
        self.assertIn("needs-tests", labels)
        self.assertIn("security-review", labels)

    def test_docs_dependencies_ci(self):
        self.assertIn("documentation", self.labels_for(make_diff("README.md", 2)))
        self.assertIn("dependencies",
                      self.labels_for(make_diff("requirements.txt", 2)))
        self.assertIn("ci", self.labels_for(
            make_diff(".github/workflows/ci.yml", 2)))


if __name__ == "__main__":
    unittest.main()
