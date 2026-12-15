"""Audit expected specifications for typed evidence across the four ontologies."""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import follow_up, graph
    from .delivery import add_deliveries, label
    from .ecl import CATALOG, ONTOLOGIES, Graph, instant
else:
    import follow_up
    import graph
    from delivery import add_deliveries, label
    from ecl import CATALOG, ONTOLOGIES, Graph, instant

VIEW = CATALOG["delivery_impact"]
HOPS = list(zip(VIEW["edges"], VIEW["types"][1:]))
SPEC_HOPS = VIEW["types"].index("Module")
SPECIFIED = {relation for relation, _ in HOPS[:SPEC_HOPS]}
HINTS = {
    "SPECIFIED_BY": "Link the approved outcome to its specification.",
    "DESIGNED_AS": "Record the reviewed design page for this specification.",
    "SERVED_BY": "Map the design page to this component's service.",
    "IMPLEMENTED_BY": "Record the implementing module from the reviewed change.",
}


def ontology(kind):
    return next(name for name, kinds in ONTOLOGIES.items() if kind in kinds)


def add_evidence(result, facts):
    """Add reviewed partial hops. The delivery feed accepts complete releases only."""
    if not isinstance(facts, list):
        raise ValueError("evidence must be an array")
    for fact in facts:
        if not isinstance(fact, dict) or not fact.get("component") or not fact.get("trace"):
            raise ValueError("evidence requires a component and trace")
        label(fact["component"]), label(fact["trace"]), label(fact["citation"])
        if any(end[0] == "Service" and end[1] != fact["component"] for end in (fact["source"], fact["target"])):
            raise ValueError("evidence service does not match its component")
        if fact["relation"] not in SPECIFIED:
            raise ValueError("evidence supports specification hops only")
        result.add(**fact)


def walk(result, entity, at, *, outcome=None, spec=None, traces=None):
    """Return the furthest hop reached on one trace, and why the next hop is missing."""
    starts = {source for source, relation in result.edges if relation == HOPS[0][0]}
    frontier = {(source, None) for source in starts if outcome in (None, source)}
    for depth, (relation, kind) in enumerate(HOPS):
        following, lapsed = set(), False
        for node, trace in frontier:
            for edge in result.edges.get((node, relation), []):
                if (edge.get("component") != entity or result.nodes[edge["to"]] != kind
                        or trace not in (None, edge["trace"])
                        or (traces is not None and edge["trace"] not in traces)
                        or (depth == 0 and spec not in (None, edge["to"]))
                        or instant(edge["known_at"]) > at or instant(edge["valid_from"]) > at):
                    continue
                if edge["valid_to"] and instant(edge["valid_to"]) <= at:
                    lapsed = True
                else:
                    following.add((edge["to"], edge["trace"]))
        if not following:
            return depth, "expired" if lapsed else "absent"
        frontier = following
    return len(HOPS), None


def read_inventory(inventory):
    follow_up.fields(inventory, {"version", "entity_ref", "citation", "items"})
    if inventory["version"] != 1 or not isinstance(inventory["items"], list):
        raise ValueError("unknown inventory version or items")
    label(inventory["citation"])
    seen = set()
    for item in inventory["items"]:
        follow_up.fields(item, {"id"}, {"outcome", "spec", "trace", "sprint", "request"})
        if ("sprint" in item) != ("request" in item):
            raise ValueError("inventory request needs its sprint attempt")
        for value in item.values():
            label(value)
        if item["id"].casefold() in seen:
            raise ValueError("duplicate inventory item")
        seen.add(item["id"].casefold())
    return inventory["entity_ref"], inventory["items"]


def request_links(mapping, entity, at):
    """Read request to specification links from the reviewed release mapping."""
    if mapping["entity_ref"] != entity:
        raise ValueError("release mapping does not match the inventory component")
    follow_up.known_evidence(mapping, at)
    links = {}
    for link in mapping["links"]:
        if instant(link["observed_at"]) <= at:
            spec, traces = links.setdefault((link["sprint"], link["request"]), (link["spec"], set()))
            if spec != link["spec"]:
                raise ValueError("conflicting specification for one sprint attempt")
            traces.add(link["trace"])
    return links


def audit(*, inventory=None, feed=None, evidence=None, releases=None, as_of, component=None):
    at = instant(as_of)
    entity, items, links, rejected = component, None, {}, []
    if inventory is not None:
        entity, items = read_inventory(inventory)
        if component not in (None, entity):
            raise ValueError("component does not match the inventory")
    if not isinstance(entity, str) or not re.fullmatch(
            r"component:[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*", entity):
        raise ValueError("audit requires a canonical component")
    result = Graph()
    now = datetime.now(timezone.utc).isoformat()
    for name, data, load in (
        ("feed", feed, lambda data: add_deliveries(result, data, now)),
        ("evidence", evidence, lambda data: add_evidence(result, data)),
        ("releases", releases, lambda data: links.update(request_links(data, entity, at))),
    ):
        try:
            if data is not None:
                load(data)
        except (KeyError, ValueError, TypeError, IndexError) as error:
            # The reason may name records from another component, so report its source only.
            rejected.append({"source": name, "reason": type(error).__name__})
            print(f"{name} rejected: {error}", file=sys.stderr)

    owners = json.loads(graph.read(graph.MODEL))["processes"]["spec_sprint"]["owners"]
    report = {
        "version": 1, "component": entity, "as_of": at.isoformat(), "status": "audited",
        "rejected": rejected, "expected": None if items is None else len(items),
        "complete": None, "coverage_pct": None, "observed_paths": None, "deployment": None,
        "ontologies": {name: {"owner": owners[name], "gaps": 0} for name in ONTOLOGIES},
        "items": [], "gaps": [],
    }
    if rejected:
        report["status"] = "invalid_input"
        return report
    observed = {(edge["from"], edge["to"], edge["trace"])
                for (_, relation), edges in result.edges.items() if relation == HOPS[0][0]
                for edge in edges if edge.get("component") == entity}
    report["observed_paths"] = sum(
        walk(result, entity, at, outcome=outcome, spec=spec, traces={trace})[0] >= SPEC_HOPS
        for outcome, spec, trace in observed)
    if items is None:
        report["status"] = "coverage_unknown"
        return report
    for item in sorted(items, key=lambda item: item["id"]):
        outcome, spec = item.get("outcome"), item.get("spec")
        traces = {item["trace"]} if "trace" in item else None
        link = links.get((item.get("sprint"), item.get("request")))
        if link:
            if spec not in (None, link[0]):
                raise ValueError("inventory and release mapping disagree on a specification")
            spec = link[0]
            traces = link[1] if traces is None else traces & link[1]
        depth, reason = (walk(result, entity, at, outcome=outcome, spec=spec, traces=traces)
                         if outcome or spec or traces else (0, "unlinked"))
        report["items"].append({
            "id": item["id"], "complete": depth >= SPEC_HOPS,
            "deployment_linked": depth > SPEC_HOPS, "impact_linked": depth == len(HOPS),
        })
        if depth < SPEC_HOPS:
            relation, kind = HOPS[depth]
            group = ontology(kind)
            report["ontologies"][group]["gaps"] += 1
            report["gaps"].append({
                "item": item["id"], "relation": relation, "missing": kind, "ontology": group,
                "owner": owners[group], "reason": reason, "hint": HINTS[relation],
            })
    complete = sum(item["complete"] for item in report["items"])
    report["complete"] = complete
    report["coverage_pct"] = round(100 * complete / len(items), 1) if items else None
    report["deployment"] = {"linked": sum(i["deployment_linked"] for i in report["items"]), "complete": complete}
    return report


def summary(report):
    yield f"## Traceability · {report['component']}"
    yield ""
    yield f"As of {report['as_of']}"
    if report["status"] == "invalid_input":
        sources = ", ".join(entry["source"] for entry in report["rejected"])
        yield f"Invalid input in {sources}. Fix the import before judging coverage."
        return
    if report["coverage_pct"] is None:
        yield f"Coverage unknown without expected items. {report['observed_paths']} complete paths observed."
        return
    yield f"{report['complete']}/{report['expected']} complete ({report['coverage_pct']}%)"
    yield f"{report['deployment']['linked']}/{report['deployment']['complete']} complete traces link to a deployment"
    yield ""
    yield "| Ontology | Owner | Gaps |"
    yield "|---|---|---:|"
    for name, group in report["ontologies"].items():
        yield f"| {name} | {group['owner']} | {group['gaps']} |"
    if report["gaps"]:
        yield ""
        yield "| Item | First missing relationship | Reason | Owner | Next step |"
        yield "|---|---|---|---|---|"
        for gap in report["gaps"]:
            yield (f"| {gap['item']} | {gap['relation']} → {gap['missing']} | {gap['reason']} | "
                   f"{gap['owner']} | {gap['hint']} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, help="Expected specifications or approved requests")
    parser.add_argument("--feed", type=Path, help="Reviewed delivery records")
    parser.add_argument("--evidence", type=Path, help="Reviewed partial hops")
    parser.add_argument("--releases", type=Path, help="Request-to-release mapping")
    parser.add_argument("--component", help="Canonical component, required without an inventory")
    parser.add_argument("--as-of")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    now = datetime.now(timezone.utc).isoformat()
    try:
        sources = {name: follow_up.load(path) for name in ("inventory", "feed", "evidence", "releases")
                   if (path := getattr(args, name))}
        if args.as_of and instant(args.as_of) > instant(now):
            raise ValueError("as-of cannot be in the future")
        report = audit(**sources, component=args.component, as_of=args.as_of or now)
    except (KeyError, ValueError, OSError, TypeError) as error:
        sys.exit(f"Cannot audit traceability: {error}")
    print(json.dumps(report, indent=2) if args.json else "\n".join(summary(report)))
    if report["rejected"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
