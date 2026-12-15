"""Summarize reviewed evidence. Reports deliberately omit the evidence itself."""
import json
from pathlib import Path
from datetime import datetime, timezone

if __package__:
    from .ecl import Graph, add_sprint
else:
    from ecl import Graph, add_sprint

CHECKS = json.loads(Path(__file__).with_name("checks.json").read_text(encoding="utf-8"))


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
        counts = {s: sum(o["status"] == s for o in outcomes)
                  for s in ("pass", "fail", "missing", "na")}
        applicable = len(checks) - counts["na"]
        groups.append({
            "name": name, "counts": counts, "applicable": applicable,
            "score": round(100 * counts["pass"] / applicable, 1) if applicable else None,
            "checks": outcomes,
        })
    return groups


def alignment_table(rows):
    yield ""
    yield "### Secure coding and AI-DLC alignment"
    yield ""
    yield "Passed / applicable checks. Missing or unverified evidence stays in the denominator."
    yield ""
    yield "| Project | Sprint | Review | Alignment | Passed | Failed | Missing | N/A |"
    yield "|---|---|---|---:|---:|---:|---:|---:|"
    for row in rows:
        for group in row["alignment"]:
            score = "—" if group["score"] is None else f"{group['score']}%"
            counts = group["counts"]
            failed = ", ".join(c["id"] for c in group["checks"] if c["status"] == "fail")
            yield (f"| {row['project']} | {row['sprint']} | {group['name']} | {score} | "
                   f"{counts['pass']}/{group['applicable']} | {failed or '—'} | "
                   f"{counts['missing']} | {counts['na']} |")


def write_backstage(directory, rows, deliveries=None):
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
        path = directory / f"{project}.json"
        with path.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
