import unittest

from source.scripts.update_lengjing_uav_school_from_xlsx import (
    TEACHER_REMARK_END,
    TEACHER_REMARK_START,
    build_match_plan,
    is_effective_value,
    normalize_school_name,
    upsert_teacher_remark,
)


class UavSchoolExcelUpdateTests(unittest.TestCase):
    def test_normalize_school_name(self) -> None:
        self.assertEqual(normalize_school_name(" 上海（示范） 职业学院 "), "上海(示范)职业学院")

    def test_ineffective_values_do_not_overwrite(self) -> None:
        self.assertFalse(is_effective_value(None))
        self.assertFalse(is_effective_value("  "))
        self.assertFalse(is_effective_value("未获取"))
        self.assertFalse(is_effective_value("未获取到相关信息"))
        self.assertTrue(is_effective_value("无"))
        self.assertTrue(is_effective_value("2020年"))

    def test_teacher_remark_is_idempotent(self) -> None:
        first = upsert_teacher_remark("原备注", "教师团队A")
        second = upsert_teacher_remark(first, "教师团队B")
        self.assertIn("原备注", second)
        self.assertIn("教师团队B", second)
        self.assertNotIn("教师团队A", second)
        self.assertEqual(second.count(TEACHER_REMARK_START), 1)
        self.assertEqual(second.count(TEACHER_REMARK_END), 1)

    def test_confirmed_rename_alias_matches_same_location(self) -> None:
        rows = [{
            "院校名称": "日照职业技术大学",
            "所在省份": "山东省",
            "所在城市": "日照市",
            "source_row_number": 24,
            "normalized_school_name": normalize_school_name("日照职业技术大学"),
        }]
        legacy = {
            normalize_school_name("日照职业技术学院"): [{
                "id": 317,
                "title": "日照职业技术学院",
                "province": "山东省",
                "city": "日照市",
            }]
        }
        matches, unmatched = build_match_plan(rows, legacy)
        self.assertEqual(len(matches), 1)
        self.assertEqual(unmatched, [])
        self.assertEqual(rows[0]["matched_by_alias"], "日照职业技术学院")


if __name__ == "__main__":
    unittest.main()
