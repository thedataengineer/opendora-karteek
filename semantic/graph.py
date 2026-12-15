"""Build and check OpenDORA's metric relationships using only Python's standard library."""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = "backstage-plugin/plugins/open-dora/src"
DASH = f"{UI}/components/DashboardComponent"
API = "devlake-go/api"
SQL = f"{API}/sql_client/sql_queries"
SPEC = "dora-api-mock/src/main/resources/openapi.yaml"
MODEL = "semantic/metrics.json"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def build(model):
    graph = {}
    for key, metric in model["metrics"].items():
        queries = {
            period: f"{period}_{metric['query']}"
            for period in model["architecture"]["aggregations"]
        }
        queries.update(metric.get("suffixes", {}))
        service = f"{API}/service/metric_{key}_service"
        graph[key] = {
            **metric,
            "queries": queries,
            "files": {
                "functional": [MODEL, SPEC],
                "design": [
                    f"{UI}/locales/en/translation.json",
                    *[f"{DASH}/{item}{suffix}.tsx"
                      for item in ("DashboardComponent", "BenchmarkGridItem", "ChartGridItem")
                      for suffix in ("", ".test")],
                ],
                "architecture": [
                    f"{UI}/hooks/MetricBenchmarkHook.ts", f"{UI}/hooks/MetricDataHook.ts",
                    f"{UI}/services/DoraDataService.ts", f"{UI}/services/DoraDataService.test.ts",
                    f"{API}/main.go", f"{API}/main_test.go", f"{API}/models/response.go",
                    f"{API}/validation/parameters.go", f"{API}/validation/parameters_test.go",
                    f"{API}/sql_client/client.go",
                ],
                "code": [
                    f"{service}.go", f"{service}_test.go",
                    f"{API}/service/benchmark_service.go", f"{API}/service/benchmark_service_test.go",
                    f"{SQL}/queries.go", f"{SQL}/benchmark_{key}.sql",
                    *[f"{SQL}/{name}.sql" for name in queries.values()],
                ],
            },
        }
    return graph


def impact(graph, targets):
    return {key: node for key, node in graph.items()
            if key in targets or targets.intersection(node.get("charts", {}))
            or targets.intersection(node.get("sources", []))
            or any(targets.intersection(paths) for paths in node["files"].values())}


def validate(model, graph):
    errors = []

    def compare(context, actual, expected):
        if sorted(actual) != sorted(expected):
            errors.append(f"{context} expected {sorted(expected)}, found {sorted(actual)}")

    dashboard = read(f"{DASH}/DashboardComponent.tsx")
    translations = json.loads(read(f"{UI}/locales/en/translation.json"))
    main = read(f"{API}/main.go")
    validation = read(f"{API}/validation/parameters.go")
    spec = read(SPEC)
    routes = model["architecture"]
    charts = [chart for node in graph.values() for chart in node["charts"]]
    available = [k for k, node in graph.items() if node["benchmarkAvailable"]]
    compare("Dashboard charts", re.findall(r'<ChartGridItem\s+type="(\w+)"', dashboard), charts)
    compare("Dashboard benchmarks", re.findall(r'<BenchmarkGridItem\s+type="(\w+)"', dashboard), graph)
    compare("Go aggregations", re.findall(r'aggregation == "(\w+)"', validation), routes["aggregations"])

    for kind, public, implemented in [("metric", charts, charts), ("benchmark", graph, available)]:
        route = routes[kind]
        if (f'http.HandleFunc("{route}", {kind}Handler(' not in main
                or route.lstrip("/") not in read(f"{UI}/services/DoraDataService.ts")):
            errors.append(f"Route mismatch for {route}")
        handler = main.split(f"func {kind}Handler(")[-1].split("\n}")[0]
        compare(f"{route} handler", re.findall(r'"(\w+)":\s*\w+Service,', handler), implemented)
        params = validation.split(f"func Valid{kind.title()}ServiceParameters(")[-1].split("\n}")[0]
        allowed = re.search(r'\[\]string\{([^}]+)\}', params)
        compare(f"{route} validation", re.findall(r'"(\w+)"', allowed[1] if allowed else ""), implemented)
        section = spec.partition(f"  /{kind}:")[2].split("\n  /")[0]
        for param, expected in [("type", public), ("aggregation", routes["aggregations"])]:
            if kind == "benchmark" and param == "aggregation":
                continue
            block = section.partition(f"- name: {param}")[2].split("- name:")[0]
            compare(f"OpenAPI {route} {param}", re.findall(r"^\s*- (\w+)\s*$", block, re.M), expected)

    embeds = dict(re.findall(r"//go:embed (\w+)\.sql\s+var (\w+) string", read(f"{SQL}/queries.go")))
    for key, node in graph.items():
        for layer, paths in node["files"].items():
            if not model["owners"].get(layer, "").strip():
                errors.append(f"Missing owner for {layer}")
            for path in paths:
                if not (ROOT / path).is_file():
                    errors.append(f"{key} missing {path}")
        if not node["definition"].strip() or not node["sources"] or not node["charts"]:
            errors.append(f"{key} needs a definition, sources and charts")
        labels = translations["software_delivery_performance_metrics"]["labels"]
        if not labels.get(f"benchmark_{key}"):
            errors.append(f"Missing benchmark translation for {key}")
        if type(node["benchmarkAvailable"]) is not bool:
            errors.append(f"{key} benchmarkAvailable must be a boolean")
        if "suffixes" in node:
            compare(f"{key} SQL suffixes", node["suffixes"], node["charts"])
        for chart, label in node["charts"].items():
            element = re.search(rf'<ChartGridItem\s+type="{chart}"[^>]*>', dashboard)
            if not element or label not in element[0]:
                errors.append(f"{chart} should display {label}")
            value = translations
            for part in label.split("."):
                value = value.get(part, {})
            if not value:
                errors.append(f"Missing translation for {label}")
            if not re.search(rf'"{chart}":\s*{key}Service,', main):
                errors.append(f"{chart} should route to {key}Service")
        service = read(f"{API}/service/metric_{key}_service.go")
        for selector, name in node["queries"].items():
            if selector in routes["aggregations"]:
                sql = read(f"{SQL}/{name}.sql")
                for table in node["sources"]:
                    if not re.search(rf"\b(?:FROM|JOIN)\s+{table}\b", sql, re.I):
                        errors.append(f"{name}.sql missing source {table}")
            if name not in embeds or not re.search(rf'"{selector}":\s*sql_queries\.{embeds[name]}\b', service):
                errors.append(f"{key} {selector} should use {name}.sql")
        benchmark = embeds.get(f"benchmark_{key}")
        if not benchmark or not re.search(rf'"{key}":\s*sql_queries\.{benchmark}\b',
                                          read(f"{API}/service/benchmark_service.go")):
            errors.append(f"Missing benchmark binding for {key}")
    for key, process in model["processes"].items():
        compare(f"{key} layers", process["files"], model["owners"])
        compare(f"{key} reviewers", process["owners"], model["owners"])
        if not process["owner"].strip() or not process["definition"].strip():
            errors.append(f"{key} needs a definition and owner")
        for paths in process["files"].values():
            for path in paths:
                if not (ROOT / path).is_file():
                    errors.append(f"{key} missing {path}")
    return errors


def show_review_notes(graph):
    for key, node in graph.items():
        if node.get("benchmarkAvailable") is False:
            print(f"{key}: benchmark advertised but unavailable in Go")
        if node.get("review"):
            print(f"{key}: {node['review']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "impact", "export"])
    parser.add_argument("targets", nargs="*", help="Metric, chart, table or repository-relative path")
    args = parser.parse_args()
    model = json.loads(read(MODEL))
    graph = build(model)
    processes = model["processes"]
    processes["spec_sprint"]["files"]["functional"].extend(
        str(path.relative_to(ROOT)) for path in sorted((ROOT / "semantic/sprints").glob("*.json"))
    )
    if args.action == "check":
        errors = validate(model, graph)
        show_review_notes(graph)
        if errors:
            sys.exit("\n".join(errors))
        print(f"Checked {len(graph)} metrics.")
    elif args.action == "impact":
        selected = impact({**graph, **processes}, set(args.targets))
        if not selected:
            parser.error("No mapped metric found for the supplied targets")
        show_review_notes(selected)
        for key, node in selected.items():
            print(key, node["definition"])
            if "owner" in node:
                print("  Process owner", node["owner"])
            owners = node.get("owners", model["owners"])
            for layer, paths in node["files"].items():
                print(f"  {layer} ({owners[layer]})")
                for path in paths:
                    print(f"    {path}")
    else:
        print(json.dumps({**model, "metrics": graph}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError) as error:
        sys.exit(f"Cannot load semantic model or source: {error}")
