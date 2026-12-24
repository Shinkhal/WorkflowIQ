"""Integration tests for the opt-in, report-backed FastAPI boundary."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from aiml.process_mining.report_contract import REQUIRED_REPORTS
from backend.app.main import app

TOKEN = "local-test-token-not-a-real-credential"
RUN = "process_mining-run-test"
PREFIX = "/api/v1/process-mining/runs"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
CUTOFF = "2016-09-16T15:03:25+00:00"


class TestProcessAnalyticsAPI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name).resolve()
        self.directory = root / RUN
        self.directory.mkdir()
        env = patch.dict(os.environ, {
            "WORKFLOWIQ_REPORT_ROOT": str(root),
            "WORKFLOWIQ_REPORT_RUNS": RUN,
            "WORKFLOWIQ_ANALYTICS_TOKEN": TOKEN,
        })
        env.start()
        self.addCleanup(env.stop)
        for name in REQUIRED_REPORTS:
            path = self.directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"unserved fixture")
        self.write_json("discovery_summary.json", {
            "snapshot": "/private/source", "total_events": 300, "total_cases": 100,
            "unique_activities": 3, "unique_lifecycle_transitions": 2,
            "unique_variants": 4, "unique_transitions": 2, "total_transitions": 200,
            "average_events_per_case": 3.0,
        })
        self.write_json("models/model_summary.json", {
            "snapshot": "/private/source", "cutoff_utc": CUTOFF,
            "algorithm": "Inductive Miner", "activity_projection": "A_*",
            "noise_threshold": 0.1, "eligible_completed_cases": 100,
            "training_cases": 60, "test_cases": 30, "excluded_crossing_cases": 10,
            "excluded_open_cases": 0, "training_events": 180, "petri_net_places": 4,
            "petri_net_transitions": 3, "petri_net_arcs": 6,
            "visible_transitions": 3, "silent_transitions": 0,
            "model_provenance": {"private": "do not expose"},
        })
        self.write_json("conformance/conformance_summary.json", {
            "evaluated_cases": 30, "fitting_cases": 25, "non_fitting_cases": 5,
            "fitting_cases_pct": 83.333, "average_trace_fitness": 0.95,
            "log_fitness": 0.95, "precision": 0.9, "total_missing_tokens": 5,
            "total_remaining_tokens": 5, "total_consumed_tokens": 100,
            "total_produced_tokens": 100, "cases_without_a_complete": 5,
            "evaluation_split": "chronological_test", "cutoff_utc": CUTOFF,
            "activity_projection": "A_*",
        })
        self.write("activity_statistics.csv",
                   "activity,event_count,case_count\nA,100,80\nB,20,20\nrare,1,1\n")
        self.write("bottleneck_candidates.csv",
                   "activity,next_activity,frequency,case_count,mean_hours,median_hours,"
                   "p90_hours,max_hours,aggregate_elapsed_hours,median_delay_rank,p90_delay_rank\n"
                   "A,B,20,20,5.0,4.0,7.0,8.0,100.0,1,1\n")
        self.write("activity_resources.csv",
                   "activity,event_count,assigned_events,unique_resources,unique_cases\n"
                   "A,100,90,5,80\n")
        self.write("conformance/conformance_by_outcome.csv",
                   "terminal_activity,total_cases,fitting_cases,average_fitness,fitting_rate_pct\n"
                   "A_Pending,20,18,0.97,90.0\nA_Denied,9,7,0.9,77.777\n")
        self.publish_manifest()
        self.client = TestClient(app)

    def write(self, name, value):
        (self.directory / name).write_text(value, encoding="utf-8")

    def write_json(self, name, value):
        self.write(name, json.dumps(value))

    def publish_manifest(self, **overrides):
        files = {}
        for name in REQUIRED_REPORTS:
            raw = (self.directory / name).read_bytes()
            files[name] = {"size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.write_json("run_manifest.json", {
            "manifest_version": "1.0", "report_contract_version": "1.0",
            "generated_at_utc": CUTOFF, "output_file_count": len(files),
            "output_files": files, **overrides,
        })

    def request(self, suffix=""):
        return self.client.get(f"{PREFIX}/{RUN}{suffix}", headers=AUTH)

    def test_health_unaffected_and_analytics_disabled(self):
        with patch.dict(os.environ, {"WORKFLOWIQ_ANALYTICS_TOKEN": ""}):
            self.assertEqual(self.client.get("/health").status_code, 200)
            self.assertEqual(self.client.get(PREFIX).status_code, 503)

    def test_access_token_required(self):
        self.assertEqual(self.client.get(PREFIX).status_code, 401)
        self.assertEqual(self.client.get(PREFIX, headers={
            "Authorization": "Bearer incorrect"
        }).status_code, 401)

    def test_run_listing_only_approved(self):
        (self.directory.parent / "unapproved").mkdir()
        response = self.client.get(PREFIX, headers=AUTH)
        self.assertEqual(response.json(), {"run_ids": [RUN]})
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.client.get(PREFIX + "/unapproved/summary",
                                         headers=AUTH).status_code, 404)

    def test_summary_excludes_internal_metadata(self):
        response = self.request("/summary")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["report_contract_version"], "1.0")
        self.assertEqual(body["discovery"]["total_cases"], 100)
        self.assertEqual(body["conformance"]["fitting_cases"], 25)
        self.assertNotIn("snapshot", body["discovery"])
        self.assertNotIn("model_provenance", body["model"])
        self.assertNotIn("/private/source", response.text)

    def test_pagination_and_small_cohort_filter(self):
        response = self.request("/activities?offset=1&limit=1")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["total"], 2)
        self.assertEqual(body["minimum_case_support"], 10)
        self.assertEqual(body["items"], [{"activity": "B", "event_count": 20, "case_count": 20}])
        self.assertEqual(self.request("/activities?limit=101").status_code, 422)
        self.assertEqual(self.request("/activities?offset=-1").status_code, 422)
        self.assertEqual(self.request("/activities?offset=9").json()["items"], [])

    def test_aggregate_endpoints(self):
        self.assertEqual(self.request("/bottlenecks").json()["items"][0]["median_hours"], 4.0)
        resource = self.request("/resource-summary").json()["items"][0]
        self.assertEqual(resource["unique_resources"], 5)
        self.assertNotIn("resource_id", resource)
        outcome = self.request("/conformance").json()
        self.assertEqual(outcome["metric_scope"], "chronological_test")
        self.assertEqual(len(outcome["items"]), 1)

    def test_report_digest_mismatch(self):
        self.write("activity_statistics.csv",
                   "activity,event_count,case_count\nX,100,80\nB,20,20\nrare,1,1\n")
        response = self.request("/activities")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json(), {"detail": "Published report is invalid"})

    def test_malformed_report_with_matching_hash(self):
        self.write("activity_statistics.csv", "activity,event_count,case_count\nA,NaN,20\n")
        self.publish_manifest()
        self.assertEqual(self.request("/activities").status_code, 409)

    def test_manifest_version_and_inventory(self):
        self.publish_manifest(report_contract_version="2.0")
        self.assertEqual(self.request("/summary").status_code, 409)
        self.publish_manifest(output_files={})
        self.assertEqual(self.request("/summary").status_code, 409)

    def test_summary_reconciliation(self):
        path = self.directory / "discovery_summary.json"
        summary = json.loads(path.read_text(encoding="utf-8"))
        summary["total_transitions"] = 199
        self.write_json("discovery_summary.json", summary)
        self.publish_manifest()
        self.assertEqual(self.request("/summary").status_code, 409)

    def test_missing_artifact_and_no_raw_access(self):
        (self.directory / "activity_statistics.csv").unlink()
        self.assertEqual(self.request("/activities").status_code, 409)
        for suffix in ("/resource_workload.csv", "/conformance/case_conformance.csv",
                       "/visuals/application_dfg.svg", "/variants"):
            self.assertEqual(self.request(suffix).status_code, 404)

    def test_traversal_and_symlink(self):
        response = self.client.get(PREFIX + "/%2e%2e%2fprivate/summary", headers=AUTH)
        self.assertEqual(response.status_code, 404)
        path = self.directory / "activity_statistics.csv"
        outside = self.directory.parent / "outside.csv"
        outside.write_bytes(path.read_bytes())
        path.unlink()
        try:
            path.symlink_to(outside)
        except OSError:
            self.skipTest("Symlinks unavailable in this environment")
        self.assertEqual(self.request("/activities").status_code, 409)


if __name__ == "__main__":
    unittest.main()
