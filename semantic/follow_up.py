"""Follow accepted requests to production through reviewed, request-level release links."""
import json
from datetime import timedelta
from statistics import median

if __package__:
    from .delivery import label
    from .ecl import instant
    from .evidence import unique_fields
else:
    from delivery import label
    from ecl import instant
    from evidence import unique_fields

ATTEMPT = {"sprint", "request", "citation", "observed_at"}
DEPLOYMENT = {"id", "environment", "status", "finished_at", "citation", "known_at"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, required, optional=frozenset()):
    require(isinstance(value, dict) and required <= set(value) <= required | optional,
            "release mapping has missing or unknown fields")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)


def known_evidence(mapping, cutoff, feed=None):
    """Return deployments and observation coverage known by the cutoff, per sprint attempt."""
    fields(mapping, {"version", "entity_ref", "project", "links"}, {"observations"})
    require(mapping["version"] == 1, "unknown release mapping version")
    observations = mapping.get("observations", [])
    require(isinstance(mapping["links"], list) and isinstance(observations, list),
            "release links and observations must be arrays")
    published = {row["trace"]: row["release"] for row in feed or []
                 if row["entity_ref"] == mapping["entity_ref"] and instant(row["known_at"]) <= cutoff}
    specs, traces, deployments = {}, {}, {}
    releases, complete, attempts = {}, {}, set()
    for link in mapping["links"]:
        fields(link, ATTEMPT | {"spec", "trace", "deployment"})
        event = link["deployment"]
        fields(event, DEPLOYMENT)
        for value in (link["citation"], event["citation"]):
            label(value)
        attempt = label(link["sprint"]), label(link["request"])
        attempts.add(attempt)
        spec, trace, deployment = label(link["spec"]), label(link["trace"]), label(event["id"])
        finished, known = instant(event["finished_at"]), instant(event["known_at"])
        require(finished <= known, "deployment known before it finished")
        if max(known, instant(link["observed_at"])) > cutoff:
            continue
        facts = label(event["environment"]), label(event["status"]), finished
        require(specs.setdefault(attempt, spec) == spec, "conflicting specification for one sprint attempt")
        require(traces.setdefault(trace, (attempt[1], spec)) == (attempt[1], spec),
                "conflicting requests for one release trace")
        require(deployments.setdefault(deployment, facts) == facts, "conflicting facts for one deployment")
        if trace in published:
            release = published[trace]
            require((release[1], release[-1]) == (spec, deployment),
                    "release mapping disagrees with the delivery feed")
        if facts[:2] == ("production", "success"):
            releases.setdefault(attempt, []).append(finished)
    for entry in observations:
        fields(entry, ATTEMPT | {"complete_through"})
        label(entry["citation"])
        attempt = label(entry["sprint"]), label(entry["request"])
        attempts.add(attempt)
        through, observed = instant(entry["complete_through"]), instant(entry["observed_at"])
        require(through <= observed, "observation cannot cover a later time")
        if observed <= cutoff:
            complete[attempt] = max(through, complete.get(attempt, through))
    return attempts, releases, complete


def classify(accepted, releases, complete, *, cutoff, window):
    """Judge one accepted attempt. Only complete observation can confirm a miss."""
    end = accepted + window
    if end > cutoff:
        return {"state": "immature"}
    first = min((finished for finished in releases if finished >= accepted), default=None)
    if first and first <= end:
        return {"state": "delivered", "hours": (first - accepted).total_seconds() / 3600}
    if complete is None or complete < end:
        return {"state": "unknown"}
    return {"state": "late" if first else "missed"}


def summarize(outcomes, *, cutoff, days):
    counts = {state: sum(o["state"] == state for o in outcomes)
              for state in ("delivered", "late", "missed", "unknown", "immature")}
    eligible = len(outcomes) - counts["immature"]
    hours = [o["hours"] for o in outcomes if o["state"] == "delivered"]
    return {
        "window_days": days, "cutoff": cutoff.isoformat(), "eligible": eligible,
        "delivered": counts["delivered"], "missed": counts["missed"] + counts["late"],
        "late": counts["late"], "unknown": counts["unknown"], "immature": counts["immature"],
        "confirmed_pct": round(100 * counts["delivered"] / eligible, 1) if eligible else None,
        "lower_bound": counts["unknown"] > 0,
        "median_hours": round(median(hours), 2) if hours else None, "sample": len(hours),
    }


def attach(rows, mappings, *, cutoff, days=14, feed=None):
    """Add one aggregate to each mapped sprint. Return private per-request outcomes for pooling."""
    require(type(days) is int and 1 <= days <= 365, "follow-up window must be 1–365 days")
    details = {}
    mapped = set()
    for mapping in mappings:
        attempts, releases, complete = known_evidence(mapping, cutoff, feed)
        entity = mapping["entity_ref"]
        require(entity not in mapped, "use one release mapping per component")
        mapped.add(entity)
        cohort = [row for row in rows if row["entity_ref"] == entity]
        require(cohort and all(row["project"] == mapping["project"] for row in cohort),
                "release mapping does not match a supplied component and project")
        selected = {(row["sprint"], key) for row in cohort for key in row["selected_ids"]}
        require(attempts <= selected, "release mapping references an unknown sprint attempt")
        for row in cohort:
            outcomes = [classify(instant(accepted), releases.get((row["sprint"], key), []),
                                 complete.get((row["sprint"], key)), cutoff=cutoff,
                                 window=timedelta(days=days))
                        for key, accepted in row["accepted_at"].items()]
            row["follow_up"] = summarize(outcomes, cutoff=cutoff, days=days)
            details[row["project"], row["sprint"]] = outcomes
    return details


def table(rows):
    rows = [row for row in rows if "follow_up" in row]
    if not rows:
        return
    yield ""
    yield "### Production follow-up"
    yield ""
    yield "| Project | Sprint | Window | Confirmed in window | Missed (late) | Unknown | Immature | Median hours (n) |"
    yield "|---|---|---:|---:|---:|---:|---:|---:|"
    for row in rows:
        data = row["follow_up"]
        share = "—" if data["confirmed_pct"] is None else (
            f"{'≥ ' if data['lower_bound'] else ''}{data['confirmed_pct']}% ({data['delivered']}/{data['eligible']})")
        hours = "—" if data["median_hours"] is None else f"{data['median_hours']} ({data['sample']})"
        yield (f"| {row['project']} | {row['sprint']} | {data['window_days']} d | {share} | "
               f"{data['missed']} ({data['late']}) | {data['unknown']} | {data['immature']} | {hours} |")
    yield ""
    yield "Unknown requests lack complete deployment evidence. They keep the confirmed share a lower bound."
