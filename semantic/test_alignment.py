import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from alignment import CHECKS, alignment, write_backstage
from spec_sprint import markdown, reports

HERE = Path(__file__).resolve().parents[1]
EXAMPLE = Path(__file__).with_name("spec_sprint.example.json")


class AlignmentTest(unittest.TestCase):
    def test_missing_and_failed_are_distinct(self):
        rows = reports([EXAMPLE])
        web, atlas, lifecycle = rows[0]["alignment"]
        self.assertEqual(web["counts"], {"pass": 0, "fail": 1, "na": 0, "missing": 9})
        self.assertEqual(web["score"], 0)
        self.assertEqual(atlas["score"], 0)
        self.assertEqual(lifecycle["score"], 0)
        self.assertIn("A03", "\n".join(markdown(rows)))

    def test_no_evidence_and_all_excluded(self):
        for group in alignment({}):
            self.assertEqual(group["score"], 0)
            self.assertEqual(group["counts"]["missing"], group["applicable"])
        exclusions = {
            code: {"status": "na", "reason": "out of scope", "reviewer": "audit", "evidence": "scope"}
            for checks in CHECKS.values() for code in checks
        }
        for group in alignment(exclusions, set(exclusions)):
            self.assertIsNone(group["score"])
            self.assertEqual(group["applicable"], 0)

    def test_invalid_reviews(self):
        review = {"status": "pass", "reviewer": "audit", "evidence": "test report"}
        for invalid in [[], {"A11": review}, {"A01": None}, {"A01": {**review, "status": "na"}},
                        {"A01": {**review, "evidence": " "}}, {"A01": {**review, "status": "ok"}},
                        {"A01": {**review, "reviewer": ""}}]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                alignment(invalid)

    def test_duplicate_check_is_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.json"
            path.write_text('{"reviews":{"A01":{},"A01":{}}}')
            with self.assertRaisesRegex(ValueError, "duplicate"):
                reports([path])

    def test_backstage_contract(self):
        fixture = HERE / "backstage-plugin/plugins/open-dora/testing/semantic-report.json"
        with TemporaryDirectory() as folder:
            write_backstage(Path(folder), reports([EXAMPLE]))
            self.assertEqual(json.loads((Path(folder) / "demo.json").read_text()),
                             json.loads(fixture.read_text()))

    def test_project_isolation_and_redaction(self):
        row = reports([EXAMPLE])[0]
        with TemporaryDirectory() as folder:
            directory = Path(folder)
            write_backstage(directory, [row, {**row, "sprint": "SS-13"},
                                        {**row, "project": "other", "sprint": "private"}])
            raw = (directory / "demo.json").read_text()
            report = json.loads(raw)
            self.assertEqual(report["project"], "demo")
            self.assertEqual([s["sprint"] for s in report["sprints"]], ["SS-13", "SS-12"])
            for sensitive in ("private", "demo-reviewer", "demo/access-tests", "CR-1", "CR-2", "CR-3"):
                self.assertNotIn(sensitive, raw)
            with self.assertRaisesRegex(ValueError, "empty directory"):
                write_backstage(directory, [row])
