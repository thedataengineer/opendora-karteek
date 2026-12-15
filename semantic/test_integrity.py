import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from alignment import CHECKS
from ecl import Graph
from skg import project_graph
from spec_sprint import measure, reports

EXAMPLE = Path(__file__).with_name("spec_sprint.example.json")
FUTURE = "2099-01-01T00:00:00Z"


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = json.loads(EXAMPLE.read_text())
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_unresolved_project_cannot_publish_a_productivity_rate(self):
        del self.snapshot["entity_ref"]
        row = measure(self.snapshot)
        self.assertIsNone(row["accepted_per_40h"])
        self.assertEqual(row["handed_off"], 2)

    def test_alias_does_not_create_a_second_canonical_project(self):
        self.snapshot["project"] = "alternate"
        other = self.root / "other.json"
        other.write_text(json.dumps(self.snapshot))
        with self.assertRaisesRegex(ValueError, "aliases"):
            reports([EXAMPLE, other])

    def test_case_variant_cannot_earn_credit_twice(self):
        self.snapshot["items"][0]["id"] = "cr-1"
        self.snapshot["sprint"] = "SS-13"
        other = self.root / "other.json"
        other.write_text(json.dumps(self.snapshot))
        with self.assertRaisesRegex(ValueError, "already accepted"):
            reports([EXAMPLE, other])

    def test_future_snapshot_and_undated_events(self):
        with self.assertRaisesRegex(ValueError, "cutoff"):
            measure({**self.snapshot, "recorded_at": FUTURE})
        del self.snapshot["recorded_at"]
        for index, field in [(0, "accepted"), (1, "returned")]:
            item = self.snapshot["items"][index]
            previous = item[field]
            item[field] = FUTURE
            with self.assertRaisesRegex(ValueError, "cutoff"):
                measure(self.snapshot)
            item[field] = previous

    def test_placeholder_evidence_never_earns_credit(self):
        self.snapshot["reviews"] = {
            check: {"status": "pass", "reviewer": "x", "evidence": "x"}
            for checks in CHECKS.values() for check in checks
        }
        for group in measure(self.snapshot)["alignment"]:
            self.assertEqual(group["score"], 0)
            self.assertEqual(group["counts"]["missing"], group["applicable"])

    def test_artifact_and_snapshot_binding(self):
        raw = EXAMPLE.read_bytes()
        manifest = self.root / (hashlib.sha256(raw).hexdigest() + ".json")
        artifact = b"independent access review for demo SS-12"
        digest = hashlib.sha256(artifact).hexdigest()
        manifest.write_text(json.dumps({"A01": digest}))
        with self.assertRaisesRegex(ValueError, "missing"):
            reports([EXAMPLE], trusted_evidence=self.root)
        (self.root / digest).write_bytes(artifact)
        groups = reports([EXAMPLE], trusted_evidence=self.root)[0]["alignment"]
        self.assertEqual(groups[0]["score"], 10)
        self.assertEqual(groups[1]["counts"]["na"], 0)
        changed = self.root / "edited.json"
        changed.write_bytes(raw.replace(b"demo-reviewer", b"other"))
        self.assertEqual(reports([changed], trusted_evidence=self.root)[0]["alignment"][0]["score"], 0)
        (self.root / digest).write_bytes(b"substitution")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            reports([EXAMPLE], trusted_evidence=self.root)

    def test_historical_replay_does_not_retimestamp_source_edges(self):
        at = "2026-06-10T00:00:00Z"
        original = project_graph(reports([EXAMPLE]), at)
        archive = json.loads(json.dumps(original.export()))
        restored = Graph.restore(archive)
        query = ("metric_lineage", "opendora:metric:mltc")
        self.assertEqual(original.query(*query, as_of=at)["results"], restored.query(*query, as_of=at)["results"])
        self.assertEqual(len(restored.query(*query, as_of=at)["results"]), 3)
        self.assertFalse(restored.query(*query, as_of="2026-06-09T23:59:59Z")["results"])
        archive["catalog"]["spec_review"]["version"] = 999
        with self.assertRaisesRegex(ValueError, "original ECL"):
            Graph.restore(archive)
