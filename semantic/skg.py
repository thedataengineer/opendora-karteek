"""Build a portable OpenDORA graph or query a named ECL without writing to a remote SKG."""
import argparse
import json
import sys
from datetime import datetime, timezone
from math import ceil
from time import perf_counter
from pathlib import Path

if __package__:
    from . import compare, graph, spec_sprint, delivery, follow_up
    from .ecl import Graph, add_sprint, CATALOG
else:
    import compare
    import graph
    import spec_sprint
    import delivery
    import follow_up
    from ecl import Graph, add_sprint, CATALOG


def project_graph(rows, now):
    result = Graph()
    model = json.loads(graph.read(graph.MODEL))
    metrics = graph.build(model)
    errors = graph.validate(model, metrics)
    if errors:
        raise ValueError("\n".join(errors))
    fact = dict(owner="OpenDORA maintainers", valid_from=now, known_at=now, confidence=1)
    for key, metric in metrics.items():
        scenario = ("Scenario", f"opendora:metric:{key}")
        for chart in metric["charts"]:
            service = ("Service", f"opendora:service:metric-{chart}")
            widget = ("Organism", f"opendora:chart:{chart}")
            result.add(scenario, "SHOWN_BY", widget,
                       citation=f"{graph.DASH}/DashboardComponent.tsx", **fact)
            result.add(widget, "CALLS", service, citation=f"{graph.API}/main.go", **fact)
            for selector, query in metric["queries"].items():
                if selector in metric.get("suffixes", {}) and selector != chart:
                    continue
                path = f"{graph.SQL}/{query}.sql"
                result.add(service, "IMPLEMENTED_BY", ("File", f"opendora:file:{path}"),
                           citation=path, **fact)
    review_path = [
        ("Persona", "opendora:persona:product-owner"),
        ("Scenario", "opendora:scenario:spec-review"),
        ("Page", "opendora:page:semantic-report"),
        ("Service", "opendora:service:sprint-report"),
        ("Module", "opendora:module:alignment"),
    ]
    citations = ["semantic/metrics.json#/processes/spec_sprint", f"{graph.DASH}/SemanticReport.tsx",
                 "semantic/spec_sprint.py", "semantic/alignment.py"]
    for source, relation, target, citation in zip(
        review_path, CATALOG["spec_review"]["edges"], review_path[1:], citations
    ):
        result.add(source, relation, target, citation=citation, **fact)
    for row in rows:
        add_sprint(result, row, now)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["export", "query", "context", "publish"])
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--feed", type=Path, help="Reviewed delivery records")
    source.add_argument("--live", action="store_true", help="Query the configured Neo4j projection")
    parser.add_argument("--component", help="Canonical entity ref or mapped service ID")
    parser.add_argument("--backstage-dir", type=Path)
    parser.add_argument("--require-fresh", action="store_true")
    parser.add_argument("--samples", type=int, default=1, help="Time 1–100 in-memory traversals")
    parser.add_argument("--ecl", choices=CATALOG)
    parser.add_argument("--anchor")
    parser.add_argument("--as-of")
    parser.add_argument("--archive", type=Path, help="Replay a previously exported graph")
    parser.add_argument("--version", type=int)
    parser.add_argument("--explain", action="store_true", help="Add the evidence behind a delivery query")
    parser.add_argument("--compare-archive", type=Path, help="Fail unless this archive replays the explanation")
    parser.add_argument("--crosswalk", type=Path, help="JSON array of typed, reviewed edges")
    parser.add_argument("--trusted-evidence", type=Path)
    parser.add_argument("--snapshot", type=Path, action="append")
    parser.add_argument("--releases", type=Path, action="append", default=[],
                        help="Request-to-release mappings for publish")
    parser.add_argument("--follow-up-days", type=int, default=14)
    parser.add_argument("--comparison", type=Path, help="Cohort comparison to include with publish")
    args = parser.parse_args()
    if args.comparison and (args.command != "publish" or not args.snapshot or len(args.releases) > 1):
        parser.error("--comparison needs publish, --snapshot and at most one release mapping")
    if args.releases and args.command != "publish":
        parser.error("--releases applies to publish")
    if not 1 <= args.samples <= 100 or (args.samples != 1 and args.command != "query"):
        parser.error("--samples must be between 1 and 100 for query")
    if args.explain and (args.command != "query" or args.ecl not in ("delivery_release", "delivery_impact")):
        parser.error("--explain applies to delivery queries")
    if args.compare_archive and (not args.explain or args.archive):
        parser.error("--compare-archive needs --explain and a current source")
    if args.command == "export" and (args.as_of or args.require_fresh):
        parser.error("export preserves the complete graph, use query for time filtering")
    if args.command == "publish" and args.as_of:
        parser.error("publish only supports current reports")
    now = datetime.now(timezone.utc).isoformat()
    try:
        if args.archive:
            if args.command not in ("query", "context") or args.snapshot or args.crosswalk or args.trusted_evidence or args.live or args.feed:
                parser.error("archive replay cannot mix archived and current sources")
            result = Graph.restore(json.loads(args.archive.read_text(encoding="utf-8"),
                                              object_pairs_hook=spec_sprint.unique_fields))
        else:
            rows = spec_sprint.reports(args.snapshot or sorted(spec_sprint.SPRINTS.glob("*.json")),
                                       trusted_evidence=args.trusted_evidence)
            if args.live:
                rows = [row for row in rows if row["entity_ref"] == args.component]
            result = project_graph(rows, now)
        if args.feed or args.live:
            if args.live and not args.component:
                parser.error("--live requires a canonical --component")
            feed = delivery.fetch(args.component) if args.live else json.loads(
                args.feed.read_text(encoding="utf-8"), object_pairs_hook=spec_sprint.unique_fields)
            delivery.add_deliveries(result, feed, now)
            if args.releases:
                follow_up.attach(rows, [follow_up.load(path) for path in args.releases],
                                 cutoff=spec_sprint.timestamp(now), days=args.follow_up_days, feed=feed)
        if args.crosswalk:
            facts = json.loads(args.crosswalk.read_text(encoding="utf-8"),
                               object_pairs_hook=spec_sprint.unique_fields)
            for fact in facts:
                if "component" in fact or "trace" in fact:
                    raise ValueError("component delivery links must use the delivery source")
                result.add(**fact)
        if args.as_of and spec_sprint.timestamp(args.as_of) > spec_sprint.timestamp(now):
            parser.error("as-of cannot be in the future")
        if args.command == "context":
            entity = result.resolve(args.component)
            at = args.as_of or now
            context = delivery.explore(result, entity, at)
            if args.require_fresh:
                delivery.require_fresh(context, at)
            for name in ("spec_productivity", "failed_checks"):
                context[name] = result.query(name, entity, as_of=at)
            print(json.dumps(context, indent=2))
            return
        if args.command == "publish":
            if not args.backstage_dir or not rows or not result.refresh:
                parser.error("publish requires snapshots, a delivery source and --backstage-dir")
            projects = {row["project"]: row["entity_ref"] for row in rows}
            views = {project: delivery.explore(result, ref, now) for project, ref in projects.items()}
            if args.require_fresh:
                for view in views.values():
                    delivery.require_fresh(view, now)
            compared = compare.compare(
                args.snapshot, follow_up.load(args.comparison), trusted_evidence=args.trusted_evidence,
                releases=follow_up.load(args.releases[0]) if args.releases else None,
            ) if args.comparison else None
            spec_sprint.write_backstage(args.backstage_dir, rows, views, compared)
            return
        if args.command == "query":
            if not args.ecl or not args.anchor:
                parser.error("query requires --ecl and --anchor")
            durations = []
            for _ in range(args.samples):
                started = perf_counter()
                output = result.query(args.ecl, args.anchor, version=args.version,
                                      as_of=args.as_of or now, component=args.component, opaque=args.explain)
                durations.append((perf_counter() - started) * 1000)
            p95 = sorted(durations)[ceil(0.95 * len(durations)) - 1]
            output["governance"].update(samples=args.samples, traversal_p95_ms=round(p95, 4),
                                        within_target=p95 <= CATALOG[args.ecl]["p95_ms"])
            if args.explain:
                request = dict(as_of=args.as_of or now, component=args.component, version=args.version)
                output["explanation"] = delivery.explain(result, args.ecl, args.anchor, **request)
                if args.compare_archive:
                    replay = Graph.restore(follow_up.load(args.compare_archive))
                    if delivery.explain(replay, args.ecl, args.anchor, **request) != output["explanation"]:
                        raise ValueError("archive replay differs from the current source")
                # The size covers every component and time, so it stays out of the answer.
                print(f"p95 {p95:.4f} ms over {args.samples} samples, {len(result.nodes)} nodes, "
                      f"{sum(map(len, result.edges.values()))} edges", file=sys.stderr)
            if args.require_fresh and output["governance"]["freshness"] != "fresh":
                raise ValueError("ECL freshness target not met")
        else:
            output = result.export()
        print(json.dumps(output, indent=2))
    except (KeyError, ValueError, OSError, TypeError, IndexError) as error:
        sys.exit(f"Cannot resolve graph: {error}")


if __name__ == "__main__":
    main()
