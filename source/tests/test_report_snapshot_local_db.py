import gzip
import hashlib
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from policy_content_server import PolicyContentState, mysql_string_literal, sample_db_host, sample_db_port


RUN_LOCAL_DB_TESTS = os.getenv("RUN_LOCAL_REPORT_SNAPSHOT_DB_TESTS") == "1"


class LocalSnapshotState(PolicyContentState):
    def __init__(self):
        self.report_task_tables_ready = False
        self.args = SimpleNamespace(host="127.0.0.1", port=8876)
        self.called_item_keys: list[str] = []

    def start_report_task_async(self, report_id: str) -> None:
        return None

    def call_report_task_step(self, step):
        item_key = str(step.get("key") or "")
        self.called_item_keys.append(item_key)
        if item_key.startswith("dify-"):
            return {"ok": True, "answer": f"synthetic snapshot for {item_key}"}
        if item_key.startswith("section-analysis-"):
            return {"ok": True, "data": {"content": f"synthetic snapshot for {item_key}"}}
        if item_key in {"industry-scale", "national-demand-analysis", "province-school-analysis"}:
            return {"ok": True, "data": {"content": f"synthetic snapshot for {item_key}"}}
        if item_key == "position-capability-profiles":
            return {
                "ok": True,
                "data": {
                    "items": [
                        {"positionId": 84, "positionTitle": "电力巡检飞手"},
                        {"positionId": 85, "positionTitle": "电力巡检数据分析师"},
                    ],
                    "count": 2,
                },
            }
        if item_key == "province-school-distribution":
            return {
                "ok": True,
                "data": {
                    "school_details": [],
                    "school_detail_total": 0,
                    "school_detail_limit": 10,
                },
            }
        return {"ok": True, "data": {"itemKey": item_key, "rows": []}}


@unittest.skipUnless(RUN_LOCAL_DB_TESTS, "set RUN_LOCAL_REPORT_SNAPSHOT_DB_TESTS=1 to run local DB integration")
class ReportSnapshotLocalDatabaseTest(unittest.TestCase):
    def setUp(self):
        self.assertIn(sample_db_host(), {"127.0.0.1", "localhost"})
        self.assertEqual("3307", str(sample_db_port()))
        self.state = LocalSnapshotState()
        self.report_id = ""

    def tearDown(self):
        if self.report_id:
            self.state.delete_report_task("local-validation", self.report_id)

    def test_full_snapshot_lifecycle(self):
        selection = {
            "major_id": "1",
            "major_title": "无人机应用技术",
            "region": "西北",
            "region_area": "西北",
            "province": "陕西省",
            "grade": "3",
            "grade_label": "高职",
            "position_ids": "84,85",
            "position_titles": "电力巡检数据分析师、电力巡检飞手",
        }
        task = self.state.create_report_task(
            "local-validation",
            selection,
            force_new=True,
            owner_id="integration-test",
        )
        self.report_id = task["reportId"]
        self.assertEqual("local-validation", task["tenantId"])
        self.assertEqual("integration-test", task["ownerId"])
        self.assertIsNone(self.state.get_report_task("other-tenant", self.report_id))

        self.assertTrue(self.state.claim_report_task_generation(self.report_id, "claim-a"))
        self.assertFalse(self.state.claim_report_task_generation(self.report_id, "claim-b"))
        self.state.release_report_task_generation_claim(self.report_id, "claim-a")

        self.state.run_report_task_generation(self.report_id)
        completed = self.state.get_report_task("local-validation", self.report_id)
        self.assertIsNotNone(completed)
        failed_items = [
            {"key": item.get("key"), "error": item.get("error")}
            for item in completed.get("items", [])
            if item.get("status") == "failed"
        ]
        self.assertEqual(
            "completed",
            completed["status"],
            {"taskError": completed.get("error"), "failedItems": failed_items},
        )
        self.assertEqual(completed["totalSteps"], completed["completedSteps"])
        self.assertGreaterEqual(completed["totalSteps"], 40)
        self.assertTrue(all(item["attemptCount"] == 1 for item in completed["items"]))

        manifest = self.state.get_report_task_snapshot_manifest("local-validation", self.report_id)
        self.assertIsNotNone(manifest)
        self.assertTrue(manifest["snapshotReady"])
        self.assertEqual(manifest["requiredCount"], manifest["snapshotCount"])
        self.assertGreater(manifest["totalUncompressedBytes"], 0)
        self.assertGreater(manifest["totalCompressedBytes"], 0)

        item_keys = [item["key"] for item in manifest["items"]]
        snapshot = self.state.get_report_task_snapshot_items(
            "local-validation",
            self.report_id,
            item_keys,
        )
        self.assertEqual({}, snapshot["errors"])
        self.assertEqual(set(item_keys), set(snapshot["items"]))

        bundle_metadata = self.state.build_report_task_snapshot_bundle(
            "local-validation",
            self.report_id,
        )
        self.assertIsNotNone(bundle_metadata)
        bundle_path = Path(bundle_metadata["path"])
        compressed = bundle_path.read_bytes()
        raw = gzip.decompress(compressed)
        bundle = json.loads(raw.decode("utf-8"))
        self.assertEqual(self.report_id, bundle["reportId"])
        self.assertEqual("local-validation", bundle["tenantId"])
        self.assertEqual(set(item_keys), set(bundle["items"]))
        self.assertEqual(len(item_keys), bundle_metadata["snapshotCount"])
        self.assertEqual(hashlib.sha256(raw).hexdigest(), bundle_metadata["payloadSha256"])
        self.assertEqual(hashlib.sha256(compressed).hexdigest(), bundle_metadata["bundleSha256"])
        self.assertEqual(len(compressed), bundle_metadata["compressedBytes"])
        self.assertLessEqual(bundle_metadata["compressedBytes"], 1_200_000)

        call_count = len(self.state.called_item_keys)
        self.state.run_report_task_generation(self.report_id)
        self.assertEqual(call_count, len(self.state.called_item_keys))

        deleted_report_id = self.report_id
        self.assertTrue(self.state.delete_report_task("local-validation", deleted_report_id))
        self.report_id = ""
        for table in (
            "ylt_talent_report_tasks",
            "ylt_talent_report_task_items",
            "ylt_talent_report_task_payloads",
        ):
            rows = self.state.run_lengjing_query(
                f"""
                SELECT COUNT(*) AS row_count
                FROM lengjing.{table}
                WHERE report_id = {mysql_string_literal(deleted_report_id)}
                """
            )
            self.assertEqual("0", rows[0]["row_count"])


if __name__ == "__main__":
    unittest.main()
