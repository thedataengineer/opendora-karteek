"""Read-only Entity Context Linkage views over typed, source-attributed facts."""
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

CATALOG = json.loads(Path(__file__).with_name("ecl.json").read_text(encoding="utf-8"))
ONTOLOGIES = {
    "functional": ["Persona", "Scenario", "Outcome", "Specification", "BusinessImpact"],
    "design": ["Page", "Organism"],
    "architecture": ["Service"],
    "code": ["Module", "File"],
}


def instant(value):
    if not isinstance(value, str):
        raise ValueError("expected an ISO 8601 timestamp")
    parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    if parsed.tzinfo is None:
        raise ValueError("timestamp needs a UTC offset")
    return parsed.astimezone(timezone.utc)


def signatures():
    allowed = set()
    for name, view in CATALOG.items():
        types, edges = view["types"], view["edges"]
        if (len(types) != len(edges) + 1 or not 0 < len(edges) <= view["max_hops"] <= 7
                or not view["owner"] or min(view["version"], view["fresh_minutes"], view["p95_ms"]) < 1
                or view["temporal"] not in ("as_of", "alert.raised_at")):
            raise ValueError(f"invalid ECL {name}")
        allowed.update(zip(types, edges, types[1:]))
    return allowed


class Graph:
    def __init__(self):
        self.allowed = signatures()
        self.aliases = {}
        self.refresh = {}
        self._seen = set()
        self.nodes = {}
        self.edges = defaultdict(list)

    def add(self, source, relation, target, *, citation, owner, valid_from,
            known_at, confidence, valid_to=None, observations=None, component=None, trace=None):
        # Each endpoint is a pair of (type, canonical ID).
        if any(not isinstance(endpoint, (list, tuple)) or len(endpoint) != 2 for endpoint in (source, target)):
            raise ValueError("expected typed node IDs")
        if (source[0], relation, target[0]) not in self.allowed:
            raise ValueError(f"unsupported crosswalk {relation}")
        for value in (citation, owner, source[1], target[1]):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("missing source, owner or canonical ID")
        if type(confidence) not in (int, float) or not 0 <= confidence <= 1:
            raise ValueError("invalid confidence")
        start = instant(valid_from)
        instant(known_at)
        if valid_to is not None and instant(valid_to) <= start:
            raise ValueError("invalid validity interval")
        for kind, key in (source, target):
            if self.nodes.setdefault(key, kind) != kind:
                raise ValueError(f"conflicting types for {key}")
        identity = (source[1], relation, target[1], component, trace, valid_from, known_at, valid_to, citation)
        if identity in self._seen:
            return
        self._seen.add(identity)
        self.edges[source[1], relation].append({
            "from": source[1], "relation": relation, "to": target[1],
            "citation": citation, "owner": owner, "confidence": confidence,
            "observations": observations,
            **({"component": component, "trace": trace} if component else {}),
            "valid_from": valid_from, "known_at": known_at, "valid_to": valid_to,
        })

    def resolve(self, alias):
        if alias and alias.lower().startswith("github:"):
            alias = alias.lower()
        return self.aliases.get(alias, alias)

    def query(self, name, anchor, *, as_of, version=None, sprint_id=None, component=None, opaque=False):
        anchor = self.resolve(anchor) if CATALOG[name]["types"][0] == "Service" else anchor
        component = self.resolve(component)
        scoped = name in ("delivery_release", "delivery_impact")
        view = CATALOG[name]
        if version is not None and version != view["version"]:
            raise ValueError(f"unknown version of {name}")
        # An opaque query does not reveal whether an unlinked anchor exists elsewhere.
        if not opaque and self.nodes.get(anchor) != view["types"][0]:
            raise ValueError(f"expected a known {view['types'][0]} ID")
        if scoped and component not in self.refresh:
            raise ValueError("delivery queries require a mapped --component")
        at = instant(as_of)
        if view["temporal"] == "alert.raised_at":
            raised = {instant(e["valid_from"]) for e in self.edges[anchor, "AFFECTS"]
                      if instant(e["known_at"]) <= at}
            if len(raised) != 1 or next(iter(raised)) > at:
                raise ValueError("alert needs one known raised_at time")
            at = raised.pop()
        paths = [(anchor, [])]
        for relation, kind in zip(view["edges"], view["types"][1:]):
            following = []
            for key, path in paths:
                for edge in self.edges.get((key, relation), []):
                    if scoped and (edge.get("component") != component or not edge.get("trace")
                                   or (path and edge["trace"] != path[0]["trace"])):
                        continue
                    target = edge["to"]
                    if self.nodes[target] != kind:
                        continue
                    if kind == "SpecSprint" and sprint_id and target != sprint_id:
                        continue
                    if instant(edge["valid_from"]) > at or instant(edge["known_at"]) > at:
                        continue
                    if edge["valid_to"] and at >= instant(edge["valid_to"]):
                        continue
                    if len(following) >= 500:
                        raise ValueError("ECL path limit exceeded, narrow the input")
                    following.append((target, path + [edge]))
            paths = following
        updated = self.refresh.get(component) if scoped else None
        if not scoped and paths:
            updated = min((edge["known_at"] for _, path in paths for edge in path), key=instant)
        age = (at - instant(updated)).total_seconds() if updated else None
        freshness = ("unknown" if age is None or age < 0 else
                     "stale" if age > view["fresh_minutes"] * 60 else "fresh")
        return {"ecl": name, "version": view["version"], "owner": view["owner"],
                "anchor": anchor, "as_of": at.isoformat(),
                "governance": {"freshness": freshness, "fresh_minutes": view["fresh_minutes"],
                               "p95_target_ms": view["p95_ms"]},
                "results": [{"id": key, "path": path} for key, path in paths]}

    @classmethod
    def restore(cls, archive):
        """Replay the recorded edge times without stamping facts with the current time."""
        if archive["catalog"] != CATALOG or archive["ontologies"] != ONTOLOGIES:
            raise ValueError("archive requires its original ECL catalog and ontology versions")
        graph = cls()
        graph.aliases = archive.get("aliases", {})
        graph.refresh = archive.get("refresh", {})
        for fact in archive["edges"]:
            edge = fact.copy()
            source, target = edge.pop("from"), edge.pop("to")
            graph.add((archive["nodes"][source], source), edge.pop("relation"),
                      (archive["nodes"][target], target), **edge)
        if any(graph.nodes.get(ref) != "Service" for ref in [*graph.aliases.values(), *graph.refresh]):
            raise ValueError("unresolved service in archive")
        return graph

    def export(self):
        return {"aliases": self.aliases, "refresh": self.refresh,
                "ontologies": ONTOLOGIES, "catalog": CATALOG, "nodes": self.nodes,
                "edges": [e for group in self.edges.values() for e in group]}


def add_sprint(graph, row, now):
    anchor = row["entity_ref"] or f"opendora:project:{row['project']}"
    sprint = f"opendora:sprint:{row['project']}:{row['sprint']}"
    source = ("SpecSprint", sprint)
    fact = dict(owner="Product Owner", valid_from=row["end"],
                known_at=row["recorded_at"] or now, confidence=1)
    graph.add(("Service", anchor), "HAS_SPRINT", source, citation=sprint,
              observations={k: row[k] for k in ("accepted_per_40h", "accepted", "pending", "person_hours")},
              **fact)
    for group in row["alignment"]:
        for check in group["checks"]:
            if check["status"] == "fail":
                ref = f"{sprint}#/reviews/{check['id']}"
                graph.add(source, "FAILED_CHECK", ("CheckResult", ref), citation=ref,
                          **dict(fact, owner="Security reviewer"))
    return anchor, sprint
