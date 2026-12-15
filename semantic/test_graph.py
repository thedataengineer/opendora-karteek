import json
import unittest
from unittest.mock import patch

import graph


class GraphTest(unittest.TestCase):
    def setUp(self):
        self.model = json.loads(graph.read(graph.MODEL))
        self.nodes = graph.build(self.model)

    def test_shared_and_specific_impacts(self):
        self.assertEqual(set(graph.impact(self.nodes, {"issues"})), {"mttr", "cfr"})
        self.assertEqual(set(graph.impact(self.nodes, {"df_average"})), {"df"})
        self.assertEqual(set(graph.impact(self.nodes, {graph.SPEC})), set(self.nodes))
        sql = f"{graph.SQL}/monthly_mltc.sql"
        self.assertEqual(set(graph.impact(self.nodes, {sql})), {"mltc"})
        self.assertFalse(graph.impact(self.nodes, {"unmapped"}))

    def test_benchmark_availability_must_match_api(self):
        self.nodes["cfr"]["benchmarkAvailable"] = not self.nodes["cfr"]["benchmarkAvailable"]
        errors = graph.validate(self.model, self.nodes)
        self.assertTrue(any("benchmark handler" in e for e in errors))
        self.assertTrue(any("benchmark validation" in e for e in errors))

    def test_detects_drift_in_source_files(self):
        original = graph.read
        changes = {
            f"{graph.DASH}/DashboardComponent.tsx": ('type="df_count"', 'type="unknown"'),
            graph.SPEC: ("- df_average", "- unknown"),
            f"{graph.SQL}/weekly_cfr.sql": ("project_issue_metrics", "unknown"),
            f"{graph.API}/service/metric_mltc_service.go": ("WeeklyMltcSql", "MonthlyMltcSql"),
        }

        def changed(path):
            content = original(path)
            return content.replace(*changes[path]) if path in changes else content

        with patch.object(graph, "read", changed):
            errors = graph.validate(self.model, self.nodes)
        for message in ("Dashboard charts", "OpenAPI /dora/api/metric type",
                        "weekly_cfr.sql missing source", "mltc weekly should use"):
            self.assertTrue(any(message in e for e in errors), errors)

    def test_owner_required(self):
        self.model["owners"]["functional"] = ""
        self.assertIn("Missing owner for functional", graph.validate(self.model, self.nodes))
