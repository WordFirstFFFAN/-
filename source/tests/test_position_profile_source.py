import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from policy_content_server import (
    POSITION_PROFILE_CAPABILITY_WHERE,
    POSITION_PROFILE_TABLE,
    PolicyContentState,
    position_profile_from_row,
)


class FakePositionProfileState(PolicyContentState):
    def __init__(self, rows=None):
        self.rows = list(rows or [])
        self.queries = []

    def run_lengjing_query(self, query):
        self.queries.append(query)
        return list(self.rows)


class PositionProfileSourceTest(unittest.TestCase):
    def test_profile_source_reads_all_capability_rows_without_status_filters(self):
        state = FakePositionProfileState()

        state.get_all_position_profiles()

        query = state.queries[-1]
        self.assertEqual("ylt_claw_positions", POSITION_PROFILE_TABLE)
        self.assertIn("FROM lengjing.ylt_claw_positions", query)
        self.assertIn(POSITION_PROFILE_CAPABILITY_WHERE, query)
        self.assertNotIn("delete_time", query)
        self.assertNotIn("level =", query)
        self.assertNotIn("SELECT *", query)
        self.assertNotIn("ylt_claw_position_capability_descriptions", query)

    def test_title_query_uses_position_title_or_tree_title(self):
        state = FakePositionProfileState()

        state.get_position_profile_map(["嵌入式软件工程师"])

        query = state.queries[0]
        self.assertIn(POSITION_PROFILE_CAPABILITY_WHERE, query)
        self.assertNotIn("delete_time", query)
        self.assertIn("COALESCE(NULLIF(TRIM(position_title), ''), title) IN", query)

    def test_selection_query_uses_selected_ids_without_status_filters(self):
        state = FakePositionProfileState()

        state.get_position_profiles_for_selection([52], ["嵌入式软件工程师"])

        query = state.queries[0]
        self.assertIn(POSITION_PROFILE_CAPABILITY_WHERE, query)
        self.assertIn("COALESCE(position_id, id) IN (52)", query)
        self.assertIn("AND ((COALESCE(position_id, id) IN (52)) OR", query)
        self.assertNotIn("delete_time", query)
        self.assertNotIn("level =", query)

    def test_profile_fields_fall_back_to_tree_columns_and_duty_point(self):
        duty = "嵌入式软件工程师岗位职责：负责嵌入式软件开发。"

        profile = position_profile_from_row(
            {
                "id": "52",
                "title": "嵌入式软件工程师",
                "type": "嵌入式软件开发",
                "job_duty_short": "NULL",
                "job_duty_points": f'["{duty}"]',
            }
        )

        self.assertEqual(52, profile["positionId"])
        self.assertEqual("嵌入式软件工程师", profile["positionTitle"])
        self.assertEqual("嵌入式软件开发", profile["positionType"])
        self.assertEqual(duty, profile["jobDutyShort"])
        self.assertEqual([duty], profile["jobDutyPoints"])


if __name__ == "__main__":
    unittest.main()
