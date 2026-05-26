import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from policy_content_workflow import is_national_level_policy


class NationalLevelPolicyFilterTest(unittest.TestCase):
    def test_zhang_zong_industry_policy_fixture_keeps_7_filters_3(self):
        samples = [
            ("工业和信息化部召开低空产业高质量发展座谈会", "工业和信息化部", True),
            ("工业和信息化部等七部门关于推动未来产业创新发展的实施意见", "工业和信息化部", True),
            ("十部门发文促进低空经济安全健康发展", "中国政府网", True),
            ("市场监管总局等部门关于印发无人驾驶航空器相关标准体系建设指南的通知", "市场监管总局", True),
            ("国家发展改革委关于印发低空经济发展专项文件的通知（发改高技〔2025〕1676号）", "国家发展改革委", True),
            ("2025年政府工作报告", "国务院", True),
            ("统筹协同推进低空经济安全健康发展", "国务院国资委", True),
            ("吴启晖:构建频谱安全体系 保障低空经济发展", "中国电子报", False),
            ("中国通号党委书记、董事长楼齐良:以科技创新引领低空产业高质量发展", "人民政协网", False),
            ("赵东委员:让无人机更好地带动低空经济\"起飞\"", "人民政协网", False),
        ]

        kept = [(title, source) for title, source, expected in samples if is_national_level_policy(title, source) == expected and expected]
        filtered = [(title, source) for title, source, expected in samples if is_national_level_policy(title, source) == expected and not expected]

        self.assertEqual(7, len(kept))
        self.assertEqual(3, len(filtered))
        for title, source, expected in samples:
            with self.subTest(title=title):
                self.assertEqual(expected, is_national_level_policy(title, source))

    def test_official_interpretation_source_is_kept(self):
        self.assertTrue(is_national_level_policy("统筹协同推进低空经济安全健康发展", "国务院国资委"))

    def test_interview_and_column_keywords_are_filtered_without_official_source(self):
        self.assertFalse(is_national_level_policy("专访张三:低空经济如何起飞", "媒体专访栏目"))
        self.assertFalse(is_national_level_policy("署名文章:推进低空经济发展", "个人专栏"))


if __name__ == "__main__":
    unittest.main()
