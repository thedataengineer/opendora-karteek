import json
import subprocess
import sys
import unittest
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from alignment import write_backstage
from follow_up import attach
from spec_sprint import markdown, reports

HERE = Path(__file__).parent
CUTOFF = datetime(2026, 7, 20, tzinfo=timezone.utc)
ENTITY = "component:default/demo"


class FollowUpTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = HERE / "follow_up.sprint.example.json"
        self.mapping = json.loads((HERE / "follow_up.example.json").read_text())
        self.feed = json.loads((HERE / "delivery.example.json").read_text())

    def summary(self, mapping=None, *, cutoff=CUTOFF, days=14, feed=None, snapshot=None):
        rows = reports([snapshot or self.snapshot], as_of=cutoff)
        attach(rows, [mapping or self.mapping], cutoff=cutoff, days=days, feed=feed)
        return rows[0]["follow_up"]

    def test_fourteen_day_window(self):
        self.assertEqual(self.summary(), {
            "window_days": 14, "cutoff": CUTOFF.isoformat(), "eligible": 3, "delivered": 1,
            "missed": 1, "late": 1, "unknown": 1, "immature": 1, "confirmed_pct": 33.3,
            "lower_bound": True, "median_hours": 48.0, "sample": 1,
        })

    def test_second_deployment_adds_no_credit(self):
        second = deepcopy(self.mapping["links"][0])
        second["trace"] = "synthetic-1b"
        second["deployment"].update(id="deployment:synthetic-1b", finished_at="2026-07-05T10:00:00Z",
                                    known_at="2026-07-05T10:05:00Z")
        self.mapping["links"] += [second, deepcopy(self.mapping["links"][0])]
        summary = self.summary()
        self.assertEqual((summary["delivered"], summary["median_hours"], summary["sample"]), (1, 48.0, 1))

    def test_evidence_that_cannot_confirm_a_delivery(self):
        changes = {
            "before acceptance": {"finished_at": "2026-07-01T09:59:59Z"},
            "failed": {"status": "failed"},
            "not production": {"environment": "staging"},
            "learned later": {"known_at": "2026-07-21T00:00:00Z"},
        }
        for name, change in changes.items():
            with self.subTest(name):
                mapping = deepcopy(self.mapping)
                mapping["links"][0]["deployment"].update(change)
                summary = self.summary(mapping)
                self.assertEqual((summary["delivered"], summary["unknown"]), (0, 2))
                self.assertIsNone(summary["median_hours"])
        self.mapping["links"][0]["observed_at"] = "2026-07-21T00:00:00Z"
        self.assertEqual(self.summary()["delivered"], 0)

    def test_window_bounds_are_inclusive(self):
        deployment = self.mapping["links"][0]["deployment"]
        for finished, delivered in (("2026-07-01T10:00:00Z", 1), ("2026-07-15T10:00:00Z", 1),
                                    ("2026-07-15T10:00:01Z", 0)):
            deployment.update(finished_at=finished, known_at="2026-07-16T00:00:00Z")
            with self.subTest(finished):
                self.assertEqual(self.summary()["delivered"], delivered)

    def test_late_release_needs_complete_observation(self):
        self.mapping["observations"] = []
        summary = self.summary()
        self.assertEqual((summary["missed"], summary["unknown"]), (0, 2))
        self.mapping["observations"] = [{
            "sprint": "SS-20", "request": "REQ-3", "complete_through": "2026-07-18T00:00:00Z",
            "citation": "audit/3", "observed_at": "2026-07-18T00:00:00Z"}]
        summary = self.summary()
        self.assertEqual((summary["missed"], summary["late"], summary["unknown"]), (1, 0, 1))

    def test_conflicts_stop_the_report(self):
        def relabel(mapping, **change):
            mapping["links"][1].update(change)

        for name, change in {
            "trace": lambda m: relabel(m, trace=m["links"][0]["trace"]),
            "specification": lambda m: m["links"].append(dict(m["links"][0], spec="spec:other", trace="other")),
            "deployment": lambda m: m["links"][1]["deployment"].update(id=m["links"][0]["deployment"]["id"]),
            "attempt": lambda m: relabel(m, request="REQ-404"),
            "unknown field": lambda m: relabel(m, title="Looks similar"),
            "chronology": lambda m: m["links"][0]["deployment"].update(known_at="2026-07-01T00:00:00Z"),
            "component": lambda m: m.update(entity_ref="component:other/demo"),
            "project": lambda m: m.update(project="other"),
            "version": lambda m: m.update(version=2),
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                mapping = deepcopy(self.mapping)
                change(mapping)
                self.summary(mapping)
        with self.assertRaisesRegex(ValueError, "window"):
            self.summary(days=0)

    def test_delivery_feed_must_agree_on_the_trace(self):
        self.feed[0]["trace"] = "synthetic-1"
        with self.assertRaisesRegex(ValueError, "delivery feed"):
            self.summary(feed=self.feed)
        self.feed[0]["release"][1] = "spec:synthetic-1"
        self.feed[0]["release"][5] = "deployment:synthetic-1"
        self.assertEqual(self.summary(feed=self.feed)["delivered"], 1)

    def test_return_cancels_credit_and_zero_denominator_is_null(self):
        with TemporaryDirectory() as folder:
            data = json.loads(self.snapshot.read_text())
            for item in data["items"]:
                item["returned"] = "2026-07-19T12:00:00Z"
            path = Path(folder) / "sprint.json"
            path.write_text(json.dumps(data))
            summary = self.summary(snapshot=path)
        self.assertEqual((summary["eligible"], summary["immature"]), (0, 0))
        self.assertIsNone(summary["confirmed_pct"])
        self.assertIsNone(summary["median_hours"])

    def test_report_stays_aggregate_and_optional(self):
        rows = reports([self.snapshot], as_of=CUTOFF)
        self.assertNotIn("Production follow-up", "\n".join(markdown(rows)))
        with TemporaryDirectory() as folder:
            write_backstage(Path(folder), rows)
            self.assertNotIn("follow_up", (Path(folder) / "demo.json").read_text())
        attach(rows, [self.mapping], cutoff=CUTOFF, days=14)
        self.assertIn("≥ 33.3% (1/3)", "\n".join(markdown(rows)))
        with TemporaryDirectory() as folder:
            write_backstage(Path(folder), rows)
            text = (Path(folder) / "demo.json").read_text()
            self.assertEqual(json.loads(text)["sprints"][0]["follow_up"]["delivered"], 1)
            for private in ("REQ-1", "synthetic-1", "tracker/1"):
                self.assertNotIn(private, text)

    def test_command_line_and_original_sample(self):
        run = [sys.executable, "-B", str(HERE / "spec_sprint.py"), "--json"]
        result = json.loads(subprocess.check_output(
            run + [str(self.snapshot), "--releases", str(HERE / "follow_up.example.json"),
                   "--as-of", CUTOFF.isoformat()]))
        self.assertEqual(result[0]["follow_up"]["confirmed_pct"], 33.3)
        sample = json.loads(subprocess.check_output(run + [str(HERE / "spec_sprint.example.json")]))[0]
        self.assertEqual((sample["accepted_per_40h"], sample["rework_pct"], sample["return_pct"]), (2.0, 20.0, 50.0))
        self.assertNotIn("follow_up", sample)


if __name__ == "__main__":
    unittest.main()
