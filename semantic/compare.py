"""Compare two cohorts of one team and component without ranking people or claiming causes."""
import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

if __package__:
    from . import follow_up, graph, spec_sprint
    from .alignment import CHECKS, write_backstage
    from .delivery import label
    from .ecl import instant
else:
    import follow_up
    import graph
    import spec_sprint
    from alignment import CHECKS, write_backstage
    from delivery import label
    from ecl import instant

require, fields = follow_up.require, follow_up.fields
COHORT = {"start", "end", "sprints", "work_mix"}
MIX_TOLERANCE = 20  # percentage points


def number(value):
    require(type(value) in (int, float) and math.isfinite(value), "expected a finite number")
    return value


def text(value):
    require(isinstance(value, str) and 0 < len(value.strip()) <= 100, "expected a short unit")
    return value


def read_cohort(config, rows, entity):
    fields(config, COHORT, {"operations"})
    start, end = instant(config["start"]), instant(config["end"])
    require(start < end, "cohort start must precede its end")
    names = config["sprints"]
    require(isinstance(names, list) and names and len(set(names)) == len(names), "cohort needs distinct sprints")
    inside = [r for r in rows if r["entity_ref"] == entity
              and instant(r["start"]) < end and instant(r["end"]) > start]
    # Leaving out a supplied sprint would select the evidence after the fact.
    require({r["sprint"] for r in inside} == set(names), "cohort must list every supplied sprint in its period")
    require(all(start <= instant(r["start"]) and instant(r["end"]) <= end for r in inside),
            "sprint extends beyond its cohort period")
    mix = config["work_mix"]
    require(isinstance(mix, dict) and all(label(k) and type(v) is int and v > 0 for k, v in mix.items())
            and sum(mix.values()) == sum(r["selected"] for r in inside),
            "work mix must count every selected request once")
    return {"start": start, "end": end, "rows": inside, "mix": mix, "operations": config.get("operations", {})}


def missing(rows, *names):
    gaps = sum(any(row[name] is None for name in names) for row in rows)
    return f"not recorded in {gaps} of {len(rows)} sprints" if gaps else None


def ratio(numerator, denominator, scale, gap=None):
    value = None if gap or not denominator else scale * numerator / denominator
    return {"value": value, "numerator": numerator, "denominator": denominator,
            "missing": gap or (None if denominator else "nothing to measure")}


def productivity(cohort, _):
    rows = cohort["rows"]
    pending = sum(r["pending"] for r in rows)
    gap = f"{pending} pending decisions" if pending else missing(rows, "person_hours")
    return ratio(sum(r["accepted"] for r in rows), sum(r["person_hours"] or 0 for r in rows) or None, 40, gap)


def rework(cohort, _):
    rows = cohort["rows"]
    gap = missing(rows, "person_hours", "rework_hours")
    return ratio(None if gap else sum(r["rework_hours"] for r in rows),
                 sum(r["person_hours"] or 0 for r in rows) or None, 100, gap)


def returns(cohort, _):
    return ratio(sum(r["returned"] for r in cohort["rows"]), sum(r["handed_off"] for r in cohort["rows"]), 100)


def delivery_share(cohort, delivered):
    if delivered is None:
        return ratio(None, None, 100, "no release mapping")
    result = ratio(delivered["delivered"], delivered["eligible"], 100)
    if delivered["lower_bound"]:
        result["missing"] = f"at least this share, {delivered['unknown']} unknown"
    return result


def delivery_hours(cohort, delivered):
    hours = delivered["hours"] if delivered else []
    return {"value": median(hours) if hours else None, "sample": len(hours),
            "missing": None if hours else "no confirmed deliveries" if delivered else "no release mapping"}


def review(name):
    def measure(cohort, _):
        groups = [g for r in cohort["rows"] for g in r["alignment"] if g["name"] == name]
        result = ratio(sum(g["counts"]["pass"] for g in groups), sum(g["applicable"] for g in groups), 100)
        result["verified_decisions"] = sum(g["verified_decisions"] for g in groups)
        # Reviewing for the first time is not an improvement, so an unreviewed cohort has no change.
        if result["value"] is not None and not result["verified_decisions"]:
            result["missing"] = "no verified decisions"
        return result
    return measure


MEASURES = [
    ("productivity", "Accepted specs per 40 person-hours", "specs", productivity),
    ("rework", "Rework share of person-hours", "percent", rework),
    ("returns", "Returned handoffs", "percent", returns),
    ("delivery_share", "Confirmed in production within the window", "percent", delivery_share),
    ("delivery_hours", "Median time from acceptance to production", "hours", delivery_hours),
    *[(f"review_{i}", f"{name} alignment", "percent", review(name)) for i, name in enumerate(CHECKS, 1)],
]


def rounded(value, digits=2):
    return None if value is None else round(value, digits)


def measured(entry, before, after, *, relative=True):
    """Add changes computed from unrounded values. Shares change in percentage points."""
    known = before["value"] is not None and after["value"] is not None and not (
        before.get("missing") or after.get("missing"))
    change = after["value"] - before["value"] if known else None
    share = change is not None and relative and before["value"]
    return {**entry, "baseline": {**before, "value": rounded(before["value"])},
            "comparison": {**after, "value": rounded(after["value"])}, "change": rounded(change),
            "relative_pct": rounded(100 * change / before["value"], 1) if share else None}


def operations(baseline, comparison):
    known = json.loads(graph.read(graph.MODEL))["metrics"]
    for cohort in (baseline, comparison):
        require(isinstance(cohort["operations"], dict) and cohort["operations"].keys() <= known.keys(),
                "unknown DORA metric")
        for entry in cohort["operations"].values():
            fields(entry, {"value", "unit", "sample", "citation"})
            number(entry["value"]), text(entry["unit"]), label(entry["citation"])
            require(type(entry["sample"]) is int and entry["sample"] >= 0, "expected a sample count")
    for key in known:
        pair = [cohort["operations"].get(key) for cohort in (baseline, comparison)]
        units = {entry["unit"] for entry in pair if entry}
        require(len(units) < 2, "DORA metric units differ between cohorts")
        sides = [{"value": e["value"], "sample": e["sample"]} if e else
                 {"value": None, "sample": None, "missing": "not supplied"} for e in pair]
        yield measured({"id": key, "unit": units.pop() if units else None}, *sides)


def outcome(entry, cutoff):
    """A business owner supplies measured KPIs. Incident descriptions are not outcomes."""
    fields(entry, {"id", "unit", "direction", "evidence", "baseline", "comparison"})
    require(entry["direction"] in ("increase", "decrease"), "outcome direction must be increase or decrease")
    sides = []
    for observation in (entry["baseline"], entry["comparison"]):
        if observation is not None:
            fields(observation, {"value", "start", "end", "observed_at"})
            number(observation["value"])
            start, end, observed = (instant(observation[k]) for k in ("start", "end", "observed_at"))
            require(start < end <= observed, "outcome observation window is inconsistent")
            if observed > cutoff or entry["evidence"] is None:
                observation = None
        sides.append(observation and {k: observation[k] for k in ("value", "start", "end")})
    before, after = sides
    if before and after:
        require(instant(before["end"]) <= instant(after["start"]), "outcome observation windows overlap")
    change = after["value"] - before["value"] if before and after else None
    assessment = "unknown" if change is None else "unchanged" if change == 0 else (
        "improved" if (change > 0) == (entry["direction"] == "increase") else "worsened")
    return {"id": label(entry["id"]), "unit": text(entry["unit"]), "direction": entry["direction"],
            "source": label(entry["evidence"]) if entry["evidence"] is not None else None,
            "baseline": before, "comparison": after, "change": rounded(change), "assessment": assessment}


def incomparable(cohorts, days, cutoff):
    for name, cohort in cohorts.items():
        pending = sum(r["pending"] for r in cohort["rows"])
        if pending:
            yield f"The {name} cohort has {pending} pending decisions."
        if cohort["end"] + timedelta(days=days) > cutoff:
            yield f"The {name} cohort lacks a full {days}-day follow-up."
    mixes = [cohort["mix"] for cohort in cohorts.values()]
    shares = [{k: 100 * v / sum(mix.values()) for k, v in mix.items()} for mix in mixes]
    if any(abs(shares[0].get(k, 0) - shares[1].get(k, 0)) > MIX_TOLERANCE for k in shares[0] | shares[1]):
        yield f"The work mix differs by more than {MIX_TOLERANCE} percentage points."


def compare(paths, config, *, releases=None, trusted_evidence=None):
    fields(config, {"version", "entity_ref", "team", "cutoff", "follow_up_days", "baseline", "comparison"},
           {"outcomes"})
    require(config["version"] == 1, "unknown comparison version")
    cutoff, days, entity = instant(config["cutoff"]), config["follow_up_days"], label(config["entity_ref"])
    require(cutoff <= datetime.now(timezone.utc), "comparison cutoff cannot be in the future")
    require(type(days) is int and 1 <= days <= 365, "follow-up window must be 1–365 days")
    rows = spec_sprint.reports(paths, trusted_evidence=trusted_evidence, as_of=cutoff)
    cohorts = {name: read_cohort(config[name], rows, entity) for name in ("baseline", "comparison")}
    require(cohorts["baseline"]["end"] <= cohorts["comparison"]["start"],
            "the baseline must end before the comparison starts")
    details = follow_up.attach(rows, [releases], cutoff=cutoff, days=days) if releases else None
    delivered = {}
    for name, cohort in cohorts.items():
        found = None
        if details is not None:
            outcomes = [o for r in cohort["rows"] for o in details[r["project"], r["sprint"]]]
            found = {**follow_up.summarize(outcomes, cutoff=cutoff, days=days),
                     "hours": [o["hours"] for o in outcomes if o["state"] == "delivered"]}
        delivered[name] = found
    reasons = list(incomparable(cohorts, days, cutoff))
    entries = config.get("outcomes", [])
    require(isinstance(entries, list) and len({e["id"] for e in entries}) == len(entries), "duplicate outcome")
    return {
        "version": 1, "team": label(config["team"]), "component": entity, "cutoff": cutoff.isoformat(),
        "follow_up_days": days, "comparable": not reasons, "reasons": reasons,
        "cohorts": {name: {"start": c["start"].isoformat(), "end": c["end"].isoformat(),
                           "sprints": len(c["rows"]), "selected": sum(r["selected"] for r in c["rows"]),
                           "pending": sum(r["pending"] for r in c["rows"]), "work_mix": c["mix"]}
                    for name, c in cohorts.items()},
        "measures": [measured({"id": key, "label": title, "unit": unit},
                              *(function(c, delivered[name]) for name, c in cohorts.items()),
                              relative=unit != "percent")
                     for key, title, unit, function in MEASURES],
        "operations": list(operations(*cohorts.values())),
        "outcomes": [outcome(entry, cutoff) for entry in entries],
    }


def cell(side):
    if side is None or side["value"] is None:
        return f"unknown ({side['missing']})" if side and side.get("missing") else "unknown"
    count = (f" ({side['numerator']}/{side['denominator']})" if "numerator" in side
             else f" (n = {side['sample']})" if side.get("sample") is not None else "")
    return f"{side['value']}{count}" + (f", {side['missing']}" if side.get("missing") else "")


def delta(entry):
    if entry["change"] is None:
        return "—"
    relative = f" ({entry['relative_pct']:+}%)" if entry.get("relative_pct") is not None else ""
    return f"{entry['change']:+}{' points' if entry['unit'] == 'percent' else ''}{relative}"


def summary(result):
    yield f"## Cohort comparison · {result['team']} · {result['component']}"
    yield ""
    if not result["comparable"]:
        yield "Not comparable. " + " ".join(result["reasons"])
        yield ""
    yield "| Measure | Baseline | Comparison | Change |"
    yield "|---|---:|---:|---:|"
    for entry in result["measures"]:
        yield f"| {entry['label']} | {cell(entry['baseline'])} | {cell(entry['comparison'])} | {delta(entry)} |"
    yield ""
    yield "Period-level DORA indicators cover every release in the period, not these requests."
    yield ""
    yield "| Indicator | Unit | Baseline | Comparison | Change |"
    yield "|---|---|---:|---:|---:|"
    for entry in result["operations"]:
        yield (f"| {entry['id']} | {entry['unit'] or '—'} | {cell(entry['baseline'])} | "
               f"{cell(entry['comparison'])} | {delta(entry)} |")
    yield ""
    yield "| Business outcome | Unit | Baseline | Comparison | Change | Assessment |"
    yield "|---|---|---:|---:|---:|---|"
    for entry in result["outcomes"]:
        yield (f"| {entry['id']} | {entry['unit']} | {cell(entry['baseline'])} | {cell(entry['comparison'])} | "
               f"{delta(entry)} | {entry['assessment']} |")
    yield ""
    yield "These figures changed over the same period. They do not show that one caused another."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("snapshots", type=Path, nargs="+")
    parser.add_argument("--releases", type=Path)
    parser.add_argument("--trusted-evidence", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--backstage-dir", type=Path)
    args = parser.parse_args()
    try:
        releases = follow_up.load(args.releases) if args.releases else None
        result = compare(args.snapshots, follow_up.load(args.config), releases=releases,
                         trusted_evidence=args.trusted_evidence)
        if args.backstage_dir:
            rows = spec_sprint.reports(args.snapshots, trusted_evidence=args.trusted_evidence)
            write_backstage(args.backstage_dir, rows, comparison=result)
    except (KeyError, ValueError, OSError, TypeError, OverflowError) as error:
        sys.exit(f"Cannot compare cohorts: {error}")
    print(json.dumps(result, indent=2) if args.json else "\n".join(summary(result)))


if __name__ == "__main__":
    main()
