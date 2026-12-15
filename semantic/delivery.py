"""Reviewed, component-scoped delivery paths from a file or a Neo4j projection."""
import base64
import json
import os
import re
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from urllib.parse import urlsplit

if __package__:
    from .ecl import CATALOG, instant
    from .evidence import unique_fields
else:
    from ecl import CATALOG, instant
    from evidence import unique_fields


# Each relationship must belong to the same delivery. A shared service alone
# is insufficient evidence that a particular release implemented a spec.
QUERY = """
MATCH p=(o:Outcome)-[:SPECIFIED_BY]->(:Specification)-[:DESIGNED_AS]->(:Page)
        -[:SERVED_BY]->(s:Service {entity_ref: $entity})-[:IMPLEMENTED_BY]->(:Module)
        -[:SHIPPED_IN]->(d:Deployment)
WHERE all(r IN relationships(p) WHERE r.trace = d.trace)
OPTIONAL MATCH (d)-[a:LINKED_INCIDENT]->(i:Incident)-[b:HAS_IMPACT]->(impact:BusinessImpact)
WHERE a.trace = d.trace AND b.trace = d.trace
RETURN s.entity_ref AS entity_ref, s.github AS github, s.devlake AS devlake,
       s.id AS skg, s.refreshed_at AS refreshed_at, d.trace AS trace,
       d.owner AS owner, d.citation AS citation, d.confidence AS confidence,
       d.valid_from AS valid_from, d.known_at AS known_at,
       [n IN nodes(p) | n.id] AS release,
       CASE WHEN impact IS NULL THEN null ELSE
        {incident: i.id, impact: impact.id, citation: b.citation,
         known_at: b.known_at, valid_from: b.valid_from} END AS consequence
ORDER BY d.trace, i.id, impact.id LIMIT 501
"""


def fetch(entity):
    """Read one explicitly configured service. Never forward credentials to redirects."""
    if not isinstance(entity, str) or not re.fullmatch(r"component:[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*", entity):
        raise ValueError("live reads require a canonical component reference")
    url = urlsplit(os.environ.get("OPENDORA_SKG_URL", ""))
    local = url.hostname in ("127.0.0.1", "::1")
    if (not url.hostname or url.username is not None or url.query or url.fragment
            or url.path not in ("", "/") or url.scheme not in (["https", "http"] if local else ["https"])):
        raise ValueError("OPENDORA_SKG_URL must be an HTTPS origin (HTTP only on loopback)")
    database = os.environ.get("OPENDORA_SKG_DATABASE", "neo4j")
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", database) or database in (".", ".."):
        raise ValueError("invalid SKG database")
    user, password = os.environ.get("OPENDORA_SKG_USER"), os.environ.get("OPENDORA_SKG_PASSWORD")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if user and password:
        headers["Authorization"] = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()
    elif not local or user or password:
        raise ValueError("configure a read-only SKG user and password")
    connection = HTTPSConnection if url.scheme == "https" else HTTPConnection
    client = connection(url.hostname, url.port, timeout=10)
    try:
        body = json.dumps({"statement": QUERY, "parameters": {"entity": entity}, "accessMode": "READ"})
        client.request("POST", f"/db/{database}/query/v2", body, headers)
        response = client.getresponse()
        if response.status not in (200, 202):
            raise ValueError(f"SKG read failed (HTTP {response.status})")
        payload = response.read(4_194_305)
        if len(payload) > 4_194_304:
            raise ValueError("SKG response exceeds 4 MiB")
        data = json.loads(payload, object_pairs_hook=unique_fields)
        if not isinstance(data, dict) or data.get("errors"):
            raise ValueError("SKG rejected the delivery projection query")
        fields = data["data"]["fields"]
        values = data["data"]["values"]
        if (not isinstance(fields, list) or len(set(fields)) != len(fields)
                or not isinstance(values, list) or len(values) > 500
                or any(not isinstance(row, list) or len(row) != len(fields) for row in values)):
            raise ValueError("invalid or oversized SKG result")
        rows = [dict(zip(fields, row)) for row in values]
        if not rows or any(row["entity_ref"] != entity for row in rows):
            raise ValueError("no matching SKG component delivery projection")
        return rows
    except HTTPException as error:
        raise ValueError("invalid SKG response") from error
    finally:
        client.close()


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/@-]{0,199}", value):
        raise ValueError("expected a publishable identifier or citation")
    return value


def add_deliveries(graph, rows, now):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 500:
        raise ValueError("expected 1–500 delivery records")
    seen = {}
    incident_links = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("expected a delivery object")
        entity = label(row["entity_ref"])
        if not re.fullmatch(r"component:[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*", entity):
            raise ValueError("expected canonical Backstage component")
        repo = label(row["github"]).lower()
        if not re.fullmatch(r"[a-z0-9_.-]+/[a-z0-9_.-]+", repo):
            raise ValueError("expected GitHub owner/repository")
        aliases = (f"github:{repo}", "devlake:" + label(row["devlake"]), "skg:" + label(row["skg"]))
        for alias in aliases:
            if graph.aliases.setdefault(alias, entity) != entity:
                raise ValueError(f"ambiguous alias {alias}")
        refreshed = row["refreshed_at"]
        if instant(refreshed) > instant(now):
            raise ValueError("future refresh time")
        if graph.refresh.setdefault(entity, refreshed) != refreshed:
            raise ValueError("mixed refresh times for one component")
        release = row["release"]
        if not isinstance(release, list) or len(release) != 6 or release[3] != row["skg"]:
            raise ValueError("delivery service does not match the SKG identity")
        trace = label(row["trace"])
        key = (entity, trace)
        common = {k: v for k, v in row.items() if k != "consequence"}
        if key in seen and seen[key] != common:
            raise ValueError("conflicting release for one trace")
        if not isinstance(row["owner"], str) or not row["owner"].strip():
            raise ValueError("delivery owner required")
        props = dict(owner=row["owner"], confidence=row["confidence"], component=entity, trace=trace)

        def connect(view, ids, fact, first=0):
            start, known = instant(fact["valid_from"]), instant(fact["known_at"])
            if not instant(row["valid_from"]) <= start <= known <= instant(refreshed):
                raise ValueError("delivery chronology is inconsistent")
            types = CATALOG[view]["types"]
            for i, relation in enumerate(CATALOG[view]["edges"][first:]):
                graph.add((types[first+i], ids[i]), relation, (types[first+i+1], ids[i+1]),
                          citation=label(fact["citation"]), valid_from=fact["valid_from"],
                          known_at=fact["known_at"], **props)

        if key not in seen:
            ids = [entity if i == 3 else label(value) for i, value in enumerate(release)]
            connect("delivery_release", ids, row)
            seen[key] = common
        consequence = row["consequence"]
        if consequence is not None:
            # An incident can have multiple impacts. Its incoming link must be unique.
            incident_key = (entity, trace, label(consequence["incident"]))
            reference = (consequence["known_at"], consequence["valid_from"], consequence["citation"])
            if incident_links.setdefault(incident_key, reference) != reference:
                raise ValueError("conflicting incident provenance within one change")
            connect("delivery_impact", [release[-1], label(consequence["incident"]),
                                        label(consequence["impact"])], consequence, first=5)


def explore(graph, entity, at):
    """Expose only paths for this exact catalog component and no raw sprint records."""
    if entity not in graph.refresh:
        raise ValueError(f"unmapped delivery component {entity}")
    traces = []
    starts = sorted({source for source, relation in graph.edges if relation == "SPECIFIED_BY"
                     and any(e.get("component") == entity for e in graph.edges[source, relation])})
    for start in starts:
        impacts = graph.query("delivery_impact", start, as_of=at, component=entity)["results"]
        releases = graph.query("delivery_release", start, as_of=at, component=entity)["results"]
        completed = {hit["path"][0]["trace"] for hit in impacts}
        for result in impacts + [r for r in releases if r["path"][0]["trace"] not in completed]:
            path = result["path"]
            name = "delivery_impact" if len(path) == 7 else "delivery_release"
            view = CATALOG[name]
            traces.append({
                "trace": path[0]["trace"], "view": name, "version": view["version"],
                "owner": view["owner"], "fresh_minutes": view["fresh_minutes"],
                "nodes": [{"type": kind, "id": value} for kind, value in
                          zip(view["types"], [start] + [edge["to"] for edge in path])],
                "steps": [{k: edge[k] for k in ("relation", "citation", "valid_from", "known_at", "confidence")}
                          for edge in path],
            })
    refreshed = graph.refresh[entity]
    return {"entity": entity, "as_of": instant(at).isoformat(), "refreshed_at": refreshed if instant(refreshed) <= instant(at) else None,
            "paths": traces}


SUMMARIES = {
    "linked_consequence": "A release is linked to a recorded incident and business effect.",
    "linked_release": "A release is linked to this outcome.",
    "release_without_known_consequence": "A release is linked, with no consequence recorded by the cutoff. "
                                         "This does not show the release was incident-free.",
    "no_linked_release": "No release was linked to this outcome for this component by the cutoff.",
}


def explain(graph, name, anchor, *, as_of, component, version=None):
    """Describe the evidence behind a delivery query, using the same traversal and cutoff."""
    if name not in ("delivery_release", "delivery_impact"):
        raise ValueError("explanations support the delivery queries")

    def query(view):
        return graph.query(view, anchor, as_of=as_of, component=component, opaque=True,
                           version=version if view == name else None)

    output = query(name)
    found = [("linked_consequence" if name == "delivery_impact" else "linked_release", hit["path"])
             for hit in output["results"]]
    if name == "delivery_impact":
        linked = {path[0]["trace"] for _, path in found}
        found += [("release_without_known_consequence", hit["path"]) for hit in query("delivery_release")["results"]
                  if hit["path"][0]["trace"] not in linked]
    status = found[0][0] if found else "no_linked_release"
    return {
        "ecl": name, "version": output["version"], "component": graph.resolve(component), "anchor": anchor,
        "as_of": output["as_of"], "status": status, "freshness": output["governance"]["freshness"],
        "summary": SUMMARIES[status],
        "paths": [{"trace": path[0]["trace"], "status": state, "edges": [
            {k: edge[k] for k in ("from", "relation", "to", "citation", "confidence", "valid_from", "known_at")}
            for edge in path]} for state, path in found],
    }


def require_fresh(view, at):
    if not view["paths"] or not view["refreshed_at"]:
        raise ValueError("delivery paths unavailable or undated")
    age = (instant(at) - instant(view["refreshed_at"])).total_seconds()
    if any(age < 0 or age > p["fresh_minutes"] * 60 for p in view["paths"]):
        raise ValueError("delivery freshness target not met")
