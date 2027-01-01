import unittest
from itertools import combinations

from reviewhawk.checks import Finding, run_checks
from reviewhawk.config import Config
from reviewhawk.diff import parse_unified_diff
from reviewhawk.labels import suggest_labels
from reviewhawk.scoring import score_pr


def make_diff(path, n_added):
    body = "".join(f"+line{i} = {i}\n" for i in range(n_added))
    return (
        f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
        f"@@ -0,0 +1,{n_added} @@\n" + body
    )


class TestScoring(unittest.TestCase):
    def test_every_combination_of_documented_weights(self):
        weights = {
            "possible-secret": 40,
            "deleted-tests": 25,
            "missing-tests": 15,
            "large-pr": 15,
            "debug-print": 10,
            "binary-file": 5,
            "todo-marker": 3,
            "long-line": 1,
        }
        files = parse_unified_diff(make_diff("a.py", 1))
        for length in range(len(weights) + 1):
            for ids in combinations(weights, length):
                with self.subTest(checks=ids):
                    findings = [Finding(check, "info", "a.py", "") for check in ids]
                    score = score_pr(files, findings)
                    expected = sum(weights[check] for check in ids)
                    self.assertEqual(score.points, expected)
                    self.assertEqual(sum(f.points for f in score.per_file), expected)
                    self.assertEqual(len(score.reasons), len(ids))
                    level = "high" if expected >= 50 else "medium" if expected >= 20 else "low"
                    self.assertEqual(score.level, level)

    def test_low_severity_caps_do_not_limit_high_severity_findings(self):
        ids = ("todo-marker", "long-line", "debug-print", "possible-secret", "deleted-tests")
        findings = [Finding(check, "info", "a.py", "") for _ in range(20) for check in ids]
        score = score_pr([], findings)
        self.assertEqual(score.points, 9 + 10 + 30 + 20 * (40 + 25))
        self.assertEqual(len(score.reasons), 3 + 10 + 3 + 20 * 2)

    def test_boundaries_and_pr_scoped_reasons(self):
        for points, level in ((19, "low"), (20, "medium"), (49, "medium"), (50, "high")):
            with self.subTest(points=points):
                findings = [Finding("binary-file", "info", "x", "")] * (points // 5)
                findings += [Finding("long-line", "info", "x", "")] * (points % 5)
                score = score_pr([], findings)
                self.assertEqual((score.points, score.level), (points, level))
                self.assertEqual(len(score.reasons), len(findings))
                self.assertFalse(score.per_file)

    def test_caps_are_shared_across_files_and_ties_are_stable(self):
        files = parse_unified_diff(make_diff("z.py", 1) + make_diff("a.py", 1))
        findings = [
            Finding("debug-print", "warning", name, "", i)
            for i, name in enumerate(("z.py", "a.py", "z.py", "a.py"), 1)
        ]
        findings.append(Finding("binary-file", "info", "a.py", ""))
        findings.append(Finding("binary-file", "info", "a.py", ""))
        score = score_pr(files, findings)
        self.assertEqual([(f.path, f.points) for f in score.per_file], [("z.py", 20), ("a.py", 20)])
        self.assertEqual(score.points, 40)
        self.assertEqual(len(score.reasons), 5)

    def test_clean_pr_low_risk(self):
        files = parse_unified_diff(make_diff("README.md", 3))
        score = score_pr(files, run_checks(files, Config()))
        self.assertEqual(score.level, "low")
        self.assertEqual(score.points, 0)

    def test_secret_raises_risk(self):
        text = make_diff("src/a.py", 1).replace("line0 = 0", 'password = "hunter2hunter2"')
        files = parse_unified_diff(text)
        score = score_pr(files, run_checks(files, Config()))
        self.assertGreaterEqual(score.points, 40)
        self.assertIn(score.level, ("medium", "high"))
        self.assertTrue(any("possible-secret" in r for r in score.reasons))
        self.assertEqual(score.per_file[0].path, "src/a.py")

    def test_repeated_findings_capped(self):
        findings = [Finding("long-line", "info", "a.py", "x", i) for i in range(50)]
        score = score_pr([], findings)
        self.assertLessEqual(score.points, 10)


class TestLabels(unittest.TestCase):
    def labels_for(self, text):
        files = parse_unified_diff(text)
        findings = run_checks(files, Config())
        return suggest_labels(files, findings, Config())

    def test_size_labels(self):
        for lines, size in ((49, "S"), (50, "M"), (199, "M"), (200, "L"), (499, "L"), (500, "XL")):
            with self.subTest(lines=lines):
                self.assertEqual(
                    self.labels_for(make_diff("a.md", lines)), ["size/" + size, "documentation"]
                )

    def test_needs_tests_and_security(self):
        text = make_diff("src/a.py", 1).replace("line0 = 0", 'token = "abcdefgh12345678"')
        labels = self.labels_for(text)
        self.assertIn("needs-tests", labels)
        self.assertIn("security-review", labels)

    def test_docs_dependencies_ci(self):
        self.assertIn("documentation", self.labels_for(make_diff("README.md", 2)))
        for name in (
            "requirements.txt",
            "requirements-dev.txt",
            "backend/uv.lock",
            "pnpm-lock.yaml",
        ):
            with self.subTest(name=name):
                self.assertEqual(self.labels_for(make_diff(name, 2)), ["size/S", "dependencies"])
        self.assertIn("ci", self.labels_for(make_diff(".github/workflows/ci.yml", 2)))


if __name__ == "__main__":
    unittest.main()
