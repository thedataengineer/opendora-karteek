import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spec_sprint import markdown, measure, reports

EXAMPLE = Path(__file__).with_name("spec_sprint.example.json")


class SpecSprintTest(unittest.TestCase):
    def setUp(self):
        self.sprint = json.loads(EXAMPLE.read_text())
        self.items = self.sprint["items"]

    def test_cohort_and_late_return(self):
        row = measure(self.sprint)
        self.assertEqual(row["selected"], 3)
        self.assertEqual(row["impact_coverage_pct"], 66.7)
        self.assertEqual(row["readiness_pct"], 66.7)
        self.assertEqual(row["handoff_pct"], 66.7)
        self.assertEqual(row["median_handoff_hours"], 16)
        self.assertEqual(row["return_pct"], 50)
        self.assertEqual(row["returned_ids"], ["CR-2"])
        self.assertIn("architecture", row["missing_evidence"]["CR-3"])
        self.assertIn("CR-3 needs impact_report", "\n".join(markdown([row])))

    def test_review_and_handoff_are_separate(self):
        del self.items[0]["handoff"]
        del self.items[0]["accepted"]
        self.items[2]["impact_report"] = "report"
        row = measure(self.sprint)
        self.assertEqual(row["analyzed"], 3)
        self.assertEqual(row["ready"], 2)
        self.assertEqual(row["awaiting_handoff"], ["CR-1"])
        self.assertEqual(row["handed_off"], 1)

    def test_missing_denominators(self):
        self.items.clear()
        row = measure(self.sprint)
        for key in ("impact_coverage_pct", "readiness_pct", "handoff_pct",
                    "return_pct", "median_handoff_hours"):
            self.assertIsNone(row[key])
        self.assertEqual(row["accepted_per_40h"], 0)
        self.assertIn("No sprint snapshots", "\n".join(markdown([])))

    def test_time_zone_and_zero_elapsed(self):
        self.items[0]["handoff"] = "2026-06-01T05:00:00-04:00"
        del self.items[1:]
        self.assertEqual(measure(self.sprint)["median_handoff_hours"], 0)

    def test_invalid_records(self):
        for change in [
            {"id": "CR-2"}, {"handoff": self.sprint["end"]}, {"approvals": {}},
            {"impact_report": " "}, {"selected": "2026-06-01T09:00:00"},
            {"returned": self.sprint["start"]}, {"handoff": "2026-05-31T08:00:00Z"},
            {"handof": "typo"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                measure({**self.sprint, "items": [{**self.items[0], **change}, self.items[1]]})

    def test_no_return_without_handoff(self):
        del self.items[1]["handoff"]
        with self.assertRaisesRegex(ValueError, "without handoff"):
            measure(self.sprint)

    def test_productivity_includes_all_effort(self):
        row = measure(self.sprint)
        self.assertEqual(row["accepted_ids"], ["CR-1"])
        self.assertEqual(row["accepted_per_40h"], 2)
        self.assertEqual(row["rework_pct"], 20)
        self.sprint["person_hours"] = 40
        self.assertEqual(measure(self.sprint)["accepted_per_40h"], 1)

    def test_pending_is_not_acceptance(self):
        del self.items[0]["accepted"]
        row = measure(self.sprint)
        self.assertEqual(row["pending_ids"], ["CR-1"])
        self.assertIsNone(row["accepted_per_40h"])
        self.assertIn("pending implementation decision", "\n".join(markdown([row])))

    def test_legacy_snapshot_has_no_implied_hours(self):
        del self.sprint["person_hours"], self.sprint["rework_hours"]
        row = measure(self.sprint)
        self.assertIsNone(row["accepted_per_40h"])
        self.assertIsNone(row["rework_pct"])

    def test_later_return_revokes_credit(self):
        self.items[0]["returned"] = "2026-06-07T09:00:00Z"
        row = measure(self.sprint)
        self.assertEqual(row["accepted_per_40h"], 0)
        self.assertEqual(row["returned"], 2)

    def test_invalid_effort(self):
        for change in [{"person_hours": x} for x in [0, -1, True, "20", float("inf")]] + [
            {"rework_hours": 21}, {"rework_hours": -1}, {"rework_hours": True}
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                measure({**self.sprint, **change})

    def test_acceptance_requires_handoff_and_event_order(self):
        for index, date in [(0, self.sprint["start"]), (1, "2026-06-06T12:00:00Z"),
                            (2, self.sprint["end"])]:
            with self.subTest(index=index), self.assertRaises(ValueError):
                items = self.items.copy()
                items[index] = {**items[index], "accepted": date}
                measure({**self.sprint, "items": items})

    def test_duplicate_credit_across_sprints(self):
        with TemporaryDirectory() as folder:
            other = Path(folder) / "next.json"
            other.write_text(json.dumps({**self.sprint, "sprint": "SS-13"}))
            with self.assertRaisesRegex(ValueError, "already accepted"):
                reports([EXAMPLE, other])

    def test_duplicate_snapshot(self):
        with self.assertRaisesRegex(ValueError, "duplicate project"):
            reports([EXAMPLE, EXAMPLE])
