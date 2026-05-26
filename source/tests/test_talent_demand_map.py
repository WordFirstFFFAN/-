import argparse
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from policy_content_server import CITY_TO_PROVINCE, PROVINCE_SHORT_TO_FULL, PolicyContentState


class FakeTalentDemandState(PolicyContentState):
    def __init__(self, rows):
        super().__init__(argparse.Namespace(output_dir=str(ROOT.parent / "generated")))
        self._rows = rows
        self.last_query = ""

    def run_lengjing_query(self, query: str):  # noqa: D401
        self.last_query = query
        return self._rows


class TalentDemandMapTest(unittest.TestCase):
    def test_mapping_constants_cover_required_names(self):
        self.assertEqual("北京市", PROVINCE_SHORT_TO_FULL["北京"])
        self.assertEqual("广东省", PROVINCE_SHORT_TO_FULL["广东"])
        self.assertEqual("陕西省", CITY_TO_PROVINCE["西安"])
        self.assertEqual("广东省", CITY_TO_PROVINCE["广州"])
        self.assertEqual("宁夏回族自治区", CITY_TO_PROVINCE["吴忠"])

    def test_get_talent_demand_map_groups_titles_by_province(self):
        state = FakeTalentDemandState(
            [
                {"raw_province": "广东", "raw_city": "广州", "title": "工程师", "cnt": "2"},
                {"raw_province": "广东省", "raw_city": "佛山", "title": "测试", "cnt": "1"},
                {"raw_province": "", "raw_city": "西安", "title": "工程师", "cnt": "3"},
                {"raw_province": "", "raw_city": "未知城", "title": "销售", "cnt": "4"},
            ]
        )
        payload = state.get_talent_demand_map()
        provinces = {item["province"]: item for item in payload["provinces"]}

        self.assertEqual(10, payload["total"])
        self.assertEqual(4, payload["source"]["unmappedCount"])
        self.assertIn("status = 1 AND delete_time = 0", state.last_query)
        self.assertIn("GROUP BY raw_province, raw_city, title", state.last_query)
        self.assertNotIn("未知", provinces)
        self.assertEqual(3, provinces["广东省"]["count"])
        self.assertEqual(30.0, provinces["广东省"]["percent"])
        self.assertEqual("工程师", provinces["广东省"]["topTitles"][0]["title"])
        self.assertEqual(2, provinces["广东省"]["topTitles"][0]["count"])
        self.assertEqual(100.0, provinces["陕西省"]["topTitles"][0]["percent"])
        self.assertIn("4 条记录", payload["source"]["note"])


if __name__ == "__main__":
    unittest.main()
