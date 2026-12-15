"""Summarize reviewed evidence. Reports deliberately omit the evidence itself."""
import json
from pathlib import Path
from datetime import datetime, timezone

if __package__:
    from .ecl import Graph, add_sprint
else:
    from ecl import Graph, add_sprint

CHECKS = json.loads(Path(__file__).with_name("checks.json").read_text(encoding="utf-8"))
GUIDANCE = json.loads(Path(__file__).with_name("review_guidance.json").read_text(encoding="utf-8"))


def validate_guidance(guidance, checks):
    """Every check needs reviewer guidance, and the phases must cover one group exactly once."""
    if guidance["version"] != 1:
        raise ValueError("unknown review guidance version")
    known = {code for group in checks.values() for code in group}
    if set(guidance["checks"]) != known:
        raise ValueError("review guidance does not match the check catalog")
    for entry in guidance["checks"].values():
        if set(entry) != {"role", "artifact", "scope", "exclusion"} or not all(
                isinstance(value, str) and value.strip() for value in entry.values()):
            raise ValueError("incomplete review guidance")
    members = [code for codes in guidance["phases"].values() for code in codes]
    if sorted(members) not in [sorted(group) for group in checks.values()]:
        raise ValueError("lifecycle phases must cover one check group exactly once")


validate_guidance(GUIDANCE, CHECKS)
PHASE_CHECKS = {code for codes in GUIDANCE["phases"].values() for code in codes}


def tally(outcomes):
    counts = {s: sum(o["status"] == s for o in outcomes) for s in ("pass", "fail", "missing", "na")}
    applicable = len(outcomes) - counts["na"]
    return {"counts": counts, "applicable": applicable,
            "score": round(100 * counts["pass"] / applicable, 1) if applicable else None}


def next_actions(outcomes):
    """List what a reviewer needs next, recorded failures first."""
    return [{"id": o["id"], "status": o["status"],
             **{k: GUIDANCE["checks"][o["id"]][k] for k in ("role", "artifact", "scope", "exclusion")}}
            for status in ("fail", "missing") for o in outcomes if o["status"] == status]


def alignment(reviews, verified=frozenset()):
    if not isinstance(reviews, dict):
        raise ValueError("reviews must be keyed by check ID")
    known = {code for checks in CHECKS.values() for code in checks}
    if reviews.keys() - known:
        raise ValueError("unknown check ID in reviews")
    if verified - reviews.keys():
        raise ValueError("trusted record references an absent review")
    groups = []
    for name, checks in CHECKS.items():
        outcomes = []
        for code, description in checks.items():
            status = "missing"
            if code in reviews:
                review = reviews[code]
                if not isinstance(review, dict) or review.get("status") not in ("pass", "fail", "na"):
                    raise ValueError(f"{code} expected pass, fail or na")
                status = review["status"]
                required = {"status", "reviewer", "evidence"}
                if status == "na":
                    required.add("reason")
                if set(review) != required or not all(
                    isinstance(value, str) and value.strip() for value in review.values()
                ):
                    raise ValueError(f"{code} requires {', '.join(sorted(required))}")
                # Unverified failures remain visible. Positive credit requires independent evidence.
                if status != "fail" and code not in verified:
                    status = "missing"
            outcomes.append({"id": code, "description": description, "status": status})
        group = {"name": name, **tally(outcomes), "checks": outcomes, "actions": next_actions(outcomes),
                 # Passes, failures and exclusions all count once an independent record confirms them.
                 "verified_decisions": len(verified & checks.keys())}
        if checks.keys() == PHASE_CHECKS:
            group["phases"] = [
                {"name": phase, "check_ids": codes, **tally([o for o in outcomes if o["id"] in codes])}
                for phase, codes in GUIDANCE["phases"].items()]
        groups.append(group)
    return groups


def alignment_table(rows):
    yield ""
    yield "### Secure coding and AI-DLC alignment"
    yield ""
    yield "Passed / applicable checks. Missing or unverified evidence stays in the denominator."
    yield ""
    yield "| Project | Sprint | Review | Alignment | Passed | Failed | Missing | N/A | Verified decisions |"
    yield "|---|---|---|---:|---:|---:|---:|---:|---:|"
    for row in rows:
        for group in row["alignment"]:
            score = "—" if group["score"] is None else f"{group['score']}%"
            counts = group["counts"]
            failed = ", ".join(c["id"] for c in group["checks"] if c["status"] == "fail")
            yield (f"| {row['project']} | {row['sprint']} | {group['name']} | {score} | "
                   f"{counts['pass']}/{group['applicable']} | {failed or '—'} | "
                   f"{counts['missing']} | {counts['na']} | {group['verified_decisions']}/{len(group['checks'])} |")
    for row in rows:
        yield ""
        yield f"#### Review actions · {row['project']} / {row['sprint']}"
        for group in row["alignment"]:
            # The phase table below already lists what the lifecycle checks need.
            if group["actions"] and "phases" not in group:
                yield ""
                yield f"{group['name']}"
                yield ""
                yield "| Check | Status | Reviewer | Evidence needed | Exclude only if |"
                yield "|---|---|---|---|---|"
                for action in group["actions"]:
                    yield (f"| {action['id']} | {'Failed' if action['status'] == 'fail' else 'Missing'} | "
                           f"{action['role']} | {action['artifact']} | {action['exclusion']} |")
        yield ""
        yield f"#### AI-DLC phases · {row['project']} / {row['sprint']}"
        yield ""
        yield "| Phase | Alignment | Passed | Failed | Missing | N/A | Evidence needed next |"
        yield "|---|---:|---:|---:|---:|---:|---|"
        for group in row["alignment"]:
            for phase in group.get("phases", []):
                counts = phase["counts"]
                score = "—" if phase["score"] is None else f"{phase['score']}%"
                needed = " ".join(f"{a['id']}: {a['artifact']}" for a in group["actions"]
                                  if a["id"] in phase["check_ids"])
                yield (f"| {phase['name']} | {score} | {counts['pass']}/{phase['applicable']} | {counts['fail']} | "
                       f"{counts['missing']} | {counts['na']} | {needed or '—'} |")


def write_backstage(directory, rows, deliveries=None, comparison=None):
    """Publish only project aggregates and public check descriptions."""
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise ValueError("Backstage export requires an empty directory to prevent stale reports")
    projects = {}
    fields = ("sprint", "start", "end", "accepted_per_40h", "accepted", "pending",
              "person_hours", "rework_pct", "ready", "selected", "returned", "alignment")
    now = datetime.now(timezone.utc).isoformat()
    for row in rows:
        graph = Graph()
        anchor, sprint = add_sprint(graph, row, now)
        view = graph.query("failed_checks", anchor, as_of=now, sprint_id=sprint)
        summary = {k: row[k] for k in fields}
        if "follow_up" in row:
            summary["follow_up"] = row["follow_up"]
        summary["context"] = {
            "anchor": anchor, "view": view["ecl"], "version": view["version"],
            "recorded_at": row["recorded_at"],
            "citations": [hit["path"][-1]["citation"] for hit in view["results"]],
        }
        projects.setdefault(row["project"], []).append(summary)
    for project, sprints in projects.items():
        report = {"version": 1, "project": project, "sprints": sprints[::-1]}
        if deliveries is not None:
            report["delivery"] = deliveries[project]
        if comparison and any(s["context"]["anchor"] == comparison["component"] for s in sprints):
            report["comparison"] = comparison
        path = directory / f"{project}.json"
        with path.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
