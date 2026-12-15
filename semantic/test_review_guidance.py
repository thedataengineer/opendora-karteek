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



class SecurityReviewTest(ReviewCase):
    def setUp(self):
        super().setUp()
        web, atlas = list(CHECKS[WEB]), list(CHECKS[ATLAS])
        self.reviews = {**{code: review("pass") for code in web[:6]}, web[6]: review("fail"),
                        web[9]: review("na"), **{code: review("na") for code in atlas}}

    def groups(self, path, **options):
        result = self.run_report(path, "--json", **options)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)[0]

    def test_alignment_and_coverage_are_separate(self):
        path, _ = self.write(self.reviews, self.reviews)
        web, atlas, lifecycle = self.groups(path)["alignment"]
        self.assertEqual((web["score"], web["counts"]["pass"], web["applicable"]), (66.7, 6, 9))
        self.assertEqual(web["verified_decisions"], 8)
        self.assertEqual([(a["id"], a["status"]) for a in web["actions"]],
                         [("A07", "fail"), ("A08", "missing"), ("A09", "missing")])
        self.assertEqual((atlas["score"], atlas["applicable"], atlas["verified_decisions"]), (None, 0, 5))
        self.assertEqual((lifecycle["score"], lifecycle["verified_decisions"]), (0, 0))
        text = self.run_report(path).stdout
        self.assertIn("8/10", text)
        self.assertLess(text.index("| A07 | Failed"), text.index("| A08 | Missing"))

    def test_failures_stay_visible_without_approval(self):
        path, _ = self.write(self.reviews)
        web, atlas, _ = self.groups(path)["alignment"]
        self.assertEqual((web["score"], web["counts"]["fail"], web["verified_decisions"]), (0, 1, 0))
        # A project without AI still needs a reviewed exclusion.
        self.assertEqual((atlas["score"], atlas["counts"]["missing"]), (0, 5))
        self.assertIn("no agent acts", atlas["actions"][-1]["exclusion"])

    def test_approval_is_bound_to_one_sprint(self):
        self.write(self.reviews, self.reviews)
        other, _ = self.write(self.reviews, name="other.json", sprint="SS-13")
        self.assertEqual(self.groups(other)["alignment"][0]["score"], 0)

    def test_private_evidence_never_leaves_the_review(self):
        path, digest = self.write(self.reviews, self.reviews)
        output = self.root / "reports"
        results = [self.run_report(path, "--backstage-dir", str(output)), self.run_report(path, "--json")]
        published = (output / "demo.json").read_text()
        reasonless = deepcopy(self.reviews)
        del reasonless["A10"]["reason"]
        results.append(self.run_report(self.write(reasonless, name="reasonless.json")[0]))
        self.assertIn("A10 requires", results[-1].stderr)
        (self.registry / digest).write_bytes(b"altered private artifact")
        results.append(self.run_report(path))
        self.assertIn("mismatch", results[-1].stderr)
        self.assertTrue(all(result.returncode for result in results[-2:]))
        for text in [published] + [r.stdout + r.stderr for r in results]:
            for private in ("private-reviewer", "private/evidence", "private-reason", "altered private artifact", digest):
                self.assertNotIn(private, text)

    def test_security_outcomes_do_not_change_productivity(self):
        fields = ("accepted_per_40h", "accepted", "pending", "rework_pct", "return_pct")
        rows = [self.groups(self.write(reviews, reviews, name=f"{index}.json")[0])
                for index, reviews in enumerate(({}, self.reviews, {"A01": review("fail")}))]
        self.assertEqual(len({tuple(row[f] for f in fields) for row in rows}), 1)


if __name__ == "__main__":
    unittest.main()
