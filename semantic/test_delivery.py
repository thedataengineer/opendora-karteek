import json
import os
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from alignment import write_backstage
from delivery import add_deliveries, explore, fetch, require_fresh
from ecl import Graph
from skg import project_graph
from spec_sprint import reports

HERE = Path(__file__).parent
NOW = "2026-06-12T09:11:00Z"
LATER = "2026-06-13T09:00:00Z"
ENTITY = "component:default/demo"


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        self.rows = reports([HERE / "spec_sprint.example.json"])
        self.feed = json.loads((HERE / "delivery.example.json").read_text())
        self.graph = project_graph(self.rows, NOW)
        add_deliveries(self.graph, self.feed, NOW)

    def test_identity_and_archive_round_trip(self):
        restored = Graph.restore(json.loads(json.dumps(self.graph.export())))
        for alias in [ENTITY, "github:Example/Demo", "devlake:demo-platform", "skg:service:demo"]:
            self.assertEqual(restored.resolve(alias), ENTITY)
            self.assertEqual(restored.query("spec_productivity", alias, as_of=NOW)["anchor"], ENTITY)
            self.assertEqual(len(restored.query("failed_checks", alias, as_of=NOW)["results"]), 1)

    def test_shared_page_service_and_module_do_not_transfer_incidents(self):
        context = explore(self.graph, ENTITY, NOW)
        paths = {p["trace"]: p for p in context["paths"]}
        self.assertEqual(len(context["paths"]), 2)
        self.assertEqual(len(paths["change-42"]["steps"]), 7)
        self.assertEqual(paths["change-43"]["nodes"][-1]["id"], "deployment:43")
        self.assertEqual(paths["change-42"]["nodes"][-1]["id"], "impact:search-unavailable")
        with self.assertRaisesRegex(ValueError, "mapped"):
            self.graph.query("delivery_impact", "outcome:find-products", as_of=NOW)
        with self.assertRaisesRegex(ValueError, "unmapped"):
            explore(self.graph, "component:private/demo", NOW)

    def test_incident_time_and_freshness(self):
        before = explore(self.graph, ENTITY, "2026-06-10T09:00:00Z")
        self.assertEqual(len(before["paths"]), 1)
        self.assertEqual(before["paths"][0]["view"], "delivery_release")
        self.assertIsNone(before["refreshed_at"])
        require_fresh(explore(self.graph, ENTITY, NOW), NOW)
        with self.assertRaisesRegex(ValueError, "freshness"):
            require_fresh(explore(self.graph, ENTITY, LATER), LATER)
        result = self.graph.query("delivery_release", "outcome:find-products",
                                  component=ENTITY, as_of=LATER)
        self.assertEqual(result["governance"]["freshness"], "stale")

    def test_identity_conflicts_and_unsupported_records(self):
        for change in ({"entity_ref": "component:other/tenant"}, {"known_at": LATER},
                       {"skg": "wrong"}, {"refreshed_at": LATER}, {"github": "repo"},
                       {"owner": ""}, {"confidence": 2}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                add_deliveries(Graph(), [self.feed[0], {**self.feed[1], **change}], NOW)

    def test_multiple_impacts_do_not_duplicate_the_release(self):
        other = deepcopy(self.feed[0])
        other["consequence"]["impact"] = "impact:other"
        graph = Graph()
        add_deliveries(graph, self.feed + [other, other], NOW)
        self.assertEqual(len(explore(graph, ENTITY, NOW)["paths"]), 3)

    def test_backstage_contract(self):
        fixture = HERE.parent / "backstage-plugin/plugins/open-dora/testing/delivery-report.json"
        with TemporaryDirectory() as folder:
            write_backstage(Path(folder), self.rows, {"demo": explore(self.graph, ENTITY, NOW)})
            self.assertEqual(json.loads((Path(folder) / "demo.json").read_text()),
                             json.loads(fixture.read_text()))

    def test_connection_policy(self):
        for url in ("http://remote.example", "https://user:password@db.example", "https://db.example"):
            with patch.dict(os.environ, {"OPENDORA_SKG_URL": url}, clear=True), self.assertRaises(ValueError):
                fetch(ENTITY)

    def test_read_contract_and_scope(self):
        with patch.dict(os.environ, {"OPENDORA_SKG_URL": "http://127.0.0.1"}, clear=True), \
                patch("delivery.HTTPConnection") as connect:
            client = connect.return_value
            response = client.getresponse.return_value
            response.status = 202
            response.read.return_value = json.dumps({"data": {"fields": list(self.feed[0]),
                "values": [list(row.values()) for row in self.feed]}}).encode()
            self.assertEqual(fetch(ENTITY), self.feed)
            query = json.loads(client.request.call_args.args[2])
            self.assertEqual(query["accessMode"], "READ")
            self.assertEqual(query["parameters"], {"entity": ENTITY})
            with self.assertRaisesRegex(ValueError, "matching"):
                fetch("component:other/demo")
            response.status = 302
            with self.assertRaisesRegex(ValueError, "302"):
                fetch(ENTITY)
