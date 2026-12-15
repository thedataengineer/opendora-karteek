# Working on OpenDORA metrics

Before changing a DORA metric, run `python3 semantic/graph.py impact <target>`
with a metric ID, chart ID, source table or repository-relative file path.
Read the linked definition and review notes. Check shared dependencies and
trace unmapped changes directly in the source.

Keep [the metric model](semantic/metrics.json) and its file mappings in sync
with the change. Run `python3 semantic/graph.py check`, the tests described in
[the workflow](semantic/README.md) and the affected application tests.
Report any remaining discrepancies or unverified behavior.
