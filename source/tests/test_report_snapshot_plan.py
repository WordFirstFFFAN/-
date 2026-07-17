import gzip
import hashlib
import http.client
import inspect
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import policy_content_server as policy_server
from policy_content_server import (
    PolicyContentState,
    make_handler,
    report_task_row_payload,
    resolve_report_task_scope,
)
from report_snapshot_codec import ReportSnapshotError, encode_report_snapshot


class FakeSnapshotState(PolicyContentState):
    def __init__(self):
        self.scripts = []
        self.queries = []
        self.rows = []

    def ensure_report_task_tables(self):
        return None

    def run_lengjing_script(self, query):
        self.scripts.append(query)
        return []

    def run_lengjing_query(self, query):
        self.queries.append(query)
        return list(self.rows)

    def get_report_task(self, tenant_id, report_id):
        return {"id": report_id, "tenantId": tenant_id}


class ReportSnapshotPlanTest(unittest.TestCase):
    def setUp(self):
        self.state = PolicyContentState.__new__(PolicyContentState)

    def test_runtime_schema_check_contains_no_ddl(self):
        source = inspect.getsource(PolicyContentState.ensure_report_task_tables).upper()

        self.assertNotIn("CREATE TABLE", source)
        self.assertNotIn("ALTER TABLE", source)
        self.assertIn("SELECT 1", source)
        self.assertIn("TENANT_ID", source)
        self.assertIn("OWNER_ID", source)
        self.assertIn("RUN_TOKEN", source)
        self.assertIn("RUN_LEASE_UNTIL", source)
        self.assertIn("ATTEMPT_COUNT", source)

    def test_migration_is_scoped_to_report_snapshot_tables(self):
        migration = (SCRIPTS / "sql" / "create_talent_report_snapshot_tables.sql").read_text(encoding="utf-8")
        upper = migration.upper()

        self.assertNotIn("CAST(", upper)
        self.assertIn("YLT_TALENT_REPORT_TASK_PAYLOADS", upper)
        self.assertIn("TENANT_ID", upper)
        self.assertIn("OWNER_ID", upper)
        self.assertIn("IDX_TENANT_SELECTION", upper)
        for business_table in ("YLT_CLAW_JOBS", "YLT_CLAW_SCHOOL", "RESSET_LECOCOMPINDUINFO"):
            self.assertNotIn(f"UPDATE LENGJING.{business_table}", upper)
            self.assertNotIn(f"DELETE FROM LENGJING.{business_table}", upper)

    def test_existing_table_tenant_migration_is_idempotent_and_scoped(self):
        migration = (SCRIPTS / "sql" / "migrate_talent_report_tasks_tenant_scope.sql").read_text(encoding="utf-8")
        upper = migration.upper()

        self.assertIn("INFORMATION_SCHEMA.COLUMNS", upper)
        self.assertIn("INFORMATION_SCHEMA.STATISTICS", upper)
        self.assertIn("TENANT_ID", upper)
        self.assertIn("OWNER_ID", upper)
        for business_table in ("YLT_CLAW_JOBS", "YLT_CLAW_SCHOOL", "RESSET_LECOCOMPINDUINFO"):
            self.assertNotIn(business_table, upper)

    def test_execution_control_migration_is_idempotent_and_scoped(self):
        migration = (SCRIPTS / "sql" / "migrate_talent_report_task_execution_control.sql").read_text(encoding="utf-8")
        upper = migration.upper()

        self.assertIn("INFORMATION_SCHEMA.COLUMNS", upper)
        self.assertIn("INFORMATION_SCHEMA.STATISTICS", upper)
        self.assertIn("RUN_TOKEN", upper)
        self.assertIn("RUN_LEASE_UNTIL", upper)
        self.assertIn("ATTEMPT_COUNT", upper)
        self.assertIn("IDX_STATUS_RUN_LEASE", upper)
        for business_table in ("YLT_CLAW_JOBS", "YLT_CLAW_SCHOOL", "RESSET_LECOCOMPINDUINFO"):
            self.assertNotIn(business_table, upper)

    def test_server_scope_comes_only_from_server_environment(self):
        with patch.dict(
            os.environ,
            {"REPORT_TASK_TENANT_ID": "tenant-a", "REPORT_TASK_OWNER_ID": "owner-a"},
        ):
            self.assertEqual(("tenant-a", "owner-a"), resolve_report_task_scope())

        handler_source = inspect.getsource(make_handler)
        self.assertNotIn("X-User-Id", handler_source)
        self.assertNotIn('get("userId")', handler_source)

    def test_remote_database_prefers_mysql8_client(self):
        state = PolicyContentState.__new__(PolicyContentState)
        with patch.dict(
            os.environ,
            {
                "SAMPLE_DB_HOST": "117.33.247.196",
                "SAMPLE_DB_PORT": "1036",
                "SAMPLE_DB_MYSQL": "",
                "LENGJING_MYSQL": "",
            },
        ):
            client = Path(state.mysql_client_path())

        self.assertIn("mysql-8.0.46-winx64", client.as_posix())

    def test_task_queries_are_tenant_scoped(self):
        state = FakeSnapshotState()

        state.list_report_tasks("tenant-a")

        self.assertIn("WHERE tenant_id = 'tenant-a'", state.queries[-1])
        self.assertNotIn("WHERE user_id", state.queries[-1])

    def test_task_payload_exposes_tenant_and_reserved_owner(self):
        payload = report_task_row_payload({
            "report_id": "rpt-test",
            "tenant_id": "tenant-a",
            "owner_id": "owner-a",
            "selection_json": '{"major_title":"无人机应用技术"}',
        })

        self.assertEqual("tenant-a", payload["tenantId"])
        self.assertEqual("owner-a", payload["ownerId"])
        self.assertNotIn("userId", payload)

    def test_generation_claim_uses_database_lease_token(self):
        state = FakeSnapshotState()
        state.rows = [{"run_token": "token-a", "status": "generating"}]

        self.assertTrue(state.claim_report_task_generation("rpt-test", "token-a"))

        query = state.queries[-1]
        self.assertIn("run_lease_until = DATE_ADD", query)
        self.assertIn("run_token = 'token-a'", query)
        self.assertIn("run_lease_until < NOW()", query)

    def test_item_attempts_are_incremented_and_capped(self):
        upsert_source = inspect.getsource(PolicyContentState.upsert_report_task_item)
        generation_source = inspect.getsource(PolicyContentState.run_report_task_generation)

        self.assertIn("attempt_count = attempt_count +", upsert_source)
        self.assertIn("report_task_max_item_attempts", generation_source)
        self.assertIn("attempt_count >= max_attempts", generation_source)

    def test_plan_keys_are_unique_and_include_full_report_sources(self):
        selection = {
            "major_id": "42",
            "major_title": "无人机应用技术",
            "province": "陕西省",
            "region": "西北",
            "region_area": "西北",
            "grade": "3",
            "grade_label": "高职",
            "position_ids": "101,102",
            "position_titles": "无人机装调检修工、无人机驾驶员",
        }

        plan = self.state.build_report_task_step_specs(selection)
        keys = [item["key"] for item in plan]

        self.assertEqual(len(keys), len(set(keys)))
        for required_key in (
            "policy-store",
            "survey-purpose",
            "province-school-distribution",
            "section-analysis-1",
            "section-analysis-6",
            "section-analysis-101",
            "section-analysis-104",
            "dify-application-field-1",
            "dify-section-fast-technology-iteration",
        ):
            self.assertIn(required_key, keys)

    def test_sample_snapshots_are_generated_before_slow_rank_queries(self):
        plan = self.state.build_report_task_step_specs({
            "major_id": "19",
            "major_title": "低空智联网工程",
            "region": "华东",
            "region_area": "华东",
            "province": "上海市",
            "city": "上海市",
            "grade": "2",
        })
        keys = [item["key"] for item in plan]

        self.assertLess(keys.index("sample-distribution"), keys.index("national-rank"))
        self.assertLess(keys.index("sample-distribution-province"), keys.index("national-rank"))
        self.assertEqual("critical", self.state.report_task_snapshot_priority("sample-distribution"))
        self.assertEqual("critical", self.state.report_task_snapshot_priority("sample-distribution-province"))

    def test_frontend_waits_for_complete_snapshot_before_revealing_report(self):
        store_source = (ROOT / "src" / "talent-demand-report" / "reportTaskStore.ts").read_text(encoding="utf-8")
        report_source = (
            ROOT / "src" / "app" / "views" / "drone_data_platform" / "talent_demand_report.vue"
        ).read_text(encoding="utf-8")

        self.assertIn("manifest.status !== 'completed' || !manifest.snapshotReady", store_source)
        self.assertIn("报告快照读取不完整", store_source)
        self.assertIn("showCompletedReportSnapshotWhenReady", report_source)
        self.assertIn("const ready = await ensureCompletedReportHydrated", report_source)
        self.assertNotIn(
            "showCompleteReportImmediately();\n            void ensureCompletedReportHydrated();",
            report_source,
        )

    def test_frontend_prefers_bundle_then_uses_read_only_item_snapshot_fallback(self):
        store_source = (ROOT / "src" / "talent-demand-report" / "reportTaskStore.ts").read_text(encoding="utf-8")
        report_source = (
            ROOT / "src" / "app" / "views" / "drone_data_platform" / "talent_demand_report.vue"
        ).read_text(encoding="utf-8")
        hydration_start = store_source.index("export async function hydrateReportTaskSnapshot(")
        hydration_end = store_source.index("\nfunction invalidateTaskCacheMemo", hydration_start)
        hydration_source = store_source[hydration_start:hydration_end]

        self.assertLess(
            hydration_source.index("await hydrateReportTaskSnapshotBundle"),
            hydration_source.index("return hydrateReportTaskSnapshotFromItems"),
        )
        self.assertIn("snapshot bundle unavailable, using item snapshots", hydration_source)
        self.assertIn("sha256HexPortable", store_source)
        self.assertNotIn("if (!globalThis.crypto?.subtle) return ''", store_source)
        self.assertIn("已生成报告只允许读取固定快照", report_source)
        self.assertIn("X-Talent-Report-Cache-Miss", report_source)
        self.assertIn("if (isReportTaskView.value) {", report_source)
        self.assertNotIn("if (isReportTaskView.value && task) {", report_source)

    def test_frontend_reveals_critical_data_before_heavy_sections(self):
        report_source = (
            ROOT / "src" / "app" / "views" / "drone_data_platform" / "talent_demand_report.vue"
        ).read_text(encoding="utf-8")
        hydration_start = report_source.index("async function ensureCompletedReportHydrated(")
        hydration_end = report_source.index("\nasync function showCompletedReportSnapshotWhenReady", hydration_start)
        hydration_source = report_source[hydration_start:hydration_end]

        critical_ready = hydration_source.index("completedTaskCriticalReady.value = true")
        critical_reveal = hydration_source.index("showCriticalReportSnapshotImmediately()")
        heavy_load = hydration_source.index("loadRegionalIndustryMap()")
        self.assertLess(critical_ready, critical_reveal)
        self.assertLess(critical_reveal, heavy_load)
        self.assertIn(
            "completedTaskHydrating && !completedTaskCriticalReady",
            report_source,
        )

    def test_school_snapshot_uses_exact_school_level(self):
        plan = self.state.build_report_task_step_specs(
            {
                "major_id": "42",
                "major_title": "无人机应用技术",
                "province": "陕西省",
                "grade": "3",
                "grade_label": "高职",
            }
        )
        school_item = next(item for item in plan if item["key"] == "province-school-distribution")
        query = parse_qs(urlparse(school_item["url"]).query)

        self.assertEqual(["42"], query["major_id"])
        self.assertEqual(["陕西省"], query["province"])
        self.assertEqual(["高职专科"], query["school_level"])
        self.assertNotEqual(["0"], query["major_id"])

    def test_rank_and_distribution_snapshots_match_report_scope_rules(self):
        selection = {
            "major_id": "42",
            "major_title": "无人机应用技术",
            "region": "西北",
            "region_area": "西北",
            "province": "陕西省",
            "city": "西安市",
            "grade": "3",
            "grade_label": "高职",
            "position_ids": "101,102",
            "position_titles": "无人机驾驶员、无人机装调检修工",
        }
        plan = {item["key"]: item for item in self.state.build_report_task_step_specs(selection)}

        selected_rank = parse_qs(urlparse(plan["selected-job-rank"]["url"]).query)
        self.assertEqual(["西北"], selected_rank["region"])
        self.assertEqual(["101,102"], selected_rank["position_ids"])
        self.assertNotIn("major_id", selected_rank)
        self.assertNotIn("province", selected_rank)

        regional_rank = parse_qs(urlparse(plan["regional-all-job-rank"]["url"]).query)
        self.assertEqual(["西北"], regional_rank["region"])
        self.assertNotIn("major_id", regional_rank)
        self.assertNotIn("position_ids", regional_rank)
        self.assertNotIn("province", regional_rank)

        regional_scope = parse_qs(urlparse(plan["regional-job-scope"]["url"]).query)
        self.assertEqual(["42"], regional_scope["major_id"])
        self.assertEqual(["西北"], regional_scope["region"])
        self.assertNotIn("position_ids", regional_scope)
        self.assertNotIn("grade", regional_scope)
        self.assertNotIn("province", regional_scope)

        for key in ("education-industry", "experience-industry", "salary-industry"):
            query = parse_qs(urlparse(plan[key]["url"]).query)
            self.assertEqual({"region": ["西北"], "region_area": ["西北"]}, query)

        for key in ("education-selected", "experience-selected", "salary-selected"):
            query = parse_qs(urlparse(plan[key]["url"]).query)
            self.assertEqual(["42"], query["major_id"])
            self.assertEqual(["101,102"], query["position_ids"])
            self.assertEqual(["3"], query["grade"])
            self.assertNotIn("province", query)

    def test_snapshot_map_and_capability_urls_do_not_gain_unrelated_filters(self):
        selection = {
            "major_id": "42",
            "major_title": "无人机应用技术",
            "region": "西北",
            "region_area": "西北",
            "province": "陕西省",
            "grade": "3",
            "grade_label": "高职",
            "position_ids": "101,102",
            "position_titles": "无人机驾驶员、无人机装调检修工",
        }
        plan = {item["key"]: item for item in self.state.build_report_task_step_specs(selection)}

        scoped_map = parse_qs(urlparse(plan["regional-industry-scoped-map"]["url"]).query)
        self.assertEqual({"province": ["陕西省"], "region": ["西北"]}, scoped_map)

        capability = parse_qs(urlparse(plan["position-capability-profiles"]["url"]).query)
        self.assertEqual(["101,102"], capability["position_ids"])
        self.assertNotIn("position_l3_ids", capability)
        self.assertNotIn("major_id", capability)
        self.assertNotIn("province", capability)
        self.assertNotIn("grade", capability)

    def test_school_level_mapping_matches_frontend_for_all_supported_grades(self):
        expected = {
            ("1", "本科"): "普通本科",
            ("2", "职本"): "职业本科",
            ("3", "高职"): "高职专科",
            ("4", "中职"): "中等职业学校",
            ("5", "技工"): "技工",
        }
        for (grade, grade_label), school_level in expected.items():
            with self.subTest(grade=grade):
                plan = self.state.build_report_task_step_specs(
                    {
                        "major_id": "42",
                        "major_title": "测试专业",
                        "province": "陕西省",
                        "grade": grade,
                        "grade_label": grade_label,
                    }
                )
                school_item = next(item for item in plan if item["key"] == "province-school-distribution")
                query = parse_qs(urlparse(school_item["url"]).query)
                self.assertEqual([school_level], query["school_level"])

    def test_six_sections_are_conditional(self):
        plan = self.state.build_report_task_step_specs(
            {"major_id": "11", "major_title": "低空技术与工程", "grade": "1", "grade_label": "本科"}
        )
        keys = {item["key"] for item in plan}

        self.assertNotIn("section-analysis-1", keys)
        self.assertIn("section-analysis-101", keys)

    def test_ai_and_dify_payloads_must_have_content(self):
        with self.assertRaises(ReportSnapshotError):
            self.state.validate_report_task_payload(
                {"key": "section-analysis-101"},
                {"ok": True, "data": {"content": ""}},
            )

    def test_position_capability_snapshot_rejects_empty_or_incomplete_data(self):
        step = {
            "key": "position-capability-profiles",
            "url": "/api/position-capability-profiles?position_ids=84%2C85",
        }
        with self.assertRaises(ReportSnapshotError):
            self.state.validate_report_task_payload(step, {"ok": True, "data": {"items": [], "count": 0}})
        with self.assertRaises(ReportSnapshotError):
            self.state.validate_report_task_payload(
                step,
                {"ok": True, "data": {"items": [{"positionId": 84}], "count": 1}},
            )

        self.state.validate_report_task_payload(
            step,
            {
                "ok": True,
                "data": {
                    "items": [{"positionId": 84}, {"positionId": 85}],
                    "count": 2,
                },
            },
        )

    def test_report_task_internal_requests_bypass_system_proxy(self):
        source = inspect.getsource(PolicyContentState.call_report_task_step)

        self.assertIn("build_opener(ProxyHandler({}))", source)

    def test_report_snapshot_reuses_stable_dify_cache(self):
        plan = self.state.build_report_task_step_specs(
            {"major_id": "1", "major_title": "无人机应用技术", "grade": "3", "grade_label": "高职"}
        )
        dify_items = [item for item in plan if item["key"].startswith("dify-")]

        self.assertEqual(10, len(dify_items))
        for item in dify_items:
            query = parse_qs(urlparse(item["url"]).query)
            self.assertNotIn("refresh", query)

    def test_dify_images_are_copied_into_report_snapshot_directory(self):
        self.assertEqual(
            "source.png",
            policy_server._dify_local_image_name("http://localhost/api/dify/image/source.png"),
        )
        with patch.dict(os.environ, {"REPORT_SNAPSHOT_FILE_PUBLIC_BASE": "https://reports.example.test"}):
            url = policy_server._report_snapshot_file_public_url(
                "rpt-test",
                "dify-application-field-1",
                "source.png",
            )
        self.assertEqual(
            "https://reports.example.test/api/talent-report/task/snapshot/file/"
            "rpt-test/dify-application-field-1/source.png",
            url,
        )
        source = inspect.getsource(policy_server.snapshot_report_task_payload_assets)
        self.assertIn("shutil.copyfile", source)
        self.assertIn("hashlib.sha256", source)
        self.assertIn('result["snapshotFiles"]', source)

    def test_dify_snapshot_fails_when_remote_image_cannot_be_localized(self):
        payload = {"ok": True, "answer": "![应用图](https://invalid.example/image.png)"}
        with patch.object(policy_server, "_localize_image", return_value=None):
            with self.assertRaises(ReportSnapshotError):
                policy_server.snapshot_report_task_payload_assets(
                    "rpt-test",
                    "dify-application-field-1",
                    payload,
                )
        with self.assertRaises(ReportSnapshotError):
            self.state.validate_report_task_payload(
                {"key": "dify-application-field-1"},
                {"ok": True, "answer": ""},
            )

    def test_payload_write_uses_stdin_safe_base64_blob(self):
        state = FakeSnapshotState()
        payload = {"ok": True, "data": {"rows": [{"title": "无人机驾驶员"}]}}
        encoded = encode_report_snapshot(payload)

        with patch.object(
            state,
            "read_report_task_payload",
            return_value={
                "payload": payload,
                "payloadSha256": encoded.payload_sha256,
                "uncompressedBytes": encoded.uncompressed_bytes,
                "compressedBytes": encoded.compressed_bytes,
                "schemaVersion": 1,
            },
        ):
            metadata = state.store_report_task_payload(
                "rpt-test",
                {"key": "national-rank", "schemaVersion": 1},
                payload,
            )

        self.assertEqual("national-rank", metadata["itemKey"])
        self.assertEqual(1, len(state.scripts))
        self.assertIn("FROM_BASE64", state.scripts[0])
        self.assertIn("ylt_talent_report_task_payloads", state.scripts[0])

    def test_payload_batch_read_verifies_and_decodes_data(self):
        state = FakeSnapshotState()
        payload = {"ok": True, "data": {"rows": [1, 2, 3]}}
        encoded = encode_report_snapshot(payload)
        state.rows = [{
            "item_key": "national-rank",
            "content_encoding": "zlib",
            "content_type": "application/json",
            "payload_sha256": encoded.payload_sha256,
            "uncompressed_bytes": str(encoded.uncompressed_bytes),
            "compressed_bytes": str(encoded.compressed_bytes),
            "schema_version": "1",
            "payload_base64": encoded.payload_base64,
        }]

        result = state.get_report_task_snapshot_items("tenant-a", "rpt-test", ["national-rank"])

        self.assertEqual(payload, result["items"]["national-rank"])
        self.assertEqual({}, result["errors"])

    def test_snapshot_bundle_round_trip_is_complete_and_reused(self):
        state = PolicyContentState.__new__(PolicyContentState)
        report_id = "rpt-bundle-test"
        tenant_id = "tenant-a"
        payloads = {
            "sample-distribution": {"ok": True, "data": {"title": "上海市", "total": 128}},
            "national-rank": {"ok": True, "data": {"rows": [{"title": "无人机驾驶员"}]}},
        }
        manifest_items = [
            {
                "key": key,
                "label": key,
                "method": "GET",
                "url": f"/api/{key}",
                "status": "completed",
                "attemptCount": 1,
                "hasSnapshot": True,
                "payloadSha256": hashlib.sha256(
                    json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                ).hexdigest(),
                "uncompressedBytes": 1,
                "compressedBytes": 1,
                "schemaVersion": 1,
                "priorityGroup": "critical",
            }
            for key, value in payloads.items()
        ]
        task = {
            "id": report_id,
            "reportId": report_id,
            "tenantId": tenant_id,
            "selection": {"major_title": "低空智联网工程"},
            "status": "completed",
            "progress": 100,
            "completedSteps": len(payloads),
            "totalSteps": len(payloads),
            "items": manifest_items,
        }
        manifest = {
            "reportId": report_id,
            "tenantId": tenant_id,
            "status": "completed",
            "snapshotReady": True,
            "snapshotCount": len(payloads),
            "requiredCount": len(payloads),
            "totalUncompressedBytes": 2,
            "totalCompressedBytes": 2,
            "items": manifest_items,
        }

        with tempfile.TemporaryDirectory() as directory, patch.object(
            policy_server,
            "REPORT_SNAPSHOT_FILES_DIR",
            Path(directory),
        ), patch.object(state, "get_report_task", return_value=task) as get_task, patch.object(
            state,
            "get_report_task_snapshot_manifest",
            return_value=manifest,
        ), patch.object(
            state,
            "read_report_task_snapshot_payloads",
            return_value={"reportId": report_id, "items": payloads, "errors": {}},
        ) as read_payloads:
            metadata = state.build_report_task_snapshot_bundle(tenant_id, report_id)
            reused = state.build_report_task_snapshot_bundle(tenant_id, report_id)

            self.assertEqual(metadata["bundleSha256"], reused["bundleSha256"])
            self.assertEqual(1, read_payloads.call_count)
            self.assertEqual(1, get_task.call_count)
            compressed = Path(metadata["path"]).read_bytes()
            raw = gzip.decompress(compressed)
            bundle = json.loads(raw.decode("utf-8"))
            self.assertEqual(report_id, bundle["reportId"])
            self.assertEqual(set(payloads), set(bundle["items"]))
            self.assertEqual(hashlib.sha256(raw).hexdigest(), metadata["payloadSha256"])
            self.assertEqual(hashlib.sha256(compressed).hexdigest(), metadata["bundleSha256"])
            self.assertLess(metadata["compressedBytes"], metadata["uncompressedBytes"])

    def test_snapshot_bundle_repairs_same_size_corruption(self):
        state = PolicyContentState.__new__(PolicyContentState)
        report_id = "rpt-bundle-repair-test"
        tenant_id = "tenant-a"
        item = {
            "key": "sample-distribution",
            "status": "completed",
            "hasSnapshot": True,
            "priorityGroup": "critical",
        }
        task = {
            "id": report_id,
            "reportId": report_id,
            "tenantId": tenant_id,
            "status": "completed",
            "items": [item],
        }
        manifest = {
            "reportId": report_id,
            "tenantId": tenant_id,
            "status": "completed",
            "snapshotReady": True,
            "snapshotCount": 1,
            "requiredCount": 1,
            "items": [item],
        }
        payloads = {
            "reportId": report_id,
            "items": {"sample-distribution": {"ok": True, "data": {"total": 128}}},
            "errors": {},
        }

        with tempfile.TemporaryDirectory() as directory, patch.object(
            policy_server,
            "REPORT_SNAPSHOT_FILES_DIR",
            Path(directory),
        ), patch.object(state, "get_report_task", return_value=task), patch.object(
            state,
            "get_report_task_snapshot_manifest",
            return_value=manifest,
        ), patch.object(
            state,
            "read_report_task_snapshot_payloads",
            return_value=payloads,
        ) as read_payloads:
            metadata = state.build_report_task_snapshot_bundle(tenant_id, report_id)
            bundle_path = Path(metadata["path"])
            corrupted = bytearray(bundle_path.read_bytes())
            corrupted[len(corrupted) // 2] ^= 0x01
            bundle_path.write_bytes(corrupted)

            repaired = state.build_report_task_snapshot_bundle(tenant_id, report_id)
            repaired_data = bundle_path.read_bytes()
            repaired_raw = gzip.decompress(repaired_data)

            self.assertEqual(2, read_payloads.call_count)
            self.assertNotEqual(bytes(corrupted), repaired_data)
            self.assertEqual(repaired["bundleSha256"], hashlib.sha256(repaired_data).hexdigest())
            self.assertEqual(report_id, json.loads(repaired_raw.decode("utf-8"))["reportId"])

    def test_snapshot_bundle_rejects_missing_items_and_cross_tenant_cache(self):
        state = PolicyContentState.__new__(PolicyContentState)
        report_id = "rpt-bundle-scope-test"
        item = {
            "key": "sample-distribution",
            "status": "completed",
            "hasSnapshot": True,
            "priorityGroup": "critical",
        }
        task = {
            "id": report_id,
            "reportId": report_id,
            "tenantId": "tenant-a",
            "selection": {"major_title": "测试专业"},
            "status": "completed",
            "items": [item],
        }
        manifest = {
            "reportId": report_id,
            "tenantId": "tenant-a",
            "status": "completed",
            "snapshotReady": True,
            "snapshotCount": 1,
            "requiredCount": 1,
            "items": [item],
        }

        def scoped_task(tenant_id, _report_id):
            return task if tenant_id == "tenant-a" else None

        with tempfile.TemporaryDirectory() as directory, patch.object(
            policy_server,
            "REPORT_SNAPSHOT_FILES_DIR",
            Path(directory),
        ), patch.object(state, "get_report_task", side_effect=scoped_task), patch.object(
            state,
            "get_report_task_snapshot_manifest",
            return_value=manifest,
        ), patch.object(
            state,
            "read_report_task_snapshot_payloads",
            return_value={"reportId": report_id, "items": {}, "errors": {"sample-distribution": "missing"}},
        ):
            with self.assertRaisesRegex(ReportSnapshotError, "cannot be bundled"):
                state.build_report_task_snapshot_bundle("tenant-a", report_id)

        with tempfile.TemporaryDirectory() as directory, patch.object(
            policy_server,
            "REPORT_SNAPSHOT_FILES_DIR",
            Path(directory),
        ), patch.object(state, "get_report_task", side_effect=scoped_task), patch.object(
            state,
            "get_report_task_snapshot_manifest",
            return_value=manifest,
        ), patch.object(
            state,
            "read_report_task_snapshot_payloads",
            return_value={
                "reportId": report_id,
                "items": {"sample-distribution": {"ok": True, "data": {"total": 1}}},
                "errors": {},
            },
        ):
            state.build_report_task_snapshot_bundle("tenant-a", report_id)
            self.assertIsNone(state.build_report_task_snapshot_bundle("tenant-b", report_id))

    def test_snapshot_bundle_concurrent_lazy_build_reads_payloads_once(self):
        state = PolicyContentState.__new__(PolicyContentState)
        report_id = "rpt-bundle-concurrent-test"
        tenant_id = "tenant-a"
        item = {
            "key": "sample-distribution",
            "status": "completed",
            "hasSnapshot": True,
            "priorityGroup": "critical",
        }
        task = {
            "id": report_id,
            "reportId": report_id,
            "tenantId": tenant_id,
            "status": "completed",
            "items": [item],
        }
        manifest = {
            "reportId": report_id,
            "tenantId": tenant_id,
            "status": "completed",
            "snapshotReady": True,
            "snapshotCount": 1,
            "requiredCount": 1,
            "items": [item],
        }
        payloads = {
            "reportId": report_id,
            "items": {"sample-distribution": {"ok": True, "data": {"total": 128}}},
            "errors": {},
        }
        read_count = 0
        read_count_lock = threading.Lock()

        def read_payloads(_report_id, _keys):
            nonlocal read_count
            with read_count_lock:
                read_count += 1
            time.sleep(0.05)
            return payloads

        with tempfile.TemporaryDirectory() as directory, patch.object(
            policy_server,
            "REPORT_SNAPSHOT_FILES_DIR",
            Path(directory),
        ), patch.object(state, "get_report_task", return_value=task), patch.object(
            state,
            "get_report_task_snapshot_manifest",
            return_value=manifest,
        ), patch.object(
            state,
            "read_report_task_snapshot_payloads",
            side_effect=read_payloads,
        ):
            with ThreadPoolExecutor(max_workers=8) as executor:
                results = list(
                    executor.map(
                        lambda _index: state.build_report_task_snapshot_bundle(tenant_id, report_id),
                        range(8),
                    )
                )

            self.assertEqual(1, read_count)
            self.assertEqual(1, len({result["bundleSha256"] for result in results}))
            bundle_path = Path(results[0]["path"])
            self.assertTrue(bundle_path.is_file())
            self.assertEqual([], list(bundle_path.parent.glob(".*.tmp")))

    def test_snapshot_bundle_endpoint_is_compressed_and_cacheable(self):
        report_id = "rpt-bundle-http-test"
        raw = json.dumps(
            {"schemaVersion": 1, "reportId": report_id, "items": {"sample": {"ok": True}}},
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        compressed = gzip.compress(raw, compresslevel=6, mtime=0)
        payload_sha256 = hashlib.sha256(raw).hexdigest()
        bundle_sha256 = hashlib.sha256(compressed).hexdigest()
        metadata = {
            "reportId": report_id,
            "tenantId": "default",
            "payloadSha256": payload_sha256,
            "bundleSha256": bundle_sha256,
            "compressedBytes": len(compressed),
        }

        class EndpointState:
            args = SimpleNamespace(quiet=True)

            def build_report_task_snapshot_bundle(self, _tenant_id, requested_report_id):
                return metadata if requested_report_id == report_id else None

        with tempfile.TemporaryDirectory() as directory, patch.object(
            policy_server,
            "REPORT_SNAPSHOT_FILES_DIR",
            Path(directory),
        ):
            bundle_path, _metadata_path = policy_server._report_snapshot_bundle_paths(report_id)
            bundle_path.parent.mkdir(parents=True, exist_ok=True)
            bundle_path.write_bytes(compressed)
            server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(EndpointState()))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                connection.request(
                    "GET",
                    f"/api/talent-report/task/snapshot/bundle?reportId={report_id}",
                )
                response = connection.getresponse()
                response_body = response.read()
                self.assertEqual(200, response.status)
                self.assertEqual("gzip", response.getheader("Content-Encoding"))
                self.assertEqual(str(len(compressed)), response.getheader("Content-Length"))
                self.assertEqual(f'"{bundle_sha256}"', response.getheader("ETag"))
                self.assertEqual(payload_sha256, response.getheader("X-Report-Snapshot-Sha256"))
                self.assertEqual(
                    "private, max-age=31536000, immutable",
                    response.getheader("Cache-Control"),
                )
                self.assertEqual(raw, gzip.decompress(response_body))
                connection.close()

                cached_connection = http.client.HTTPConnection(
                    "127.0.0.1",
                    server.server_port,
                    timeout=5,
                )
                cached_connection.request(
                    "GET",
                    f"/api/talent-report/task/snapshot/bundle?reportId={report_id}",
                    headers={"If-None-Match": f'"{bundle_sha256}"'},
                )
                cached_response = cached_connection.getresponse()
                self.assertEqual(304, cached_response.status)
                self.assertEqual(b"", cached_response.read())
                self.assertEqual(f'"{bundle_sha256}"', cached_response.getheader("ETag"))
                cached_connection.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
