import hashlib
import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from alignment import CHECKS, GUIDANCE, alignment, validate_guidance

HERE = Path(__file__).parent
WEB, ATLAS, LIFECYCLE = CHECKS


def review(status):
    return {"status": status, "reviewer": "private-reviewer", "evidence": "private/evidence",
            **({"reason": "private-reason"} if status == "na" else {})}


class ReviewCase(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.registry = self.root / "registry"
        self.registry.mkdir()
        self.snapshot = json.loads((HERE / "spec_sprint.example.json").read_text())

    def write(self, reviews, approve=(), name="sprint.json", **change):
        path = self.root / name
        path.write_text(json.dumps({**self.snapshot, **change, "reviews": reviews}))
        artifact = b"synthetic review artifact"
        digest = hashlib.sha256(artifact).hexdigest()
        (self.registry / digest).write_bytes(artifact)
        if approve:
            binding = self.registry / (hashlib.sha256(path.read_bytes()).hexdigest() + ".json")
            binding.write_text(json.dumps({code: digest for code in approve}))
        return path, digest

    def run_report(self, path, *options, registry=True):
        trusted = ["--trusted-evidence", str(self.registry)] if registry else []
        return subprocess.run([sys.executable, "-B", str(HERE / "spec_sprint.py"), str(path), *trusted, *options],
                              capture_output=True, text=True)


class PhaseTest(ReviewCase):
    reviews = {"INC-1": review("pass"), "INC-2": review("pass"), "CON-1": review("pass"),
               "CON-2": review("fail"), "OPS-2": review("na")}

    def phases(self, group):
        return {p["name"]: (p["score"], p["applicable"]) for p in group["phases"]}

    def test_phase_and_overall_scores(self):
        path, _ = self.write(self.reviews, self.reviews)
        group = json.loads(self.run_report(path, "--json").stdout)[0]["alignment"][2]
        self.assertEqual(self.phases(group), {"Inception": (100, 2), "Construction": (50, 2), "Operations": (0, 1)})
        self.assertEqual((group["score"], group["counts"]["pass"], group["applicable"]), (60, 3, 5))
        self.assertEqual([(a["id"], a["status"]) for a in group["actions"]], [("CON-2", "fail"), ("OPS-1", "missing")])
        self.assertIn("rollback", group["actions"][1]["artifact"])
        self.assertIn("| Construction | 50.0% | 1/2 |", self.run_report(path).stdout)

    def test_excluded_phase_is_undefined(self):
        reviews = {code: review("na") for code in ("OPS-1", "OPS-2")}
        group = alignment(reviews, set(reviews))[2]
        self.assertEqual(self.phases(group)["Operations"], (None, 0))
        self.assertEqual(self.phases(group)["Inception"], (0, 2))

    def test_unverified_passes_and_modified_snapshots_earn_nothing(self):
        path, _ = self.write(self.reviews, self.reviews)
        changed = self.root / "changed.json"
        changed.write_bytes(path.read_bytes() + b"\n")
        for result in (self.run_report(path, "--json", registry=False), self.run_report(changed, "--json")):
            group = json.loads(result.stdout)[0]["alignment"][2]
            self.assertEqual((group["score"], group["counts"]["fail"], group["counts"]["na"]), (0, 1, 0))

    def test_altered_artifact_stops_publication(self):
        path, digest = self.write(self.reviews, self.reviews)
        (self.registry / digest).write_bytes(b"altered")
        output = self.root / "reports"
        result = self.run_report(path, "--backstage-dir", str(output))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("digest mismatch", result.stderr)
        self.assertFalse(output.exists())

    def test_guidance_matches_the_catalog(self):
        def change(edit):
            guidance = deepcopy(GUIDANCE)
            edit(guidance)
            return guidance

        validate_guidance(GUIDANCE, CHECKS)
        for name, edit in {
            "missing phase check": lambda g: g["phases"]["Operations"].pop(),
            "duplicate phase check": lambda g: g["phases"]["Operations"].append("INC-1"),
            "foreign phase check": lambda g: g["phases"]["Operations"].append("A01"),
            "missing guidance": lambda g: g["checks"].pop("A03"),
            "unknown guidance": lambda g: g["checks"].update(A11=g["checks"]["A01"]),
            "empty guidance": lambda g: g["checks"]["A03"].update(artifact=" "),
            "version": lambda g: g.update(version=2),
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                validate_guidance(change(edit), CHECKS)


if __name__ == "__main__":
    unittest.main()
