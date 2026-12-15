import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from alignment import write_backstage
from compare import compare, summary
from spec_sprint import reports

HERE = Path(__file__).parent
EXAMPLE = HERE / "comparison.example"
NAMES = ("ss-31", "ss-32", "ss-33")


class CompareTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.sprints = {n: json.loads((EXAMPLE / f"{n}.json").read_text()) for n in NAMES}
        self.config = json.loads((EXAMPLE / "comparison.json").read_text())
        self.releases = json.loads((EXAMPLE / "releases.json").read_text())

    def run_compare(self, releases=True):
        paths = []
        for name, data in self.sprints.items():
            paths.append(self.root / f"{name}.json")
            paths[-1].write_text(json.dumps(data))
        return compare(paths, self.config, releases=self.releases if releases else None)

    def measures(self, **options):
        return {m["id"]: m for m in self.run_compare(**options)["measures"]}

    def test_rates_pool_totals(self):
        rate = self.measures()["productivity"]
        self.assertEqual((rate["baseline"]["value"], rate["baseline"]["numerator"], rate["baseline"]["denominator"]),
                         (2, 5, 100))
        self.assertEqual((rate["comparison"]["value"], rate["change"], rate["relative_pct"]), (2.4, 0.4, 20))

    def test_zero_baseline_has_no_relative_change(self):
        for name in ("ss-31", "ss-32"):
            for item in self.sprints[name]["items"]:
                item.pop("accepted", None)
                item["returned"] = self.sprints[name]["end"]
        rate = self.measures(releases=False)["productivity"]
        self.assertEqual((rate["baseline"]["value"], rate["change"], rate["relative_pct"]), (0, 2.4, None))

    def test_rework_rises_in_points(self):
        rework = self.measures()["rework"]
        self.assertEqual((rework["baseline"]["value"], rework["comparison"]["value"], rework["change"]), (10, 25, 15))
        self.assertIsNone(rework["relative_pct"])
        del self.sprints["ss-31"]["rework_hours"]
        rework = self.measures()["rework"]
        self.assertIsNone(rework["baseline"]["value"])
        self.assertIsNone(rework["change"])
        self.assertIn("1 of 2 sprints", rework["baseline"]["missing"])

    def test_pending_handoff_suppresses_productivity_only(self):
        del self.sprints["ss-33"]["items"][0]["accepted"]
        result = self.run_compare(releases=False)
        rate, rework = result["measures"][:2]
        self.assertEqual((rate["baseline"]["value"], rate["comparison"]["value"], rate["change"]), (2, None, None))
        self.assertIn("1 pending", rate["comparison"]["missing"])
        self.assertEqual(rework["change"], 15)
        self.assertFalse(result["comparable"])

    def test_missing_effort(self):
        for field in ("person_hours", "rework_hours"):
            del self.sprints["ss-33"][field]
        rate = self.measures()["productivity"]
        self.assertIsNone(rate["comparison"]["value"])
        self.assertIsNone(rate["change"])

    def test_delivery_pools_requests(self):
        result = self.measures()
        share, hours = result["delivery_share"], result["delivery_hours"]
        self.assertEqual((share["baseline"]["value"], share["comparison"]["value"], share["change"]), (80, 50, -30))
        self.assertEqual((hours["baseline"]["value"], hours["baseline"]["sample"]), (60, 4))
        self.assertEqual((hours["comparison"]["value"], hours["comparison"]["sample"]), (36, 3))
        self.releases["observations"] = []
        share = self.measures()["delivery_share"]
        self.assertIn("at least", share["baseline"]["missing"])
        self.assertIsNone(share["change"])
        self.assertIsNone(self.measures(releases=False)["delivery_share"]["baseline"]["value"])

    def test_operations_and_outcomes_stay_separate(self):
        result = self.run_compare()
        self.assertEqual([(o["id"], o["change"]) for o in result["operations"]],
                         [("df", 1), ("mltc", None), ("cfr", 0.1), ("mttr", None)])
        measured, unknown = result["outcomes"]
        self.assertEqual((measured["change"], measured["assessment"]), (2.5, "improved"))
        self.assertEqual((unknown["change"], unknown["assessment"]), (None, "unknown"))
        self.config["outcomes"][0]["direction"] = "decrease"
        self.assertEqual(self.run_compare()["outcomes"][0]["assessment"], "worsened")
        self.config["outcomes"][0]["comparison"]["observed_at"] = "2026-07-07T00:00:00Z"
        self.assertEqual(self.run_compare()["outcomes"][0]["assessment"], "unknown")
        self.config["outcomes"][0]["evidence"] = None
        self.assertIsNone(self.run_compare()["outcomes"][0]["baseline"])

    def test_unreviewed_cohort_has_no_alignment_change(self):
        review = self.measures()["review_1"]
        self.assertEqual((review["baseline"]["value"], review["baseline"]["missing"], review["change"]),
                         (0, "no verified decisions", None))

    def test_incomparable_cohorts_are_explained(self):
        self.assertEqual((self.run_compare()["comparable"], self.run_compare()["reasons"]), (True, []))
        self.config["comparison"]["work_mix"] = {"defect": 8}
        self.config["follow_up_days"] = 30
        result = self.run_compare()
        self.assertFalse(result["comparable"])
        self.assertIn("work mix", " ".join(result["reasons"]))
        self.assertIn("follow-up", " ".join(result["reasons"]))
        self.assertIn("Not comparable", "\n".join(summary(result)))

    def test_invalid_cohorts(self):
        for name, change in {
            "overlap": lambda c, s: c["comparison"].update(start="2026-05-30T00:00:00Z"),
            "outside": lambda c, s: c["baseline"].update(end="2026-05-12T00:00:00Z"),
            "shared sprint": lambda c, s: c["comparison"]["sprints"].append("SS-31"),
            "omitted sprint": lambda c, s: c["baseline"].update(sprints=["SS-31"]),
            "unknown sprint": lambda c, s: c["baseline"]["sprints"].append("SS-99"),
            "duplicate acceptance": lambda c, s: s["ss-33"]["items"][0].update(id="SS-31-R1"),
            "other component": lambda c, s: c.update(entity_ref="component:other/demo"),
            "work mix total": lambda c, s: c["baseline"]["work_mix"].update(feature=9),
            "unit change": lambda c, s: c["comparison"]["operations"]["df"].update(unit="per day"),
            "unknown metric": lambda c, s: c["baseline"]["operations"].update(velocity=c["baseline"]["operations"]["df"]),
            "individual": lambda c, s: c.update(person="someone"),
            "direction": lambda c, s: c["outcomes"][0].update(direction="up"),
            "future cutoff": lambda c, s: c.update(cutoff="2099-01-01T00:00:00Z"),
        }.items():
            self.setUp()
            change(self.config, self.sprints)
            with self.subTest(name), self.assertRaises(ValueError):
                self.run_compare(releases=False)

    def test_backstage_contract_and_command_line(self):
        output = subprocess.check_output([
            sys.executable, "-B", str(HERE / "compare.py"), str(EXAMPLE / "comparison.json"),
            *(str(EXAMPLE / f"{n}.json") for n in NAMES), "--releases", str(EXAMPLE / "releases.json"),
            "--json", "--backstage-dir", str(self.root / "out")])
        text = (self.root / "out/demo.json").read_text()
        fixture = HERE.parent / "backstage-plugin/plugins/open-dora/testing/comparison-report.json"
        self.assertEqual(json.loads(text), json.loads(fixture.read_text()))
        self.assertEqual(json.loads(text)["comparison"], json.loads(output))
        self.assertNotIn("SS-31-R1", text)
        rows = reports([EXAMPLE / f"{n}.json" for n in NAMES])
        write_backstage(self.root / "plain", rows)
        self.assertNotIn("comparison", json.loads((self.root / "plain/demo.json").read_text()))


if __name__ == "__main__":
    unittest.main()
