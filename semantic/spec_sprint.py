"""Measure Spec Sprint snapshots from JSON files, one per project and sprint."""
import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

LAYERS = ("functional", "design", "architecture", "code")
SPRINTS = Path(__file__).with_name("sprints")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value),
            "IDs must start with a letter or digit and use letters, digits, dots, _ or -")
    return value


def timestamp(value):
    require(isinstance(value, str), "expected an ISO 8601 timestamp")
    parsed = datetime.fromisoformat(value.removesuffix("Z") + ("+00:00" if value.endswith("Z") else ""))
    require(parsed.tzinfo is not None, "timestamp needs a UTC offset")
    return parsed.astimezone(timezone.utc)


def percent(count, total):
    return round(100 * count / total, 1) if total else None


def productivity(accepted, hours, pending):
    if hours is None or pending:
        return None
    return round(40 * accepted / hours, 2)


def measure(sprint):
    require(isinstance(sprint, dict), "expected a sprint object")
    require(set(sprint) <= {"project", "sprint", "start", "end", "items", "person_hours", "rework_hours"}, "unknown sprint field")
    project, name = identifier(sprint["project"]), identifier(sprint["sprint"])
    start, end = timestamp(sprint["start"]), timestamp(sprint["end"])
    require(start < end, "start must precede end")
    items = sprint["items"]
    require(isinstance(items, list), "items must be an array")
    hours = sprint.get("person_hours")
    rework = sprint.get("rework_hours")
    if hours is not None:
        require(type(hours) in (int, float) and math.isfinite(hours) and hours > 0,
                "person_hours must be positive")
    if rework is not None:
        require(hours is not None and type(rework) in (int, float) and 0 <= rework <= hours,
                "rework_hours must be part of person_hours")
    accepted, pending = [], []
    seen, gaps, durations, returns = set(), {}, [], []
    analyzed = 0
    for item in items:
        require(isinstance(item, dict), "expected an item object")
        key = identifier(item["id"])
        allowed = {"id", "selected", "spec", "impact_report", "approvals", "handoff", "returned", "accepted"}
        require(set(item) <= allowed, f"{key} unknown item field")
        require(key not in seen, f"duplicate request {key}")
        seen.add(key)
        selected = timestamp(item["selected"])
        require(start <= selected < end, f"{key} selected outside sprint")
        approvals = item.get("approvals", {})
        require(isinstance(approvals, dict) and set(approvals) <= set(LAYERS),
                f"{key} invalid approval layers")
        evidence = {field: item.get(field) for field in ("spec", "impact_report")}
        evidence.update({layer: approvals.get(layer) for layer in LAYERS})
        missing = []
        for field, value in evidence.items():
            if value is None:
                missing.append(field)
            else:
                require(isinstance(value, str) and value.strip(), f"{key} invalid {field}")
        analyzed += "impact_report" not in missing
        if missing:
            gaps[key] = missing
        if "handoff" not in item:
            require("accepted" not in item, f"{key} accepted without handoff")
            require("returned" not in item, f"{key} returned without handoff")
            continue
        require(not missing, f"{key} handoff missing {', '.join(missing)}")
        handoff = timestamp(item["handoff"])
        require(selected <= handoff < end, f"{key} invalid handoff time")
        durations.append((handoff - selected).total_seconds() / 3600)
        approval = timestamp(item["accepted"]) if "accepted" in item else None
        if approval:
            require(approval >= handoff, f"{key} accepted before handoff")
        if "returned" in item:
            require(timestamp(item["returned"]) >= (approval or handoff),
                    f"{key} return must follow handoff and any acceptance")
            returns.append(key)
        elif approval:
            accepted.append(key)
        else:
            pending.append(key)

    total, ready, sent = len(items), len(items) - len(gaps), len(durations)
    return {
        "project": project, "sprint": name, "start": start.isoformat(), "end": end.isoformat(),
        "person_hours": hours, "rework_hours": rework,
        "rework_pct": percent(rework, hours) if rework is not None else None,
        "accepted": len(accepted), "accepted_ids": accepted,
        "pending": len(pending), "pending_ids": pending,
        "accepted_per_40h": productivity(len(accepted), hours, pending),
        "selected": total, "analyzed": analyzed, "impact_coverage_pct": percent(analyzed, total),
        "ready": ready, "readiness_pct": percent(ready, total),
        "handed_off": sent, "handoff_pct": percent(sent, total),
        "median_handoff_hours": round(median(durations), 2) if sent else None,
        "returned": len(returns), "return_pct": percent(len(returns), sent),
        "missing_evidence": gaps, "returned_ids": returns,
        "awaiting_handoff": [i["id"] for i in items if i["id"] not in gaps and "handoff" not in i],
    }


def reports(paths):
    results = {}
    credited = set()
    for path in paths:
        try:
            result = measure(json.loads(path.read_text(encoding="utf-8")))
            key = result["project"], result["sprint"]
            require(key not in results, "duplicate project and sprint")
            for request in result["accepted_ids"]:
                credit = result["project"], request
                require(credit not in credited, f"{request} already accepted in another sprint")
                credited.add(credit)
            results[key] = result
        except (KeyError, ValueError, OverflowError) as error:
            raise ValueError(f"{path}: {error}") from error
    return sorted(results.values(), key=lambda r: (r["project"], r["start"]))


def markdown(rows):
    def ratio(row, count, rate):
        return "—" if row[rate] is None else f"{row[count]} ({row[rate]}%)"

    yield "## Spec Sprint"
    if not rows:
        yield "No sprint snapshots recorded."
        return
    yield ""
    yield "### Specs accepted by implementation per 40 team person-hours"
    yield ""
    yield "| Project | Sprint | Accepted / 40 h | Accepted | Pending | Person-hours | Rework share |"
    yield "|---|---|---:|---:|---:|---:|---:|"
    for row in rows:
        rate = row["accepted_per_40h"]
        rework = row["rework_pct"]
        yield (f"| {row['project']} | {row['sprint']} | {rate if rate is not None else '—'} | "
               f"{row['accepted']} | {row['pending']} | {row['person_hours'] or '—'} | "
               f"{str(rework) + '%' if rework is not None else '—'} |")
    yield ""
    yield "The rate requires recorded effort and a decision on every handoff. Returns cancel credit."
    yield ""
    yield "### Handoff and review"
    yield ""
    yield "| Project | Sprint | Selected | Impact reports | Ready | Handed off | Median elapsed hours | Returned |"
    yield "|---|---|---:|---:|---:|---:|---:|---:|"
    for row in rows:
        hours = row["median_handoff_hours"]
        yield (f"| {row['project']} | {row['sprint']} | {row['selected']} | "
               f"{ratio(row, 'analyzed', 'impact_coverage_pct')} | {ratio(row, 'ready', 'readiness_pct')} | "
               f"{ratio(row, 'handed_off', 'handoff_pct')} | {hours if hours is not None else '—'} | "
               f"{ratio(row, 'returned', 'return_pct')} |")
    yield ""
    yield "Returns are a share of handoffs. Other percentages use selected requests."
    yield ""
    for row in rows:
        prefix = f"- {row['project']} / {row['sprint']}"
        if row["person_hours"] is None:
            yield f"{prefix} needs total team person-hours"
        if row["pending_ids"]:
            yield f"{prefix} pending implementation decision — {', '.join(row['pending_ids'])}"
        for key, missing in row["missing_evidence"].items():
            yield f"{prefix} / {key} needs {', '.join(missing)}"
        for field, label in [("awaiting_handoff", "awaiting handoff"), ("returned_ids", "returned")]:
            if row[field]:
                yield f"{prefix} {label} — {', '.join(row[field])}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        rows = reports(args.files or sorted(SPRINTS.glob("*.json")))
    except (ValueError, OSError) as error:
        sys.exit(str(error))
    print(json.dumps(rows, indent=2) if args.json else "\n".join(markdown(rows)))


if __name__ == "__main__":
    main()
