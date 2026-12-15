import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

from traceability import audit, summary

HERE = Path(__file__).parent
CUTOFF = "2026-06-12T09:11:00Z"
ENTITY = "component:default/demo"


class TraceabilityTest(unittest.TestCase):
    def setUp(self):
        self.feed, self.inventory, self.evidence = (
            json.loads((HERE / name).read_text()) for name in
            ("delivery.example.json", "inventory.example.json", "evidence.example.json"))

    def run_audit(self, **change):
        values = dict(inventory=self.inventory, feed=self.feed, evidence=self.evidence, as_of=CUTOFF)
        return audit(**{**values, **change})

    def gaps(self, result):
        return {g["item"]: (g["relation"], g["ontology"], g["reason"]) for g in result["gaps"]}

    def test_four_expected_items(self):
        result = self.run_audit()
        self.assertEqual((result["expected"], result["complete"], result["coverage_pct"]), (4, 2, 50.0))
        self.assertEqual(self.gaps(result), {
            "item-3": ("DESIGNED_AS", "design", "absent"),
            "item-4": ("SPECIFIED_BY", "functional", "unlinked"),
        })
        self.assertEqual({k: v["gaps"] for k, v in result["ontologies"].items()},
                         {"functional": 1, "design": 1, "architecture": 0, "code": 0})
        self.assertEqual(result["ontologies"]["design"]["owner"], "UX designer")
        self.assertEqual(result["deployment"], {"linked": 2, "complete": 2})
        self.assertEqual(result, self.run_audit(feed=self.feed[::-1], evidence=self.evidence[::-1]))
        self.assertIn("2/4 complete (50.0%)", "\n".join(summary(result)))

    def test_unknown_denominator(self):
        result = self.run_audit(inventory=None, component=ENTITY)
        self.assertEqual(result["status"], "coverage_unknown")
        self.assertEqual((result["expected"], result["coverage_pct"], result["observed_paths"]), (None, None, 2))
        self.assertIn("unknown", "\n".join(summary(result)))
        self.inventory["items"] = []
        self.assertIsNone(self.run_audit()["coverage_pct"])

    def test_repair_changes_coverage(self):
        fact = dict(self.evidence[0], citation="design/3")
        chain = [("Specification", "spec:filter"), ("Page", "page:catalog"), ("Service", ENTITY),
                 ("Module", "module:demo:catalog")]
        for source, relation, target in zip(chain, ("DESIGNED_AS", "SERVED_BY", "IMPLEMENTED_BY"), chain[1:]):
            self.evidence.append(dict(fact, source=source, relation=relation, target=target))
        result = self.run_audit()
        self.assertEqual((result["complete"], result["coverage_pct"]), (3, 75.0))
        # The repaired trace has no deployment of its own and cannot borrow one.
        self.assertEqual(result["deployment"], {"linked": 2, "complete": 3})
        items = {i["id"]: i for i in result["items"]}
        self.assertFalse(items["item-3"]["deployment_linked"])

        for change in ({"valid_to": "2026-06-12T00:00:00Z"}, {"known_at": "2026-06-12T09:12:00Z"}):
            evidence = deepcopy(self.evidence)
            evidence[1].update(change)
            with self.subTest(change):
                result = self.run_audit(evidence=evidence)
                self.assertEqual(result["complete"], 2)
                self.assertEqual(self.gaps(result)["item-3"],
                                 ("DESIGNED_AS", "design", "expired" if "valid_to" in change else "absent"))

    def test_releases_do_not_share_consequences(self):
        items = {i["id"]: i for i in self.run_audit()["items"]}
        self.assertTrue(items["item-1"]["impact_linked"])
        self.assertTrue(items["item-2"]["deployment_linked"])
        self.assertFalse(items["item-2"]["impact_linked"])
        self.inventory["items"][1]["trace"] = "change-42"
        result = self.run_audit()
        self.assertEqual(self.gaps(result)["item-2"][0], "SPECIFIED_BY")

    def test_multiple_paths_count_once(self):
        other = deepcopy(self.feed[0])
        other["trace"], other["release"][5] = "change-44", "deployment:44"
        other["consequence"] = None
        self.assertEqual(self.run_audit(feed=self.feed + [other])["complete"], 2)

    def test_identical_labels_in_another_component(self):
        other = [dict(deepcopy(row), entity_ref="component:other/demo", github="other/demo",
                      devlake="other", skg="service:other") for row in self.feed]
        for row in other:
            row["release"][3] = "service:other"
        mine = self.run_audit()
        self.assertEqual(self.run_audit(feed=self.feed + other), mine)
        result = self.run_audit(feed=other, evidence=None)
        self.assertEqual((result["complete"], result["deployment"]["linked"]), (0, 0))
        self.assertNotIn("other", json.dumps(result))

    def test_invalid_import_is_not_a_gap(self):
        reversed_edge = dict(self.evidence[0], source=self.evidence[0]["target"], target=self.evidence[0]["source"])
        unscoped = {k: v for k, v in self.evidence[0].items() if k != "trace"}
        stray = dict(self.evidence[0], source=["Page", "page:catalog"], relation="SERVED_BY",
                     target=["Service", "component:other/demo"])
        for name, change in {"direction": {"evidence": [reversed_edge]}, "trace": {"evidence": [unscoped]},
                             "service": {"evidence": [stray]},
                             "feed": {"feed": [dict(self.feed[0], owner="")]}}.items():
            with self.subTest(name):
                result = self.run_audit(**change)
                self.assertEqual(result["status"], "invalid_input")
                self.assertEqual(len(result["rejected"]), 1)
                self.assertEqual((result["coverage_pct"], result["items"], result["gaps"]), (None, [], []))

    def test_request_mapping_supplies_the_specification(self):
        mapping = json.loads((HERE / "follow_up.example.json").read_text())
        link = mapping["links"][0]
        link.update(spec="spec:search", trace="change-42", observed_at="2026-06-12T09:00:00Z")
        self.inventory["items"] = [{"id": "REQ-1", "sprint": "SS-20", "request": "REQ-1"}]
        self.assertEqual(self.gaps(self.run_audit())["REQ-1"][2], "unlinked")
        self.assertEqual(self.run_audit(releases=mapping)["complete"], 1)
        link["observed_at"] = "2026-06-12T10:00:00Z"
        self.assertEqual(self.run_audit(releases=mapping)["complete"], 0)

    def test_command_line(self):
        command = [sys.executable, "-B", str(HERE / "traceability.py"), "--inventory",
                   str(HERE / "inventory.example.json"), "--feed", str(HERE / "delivery.example.json"),
                   "--evidence", str(HERE / "evidence.example.json"), "--as-of", CUTOFF]
        self.assertIn("2/4 complete", subprocess.check_output(command, text=True))
        self.assertEqual(json.loads(subprocess.check_output(command + ["--json"])), self.run_audit())


if __name__ == "__main__":
    unittest.main()
