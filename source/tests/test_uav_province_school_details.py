import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from policy_content_server import (
    PolicyContentState,
    ReportSnapshotError,
    UAV_SCHOOL_DETAIL_SOURCE_FILE,
    clean_uav_school_detail_field,
    extract_uav_teacher_team,
)


def mysql_hex(value: str) -> str:
    return value.encode("utf-8").hex().upper()


class FakeUavSchoolDetailState(PolicyContentState):
    def __init__(self):
        self.queries = []

    def run_lengjing_query(self, query):
        self.queries.append(query)
        if "AS school_detail_total" in query:
            return [{
                "school_detail_total": "11",
                "batch_id_hex": mysql_hex("uav-school-test"),
                "source_file_sha256_hex": mysql_hex("abc123"),
                "source_sheet_hex": mysql_hex("Sheet1"),
                "updated_at": "2026-07-13T11:07:12",
            }]
        if "marked.source_field_count" in query:
            values = {
                "title_hex": "山东测试职业学院",
                "province_hex": "山东省",
                "city_hex": "济南市",
                "college_hex": "航空学院",
                "establish_date_hex": "2020年",
                "training_objective_hex": "培养目标【来源:网页@地址:https://example.test】",
                "courses_hex": "飞行原理\n无人机维护",
                "training_conditions_hex": "综合实训基地",
                "employment_direction_hex": "无人机应用服务",
                "is_double_high_hex": "省级重点专业",
                "is_military_oriented_hex": "未开展",
                "vocational_training_hex": "开展无人机驾驶培训",
                "premium_courses_hex": "在线精品课程",
                "planning_textbooks_hex": "规划教材1部",
                "resource_database_hex": "专业资源库",
                "teaching_achievement_awards_hex": "省级教学成果奖",
                "has_industry_college_hex": "共建低空产业学院",
                "has_two_integration_hex": "产教融合共同体",
                "has_apprenticeship_hex": "现代学徒制",
                "skill_competition_awards_hex": "学生技能大赛一等奖",
                "remark_hex": "原备注\n[Excel字段:教师团队建设]\n专兼结合教师团队\n[/Excel字段:教师团队建设]",
            }
            return [{
                "school_id": "328",
                "school_major_id": "328",
                "source_field_count": "18",
                "source_row_number": "35",
                **{key: mysql_hex(value) for key, value in values.items()},
            }]
        return []


class FakeSectionSchoolState(PolicyContentState):
    def __init__(self):
        pass

    def get_uav_province_school_details(self, province, limit=10):
        return {
            "rows": [
                {"schoolId": 11, "schoolName": "甲校", "city": "甲市", "courses": "课程甲"},
                {"schoolId": 22, "schoolName": "乙校", "city": "乙市", "courses": "课程乙"},
            ],
            "total": 2,
            "limit": 10,
            "source": {"file": UAV_SCHOOL_DETAIL_SOURCE_FILE},
        }

    def get_section_direction(self, province, major):
        return {"section": 1}

    def get_section_curriculum(self, province, major):
        return {"section": 2}

    def get_section_practice(self, province, major):
        return {"section": 3}

    def get_section_industry_coop(self, province):
        return {"section": 4}

    def get_section_certificate(self, major):
        return {"section": 5}

    def get_section_faculty(self, province, major):
        return {"section": 6}


class UavProvinceSchoolDetailsTest(unittest.TestCase):
    def test_source_annotations_are_removed_without_flattening_lines(self):
        value = (
            "第一行【来源:页面A@地址:https://example.test/a】\n"
            "第二行 source=【来源:页面B@地址:https://example.test/b】"
        )

        self.assertEqual("第一行\n第二行", clean_uav_school_detail_field(value))

    def test_teacher_team_extracts_only_excel_marker_block(self):
        remark = (
            "其他备注\n"
            "[Excel字段:教师团队建设]\n双师型教师团队\n企业导师参与\n[/Excel字段:教师团队建设]\n"
            "尾部备注"
        )

        self.assertEqual("双师型教师团队\n企业导师参与", extract_uav_teacher_team(remark))

    def test_detail_query_is_excel_scoped_limited_and_returns_full_fields(self):
        state = FakeUavSchoolDetailState()

        payload = state.get_uav_province_school_details("山东省", 50)

        self.assertEqual(11, payload["total"])
        self.assertEqual(10, payload["limit"])
        self.assertEqual(1, len(payload["rows"]))
        row = payload["rows"][0]
        self.assertEqual(328, row["schoolId"])
        self.assertEqual("培养目标", row["trainingObjective"])
        self.assertEqual("飞行原理\n无人机维护", row["courses"])
        self.assertEqual("专兼结合教师团队", row["teacherTeam"])
        self.assertIn("产业学院：共建低空产业学院", row["schoolEnterpriseCooperation"])
        self.assertIn("学生技能大赛：学生技能大赛一等奖", row["certificateAchievements"])

        combined_query = "\n".join(state.queries)
        self.assertIn(mysql_hex(UAV_SCHOOL_DETAIL_SOURCE_FILE), combined_query)
        self.assertIn(mysql_hex("山东省"), combined_query)
        self.assertIn("fs.major_id = 1 OR fs.major_id IS NULL", combined_query)
        self.assertIn("ORDER BY marked.source_field_count DESC, s.title ASC", combined_query)
        self.assertIn("LIMIT 10", combined_query)

    def test_all_six_sections_share_the_same_school_ids(self):
        state = FakeSectionSchoolState()

        ids_by_section = {
            section: state.get_section_data(section, "山东省", "无人机应用技术")["schoolDetailSchoolIds"]
            for section in range(1, 7)
        }

        self.assertEqual({(11, 22)}, {tuple(ids) for ids in ids_by_section.values()})

    def test_non_uav_section_does_not_receive_uav_school_details(self):
        state = FakeSectionSchoolState()

        payload = state.get_section_data(2, "山东省", "低空技术与工程")

        self.assertNotIn("schoolDetails", payload)

    def test_snapshot_validation_requires_school_detail_fields(self):
        step = {"key": "province-school-distribution"}

        with self.assertRaises(ReportSnapshotError):
            PolicyContentState.validate_report_task_payload(step, {"ok": True, "data": {"list": []}})

        PolicyContentState.validate_report_task_payload(
            step,
            {
                "ok": True,
                "data": {
                    "list": [],
                    "school_details": [],
                    "school_detail_total": 0,
                    "school_detail_limit": 10,
                },
            },
        )


if __name__ == "__main__":
    unittest.main()
