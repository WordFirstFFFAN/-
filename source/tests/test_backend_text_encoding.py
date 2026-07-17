import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from policy_content_server import (
    PolicyContentState,
    mysql_json_literal,
    mysql_string_literal,
    position_profile_from_row,
    report_task_row_payload,
)


def mysql_hex(value: str) -> str:
    return value.encode("utf-8").hex().upper()


class FakePositionState(PolicyContentState):
    def __init__(self):
        pass

    def run_lengjing_query(self, query):
        self.last_query = query
        return [
            {
                "id": "84",
                "parent_id": "21",
                "level": "3",
                "title_hex": mysql_hex("电力巡检数据分析师"),
                "major_id": "1",
                "type_hex": mysql_hex("应用服务"),
            }
        ]


class BackendTextEncodingTest(unittest.TestCase):
    def test_non_ascii_mysql_literals_use_utf8_hex_expressions(self):
        self.assertEqual("'tenant-a'", mysql_string_literal("tenant-a"))
        self.assertEqual(
            "CONVERT(0xE697A0E4BABAE69CBA USING utf8mb4) COLLATE utf8mb4_unicode_ci",
            mysql_string_literal("无人机"),
        )
        self.assertEqual(
            "CONVERT(0x7B226D616A6F72223A22E697A0E4BABAE69CBA227D USING utf8mb4) COLLATE utf8mb4_unicode_ci",
            mysql_json_literal({"major": "无人机"}),
        )

    def test_position_tree_decodes_title_and_type_from_utf8_hex(self):
        state = FakePositionState()

        payload = state.get_claw_positions()

        self.assertEqual("电力巡检数据分析师", payload["items"][0]["title"])
        self.assertEqual("应用服务", payload["items"][0]["type"])
        self.assertIn("AS title_hex", state.last_query)
        self.assertIn("AS type_hex", state.last_query)

    def test_position_capability_profile_decodes_all_text_from_utf8_hex(self):
        profile = position_profile_from_row(
            {
                "position_id": "84",
                "position_title_hex": mysql_hex("电力巡检数据分析师"),
                "position_type_hex": mysql_hex("行业应用"),
                "job_duty_short_hex": mysql_hex("负责巡检数据分析。"),
                "job_duty_points_hex": mysql_hex('["负责巡检数据分析。"]'),
                "knowledge_points_hex": mysql_hex('["掌握电力巡检知识。"]'),
                "skill_data_points_hex": mysql_hex('["能够完成数据清洗。"]'),
                "quality_safety_points_hex": mysql_hex('["具备安全意识。"]'),
                "certificate_text_hex": mysql_hex("建议取得 CAAC 证书。"),
                "source_notes_hex": mysql_hex("岗位能力数据库"),
            }
        )

        self.assertEqual("电力巡检数据分析师", profile["positionTitle"])
        self.assertEqual("负责巡检数据分析。", profile["jobDutyShort"])
        self.assertEqual(["掌握电力巡检知识。"], profile["knowledgePoints"])
        self.assertEqual(["能够完成数据清洗。"], profile["skillDataPoints"])
        self.assertEqual(["具备安全意识。"], profile["qualitySafetyPoints"])
        self.assertEqual("建议取得 CAAC 证书。", profile["certificateText"])

    def test_report_task_payload_prefers_utf8_hex_text_columns(self):
        selection = '{"major_title":"无人机应用技术","province":"广东省","position_titles":"电力巡检飞手"}'
        row = {
            "report_id": "rpt-test",
            "tenant_id": "default",
            "selection_json": "????",
            "selection_json_hex": mysql_hex(selection),
            "title": "????",
            "title_hex": mysql_hex("无人机应用技术专业人才需求调研报告"),
            "major_label_hex": mysql_hex("无人机应用技术"),
            "grade_label_hex": mysql_hex("高职"),
            "region_label_hex": mysql_hex("广东省"),
            "position_label_hex": mysql_hex("电力巡检飞手"),
            "current_step_hex": mysql_hex("报告快照生成完成"),
            "error_message_hex": "",
            "report_url_hex": mysql_hex("/report?task_id=rpt-test"),
            "status": "completed",
            "progress": "100",
            "completed_steps": "49",
            "processed_steps": "49",
            "total_steps": "49",
        }

        payload = report_task_row_payload(row)

        self.assertEqual("无人机应用技术专业人才需求调研报告", payload["title"])
        self.assertEqual("广东省", payload["regionLabel"])
        self.assertEqual("电力巡检飞手", payload["positionLabel"])
        self.assertEqual("无人机应用技术", payload["selection"]["major_title"])
        self.assertEqual("报告快照生成完成", payload["currentStep"])

    @patch("policy_content_server.subprocess.run")
    def test_mysql_queries_are_sent_over_utf8_stdin(self, run_mock):
        run_mock.return_value.stdout = b"value\n1\n"
        state = PolicyContentState.__new__(PolicyContentState)
        state.mysql_client_path = lambda: Path("mysql.exe")
        state.run_lengjing_driver = lambda query: (_ for _ in ()).throw(ImportError())

        rows = state.run_lengjing_query("SELECT '无人机' AS value;")

        self.assertEqual([{"value": "1"}], rows)
        args, kwargs = run_mock.call_args
        self.assertNotIn("-e", args[0])
        self.assertEqual("SELECT '无人机' AS value;".encode("utf-8"), kwargs["input"])


if __name__ == "__main__":
    unittest.main()
