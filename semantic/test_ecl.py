import json
import unittest
from pathlib import Path

from ecl import Graph
from skg import project_graph
from spec_sprint import reports

HERE = Path(__file__).parent
NOW = "2026-06-15T10:00:00Z"


class ECLTest(unittest.TestCase):
    def setUp(self):
        self.rows = reports([HERE / "spec_sprint.example.json"])
        self.graph = project_graph(self.rows, NOW)

    def test_sprint_evidence(self):
        anchor = "component:default/demo"
        result = self.graph.query("failed_checks", anchor, as_of=NOW, version=1)
        self.assertEqual(len(result["results"]), 1)
        self.assertEqual(result["results"][0]["path"][-1]["citation"],
                         "opendora:sprint:demo:SS-12#/reviews/A03")
        before = self.graph.query("failed_checks", anchor, as_of="2026-06-07T10:00:00Z")
        self.assertFalse(before["results"])
        output = self.graph.query("spec_productivity", anchor, as_of=NOW)
        self.assertEqual(output["results"][0]["path"][0]["observations"]["accepted_per_40h"], 2)
        with self.assertRaises(ValueError):
            self.graph.query("failed_checks", anchor, as_of=NOW, version=2)
        with self.assertRaises(ValueError):
            self.graph.query("failed_checks", "component:private/demo", as_of=NOW)

    def test_four_ontologies_and_chart_specific_queries(self):
        trace = self.graph.query("spec_review", "opendora:persona:product-owner", as_of=NOW)
        self.assertEqual(len(trace["results"][0]["path"]), 4)
        graph = self.graph.export()
        self.assertEqual(set(graph["ontologies"]), {"functional", "design", "architecture", "code"})
        paths = self.graph.query("metric_lineage", "opendora:metric:df", as_of=NOW)["results"]
        self.assertEqual(len(paths), 8)
        for item in paths:
            if item["id"].endswith("average.sql"):
                self.assertEqual(item["path"][0]["to"], "opendora:chart:df_average")

    def test_incident_replay(self):
        facts = json.loads((HERE / "crosswalk.example.json").read_text())
        for fact in facts:
            self.graph.add(**fact)
        self.graph.add(**{**facts[-1], "target": ["Persona", "late"], "known_at": NOW})
        self.graph.add(**{**facts[-1], "target": ["Persona", "expired"],
                          "valid_to": "2026-06-10T08:00:00Z"})
        answer = self.graph.query("incident_blast_radius", "alert:demo:42", as_of=NOW)
        self.assertEqual([r["id"] for r in answer["results"]], ["persona:demo:buyer"])
        self.assertEqual(len(answer["results"][0]["path"]), 4)

    def test_rejects_incompatible_edges(self):
        fact = json.loads((HERE / "crosswalk.example.json").read_text())[0]
        for change in ({"relation": "UNKNOWN"}, {"owner": ""}, {"confidence": 2},
                       {"valid_to": fact["valid_from"]}):
            with self.assertRaises(ValueError):
                Graph().add(**{**fact, **change})
