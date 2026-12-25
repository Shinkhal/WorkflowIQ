"""Integration tests for the opt-in, report-backed FastAPI boundary."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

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
        self.write("process_variants.csv", "variant,case_count,percentage,activity_count\n"
                   "A → B,20,20.0,2\nA → C,10,10.0,2\nrare → B,2,2.0,2\n")
        self.write("transition_statistics.csv",
                   "activity,next_activity,frequency,case_count,mean_hours,median_hours,"
                   "p90_hours,max_hours\nA,B,20,20,1.0,1.0,2.0,3.0\n")
        self.write("lifecycle_statistics.csv",
                   "activity,lifecycle,event_count,case_count\nA,,20,20\n")
        repeats = ("activity,affected_cases,total_occurrences,repeated_cases,extra_occurrences,"
                   "max_occurrences,repeat_rate_pct\n")
        self.write("application_repeats.csv", repeats + "A,20,30,10,10,2,50.0\n"
                   "rare,20,21,1,1,2,5.0\n")
        self.write("work_schedule_repeats.csv", repeats + "W,20,30,10,10,2,50.0\n")
        self.write("operational_impact.csv",
                   "feature,cohort,total_cases,completed_cases,open_cases,tat_observations,"
                   "mean_tat_days,median_tat_days,p90_tat_days,cancelled_cases,denied_cases,"
                   "pending_cases,cancellation_rate_pct\n"
                   "validation_count,0,20,20,0,20,1.0,1.0,2.0,10,0,10,50.0\n"
                   "validation_count,1,20,5,15,5,1.0,1.0,2.0,1,0,4,20.0\n"
                   "validation_count,2+,2,2,0,2,1.0,1.0,2.0,0,0,2,0.0\n")
        self.write("impact_by_outcome.csv",
                   "feature,cohort,case_status,case_count,mean_tat_hours,median_tat_hours,"
                   "p90_tat_hours\nvalidation_count,0,pending,10,1.0,1.0,2.0\n"
                   "validation_count,1,denied,2,1.0,1.0,2.0\n")
        self.write("resource_handoffs.csv",
                   "activity,next_activity,comparable_transitions,handoff_count,comparable_cases,"
                   "handoff_cases,handoff_rate_pct\nA,B,20,10,20,10,50.0\n"
                   "A,C,20,1,20,1,5.0\n")
        self.write("conformance/deviation_patterns.csv",
                   "terminal_activity,variant,case_count,mean_fitness,missing_tokens,"
                   "remaining_tokens\nA_Denied,A → B,10,0.9,10,10\n"
                   "A_Denied,rare,2,0.9,2,2\n")
        svg = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
               '"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">\n'
               '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
               '<g><title>Process map</title><path fill="none" stroke="black" '
               'd="M0 0 L10 10"/></g></svg>')
        for name in REQUIRED_REPORTS:
            if name.endswith(".svg"):
                self.write(name, svg)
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
                       "/visuals/application_dfg.svg"):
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


    def test_variants_filter_sort_and_pagination(self):
        response = self.request("/variants?activity=A&sort=case_count_asc&limit=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 2)
        self.assertEqual(response.json()["items"][0]["case_count"], 10)
        self.assertEqual(self.request("/variants?activity=rare").json()["total"], 0)
        self.assertEqual(self.request("/variants?activity=A&offset=1&limit=1")
                         .json()["items"][0]["case_count"], 10)
        self.assertEqual(self.request("/variants?sort=invalid").status_code, 422)

    def test_large_variants_report_is_supported(self):
        # Real full-dataset variants exceed the original 8 MiB bound.
        long_variant = "A → " * 20000 + "B"
        rows = [f"{long_variant},1,0.1,20001\n"] * 100
        self.write("process_variants.csv",
                   "variant,case_count,percentage,activity_count\n"
                   + "A → B,20,20.0,2\n" + "".join(rows))
        self.assertGreater((self.directory / "process_variants.csv").stat().st_size, 8 * 1024**2)
        self.publish_manifest()
        response = self.request("/variants")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 1)

    def test_transition_and_nullable_lifecycle(self):
        self.assertEqual(self.request("/transitions").json()["items"][0]["mean_hours"], 1.0)
        self.assertIsNone(self.request("/lifecycle").json()["items"][0]["lifecycle"])

    def test_rework_modes_and_rare_repeat_filter(self):
        self.assertEqual(self.request("/rework").json()["total"], 1)
        self.assertEqual(self.request("/rework?kind=work_schedule").json()["items"][0]["activity"],
                         "W")
        self.assertEqual(self.request("/rework?kind=unknown").status_code, 422)

    def test_impact_support_filter_and_metrics(self):
        response = self.request("/impact?feature=validation_count")
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["metric_scope"], "decision_bounded_cohorts")
        self.assertEqual(body["total"], 2)
        self.assertEqual(body["items"][0]["median_tat_days"], 1.0)
        self.assertIsNone(body["items"][1]["median_tat_days"])
        self.assertIsNone(body["items"][1]["cancellation_rate_pct"])
        response = self.request("/impact/by-outcome")
        self.assertEqual(response.json()["total"], 1)
        self.assertEqual(response.json()["items"][0]["case_status"], "pending")

    def test_handoff_and_deviation_case_support(self):
        self.assertEqual(self.request("/resource-handoffs").json()["total"], 1)
        response = self.request("/deviations")
        self.assertEqual(response.json()["total"], 1)
        self.assertEqual(response.json()["metric_scope"], "chronological_test")
        self.assertNotIn("case_id", response.json()["items"][0])

    def test_metadata_and_visual_inventory(self):
        body = self.request("/metadata").json()
        self.assertEqual(body["output_file_count"], 29)
        visual_ids = self.request("/visuals").json()["visual_ids"]
        self.assertEqual(len(visual_ids), 7)
        self.assertEqual(body["visual_ids"], visual_ids)
        self.assertNotIn("snapshot", body)
        self.assertNotIn("inventory", body)

    def test_all_named_visuals_are_static_and_protected(self):
        for name in self.request("/visuals").json()["visual_ids"]:
            with self.subTest(name=name):
                response = self.request("/visuals/" + name)
                self.assertEqual(response.status_code, 200)
                self.assertIn("image/svg+xml", response.headers["content-type"])
                self.assertIn("sandbox", response.headers["content-security-policy"])
                self.assertEqual(response.headers["x-content-type-options"], "nosniff")
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertNotIn(b"<!DOCTYPE", response.content)
                self.assertTrue(ElementTree.fromstring(response.content).tag.endswith("svg"))

    def test_visual_rejects_active_markup_with_matching_hash(self):
        cases = [
            '<script>alert(1)</script>',
            '<foreignObject/>',
            '<g onload="alert(1)"/>',
            '<a href="https://example.com"><text>link</text></a>',
            '<image href="https://example.com/x.png"/>',
            '<path fill="url(https://example.com/x)"/>',
            '<g style="fill:red"/>',
            '<animate attributeName="x"/>',
        ]
        for markup in cases:
            with self.subTest(markup=markup):
                self.write("frequency_dfg.svg",
                           '<svg xmlns="http://www.w3.org/2000/svg">' + markup + '</svg>')
                self.publish_manifest()
                self.assertEqual(self.request("/visuals/frequency-dfg").status_code, 409)

    def test_visual_rejects_entities_and_processing_instructions(self):
        for preamble in [
            '<!DOCTYPE svg [<!ENTITY x "injected">]>',
            '<?xml-stylesheet href="https://example.com/x.css"?>',
        ]:
            with self.subTest(preamble=preamble):
                self.write("frequency_dfg.svg", preamble +
                           '<svg xmlns="http://www.w3.org/2000/svg"/>')
                self.publish_manifest()
                self.assertEqual(self.request("/visuals/frequency-dfg").status_code, 409)

    def test_visual_hash_and_unknown_id(self):
        self.assertEqual(self.request("/visuals/not-a-visual").status_code, 404)
        self.write("frequency_dfg.svg", '<svg xmlns="http://www.w3.org/2000/svg"/>')
        self.assertEqual(self.request("/visuals/frequency-dfg").status_code, 409)

    def test_new_endpoints_require_auth_and_restricted_files_unavailable(self):
        for suffix in ("/variants", "/rework", "/impact", "/resource-handoffs",
                       "/deviations", "/metadata", "/visuals/frequency-dfg"):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.client.get(f"{PREFIX}/{RUN}{suffix}").status_code, 401)
        for suffix in ("/handoff-durations", "/resource_workload.csv",
                       "/conformance/case_conformance.csv", "/visuals/frequency_dfg.svg"):
            self.assertEqual(self.request(suffix).status_code, 404)

if __name__ == "__main__":
    unittest.main()
