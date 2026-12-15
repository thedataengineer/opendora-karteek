import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from delivery import add_deliveries, explain
from ecl import Graph

HERE = Path(__file__).parent
NOW = "2026-06-12T09:11:00Z"
ENTITY = "component:default/demo"
OTHER = "component:other/demo"


class ExplainTest(unittest.TestCase):
    def setUp(self):
        self.feed = json.loads((HERE / "delivery.example.json").read_text())
        self.graph = self.build(self.feed)

    @staticmethod
    def build(feed):
        graph = Graph()
        add_deliveries(graph, feed, NOW)
        return graph

    def explain(self, anchor="outcome:find-products", *, at=NOW, name="delivery_impact", graph=None, component=ENTITY):
        return explain(graph or self.graph, name, anchor, as_of=at, component=component)

    def test_impact_appears_when_it_was_learned(self):
        before = self.explain(at="2026-06-10T09:59:00Z")
        self.assertEqual(before["status"], "release_without_known_consequence")
        self.assertNotIn("incident:42", json.dumps(before))
        self.assertNotIn("search-unavailable", json.dumps(before))
        after = self.explain(at="2026-06-10T10:00:00Z")
        self.assertEqual(after["status"], "linked_consequence")
        edge = after["paths"][0]["edges"][-1]
        self.assertEqual((edge["valid_from"], edge["known_at"]), ("2026-06-10T08:00:00Z", "2026-06-10T10:00:00Z"))
        # The source was refreshed later. A historical answer must not reveal that.
        self.assertNotIn("2026-06-12", json.dumps([before, after]))

    def test_explanation_describes_the_query_result(self):
        output = self.explain()
        result = self.graph.query("delivery_impact", "outcome:find-products", as_of=NOW, component=ENTITY)
        self.assertEqual([e["to"] for e in output["paths"][0]["edges"]],
                         [e["to"] for e in result["results"][0]["path"]])
        self.assertEqual((output["ecl"], output["version"], output["component"], output["anchor"]),
                         ("delivery_impact", 1, ENTITY, "outcome:find-products"))
        self.assertEqual(set(output["paths"][0]["edges"][0]),
                         {"from", "relation", "to", "citation", "confidence", "valid_from", "known_at"})
        self.assertEqual(self.explain(name="delivery_release")["status"], "linked_release")
        with self.assertRaisesRegex(ValueError, "delivery"):
            self.explain(name="failed_checks")

    def test_releases_never_share_an_incident(self):
        output = self.explain("outcome:compare-products")
        self.assertEqual(output["status"], "release_without_known_consequence")
        self.assertNotIn("42", json.dumps(output))
        self.assertIn("does not show the release was incident-free", output["summary"])

    def test_one_outcome_with_two_releases(self):
        quiet = deepcopy(self.feed[0])
        quiet.update(trace="change-44", consequence=None)
        quiet["release"][5] = "deployment:44"
        output = self.explain(graph=self.build(self.feed + [quiet]))
        self.assertEqual({p["trace"]: p["status"] for p in output["paths"]},
                         {"change-42": "linked_consequence", "change-44": "release_without_known_consequence"})
        for path in output["paths"]:
            self.assertEqual(len({path["trace"]}), 1)

    def test_other_components_and_future_anchors_look_unlinked(self):
        row = deepcopy(self.feed[0])
        row.update(entity_ref=OTHER, github="other/demo", devlake="other", skg="service:other", trace="secret-7")
        row["release"] = ["outcome:secret", "spec:secret", "page:secret", "service:other", "module:secret", "deployment:7"]
        graph = self.build(self.feed + [row])
        absent, foreign, kind = (self.explain(a, graph=graph) for a in
                                 ("outcome:none", "outcome:secret", "spec:search"))
        future = self.explain("outcome:compare-products", at="2026-06-10T10:00:00Z", graph=graph)
        for output in (foreign, kind, future):
            output["anchor"], output["as_of"] = absent["anchor"], absent["as_of"]
            output["freshness"] = absent["freshness"]
            self.assertEqual(output, absent)
        self.assertEqual(absent["status"], "no_linked_release")
        with self.assertRaisesRegex(ValueError, "mapped"):
            self.explain(graph=graph, component="component:unknown/demo")

    def test_stale_source_is_separate_from_the_answer(self):
        output = self.explain(at="2026-06-13T09:00:00Z")
        self.assertEqual((output["status"], output["freshness"]), ("linked_consequence", "stale"))
        self.assertEqual(self.explain()["freshness"], "fresh")

    def test_replay_reproduces_ids_and_citations(self):
        archive = json.loads(json.dumps(self.graph.export()))
        for at in ("2026-06-10T09:59:00Z", "2026-06-10T10:00:00Z", NOW):
            self.assertEqual(self.explain(at=at, graph=Graph.restore(deepcopy(archive))), self.explain(at=at))
        archive["catalog"]["delivery_impact"]["version"] = 2
        with self.assertRaisesRegex(ValueError, "original ECL catalog"):
            Graph.restore(archive)

    def test_path_limit_fails_explicitly(self):
        rows = []
        for number in range(500):
            row = deepcopy(self.feed[0])
            row.update(trace=f"change-{number}", consequence=None)
            row["release"][5] = f"deployment:{number}"
            rows.append(row)
        graph = self.build(rows)
        self.assertEqual(len(self.explain(graph=graph, name="delivery_release")["paths"]), 500)
        extra = deepcopy(rows[0])
        extra["trace"], extra["release"][5] = "change-500", "deployment:500"
        add_deliveries(graph, [extra], NOW)
        with self.assertRaisesRegex(ValueError, "limit"):
            self.explain(graph=graph)

    def test_command_line(self):
        command = [sys.executable, "-B", str(HERE / "skg.py")]
        snapshot = ["--snapshot", str(HERE / "spec_sprint.example.json")]
        feed = ["--feed", str(HERE / "delivery.example.json")]
        query = ["--ecl", "delivery_impact", "--component", ENTITY, "--anchor", "outcome:find-products", "--as-of", NOW]
        plain = json.loads(subprocess.check_output(command + ["query"] + query + feed + snapshot))
        self.assertNotIn("explanation", plain)
        with TemporaryDirectory() as folder:
            archive = Path(folder) / "archive.json"
            archive.write_bytes(subprocess.check_output(command + ["export"] + feed + snapshot))
            compared = subprocess.run(command + ["query"] + query + feed + snapshot + [
                "--explain", "--compare-archive", str(archive), "--samples", "100"],
                capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(compared.stdout)["explanation"]["status"], "linked_consequence")
            self.assertRegex(compared.stderr, r"p95 .* ms over 100 samples, \d+ nodes, \d+ edges")
            data = json.loads(archive.read_text())
            data["edges"] = [dict(e, citation="altered") for e in data["edges"]]
            archive.write_text(json.dumps(data))
            failed = subprocess.run(command + ["query"] + query + feed + snapshot + [
                "--explain", "--compare-archive", str(archive)], capture_output=True, text=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("replay differs", failed.stderr)


if __name__ == "__main__":
    unittest.main()
