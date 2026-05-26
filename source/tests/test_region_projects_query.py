import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from region_projects_query import (
    DbConfig,
    build_amount_display,
    build_location_where,
    is_china_location,
    normalize_amount,
    normalize_project_row,
    projects,
    province_options,
    resolve_mysql,
    sort_projects,
)


def get_test_db():
    project_root = ROOT.parent
    try:
        mysql = resolve_mysql(project_root)
    except SystemExit as exc:
        raise unittest.SkipTest(str(exc)) from exc
    return DbConfig("127.0.0.1", 3307, "root", "root", "lengjing", mysql)


class RegionProjectsQueryTest(unittest.TestCase):
    def test_normalize_amount_precise_and_fuzzy(self):
        self.assertEqual((10_000_000, "\u7cbe\u786e"), normalize_amount("1000", "\u4e07\u5143"))
        self.assertEqual((5_000_000, "\u7cbe\u786e"), normalize_amount("500", "\u4e07\u5143"))
        self.assertEqual((50_000_000, "\u6a21\u7cca"), normalize_amount("\u6570\u5343\u4e07", "\u5143"))
        self.assertEqual((50_000_000, "\u6a21\u7cca"), normalize_amount("\u5343\u4e07(\u7ea7)", "\u5143"))
        self.assertEqual((5_000_000, "\u6a21\u7cca"), normalize_amount("\u6570\u767e\u4e07", "\u5143"))
        self.assertEqual((500_000_000, "\u6a21\u7cca"), normalize_amount("\u4e0a\u4ebf(\u7ea7)", "\u5143"))
        self.assertEqual((None, "\u672a\u62ab\u9732"), normalize_amount("\u672a\u62ab\u9732 \u672a\u62ab\u9732", ""))
        self.assertEqual((70_000_000, "\u7cbe\u786e"), normalize_amount("1000", "\u4e07\u7f8e\u5143"))
        self.assertEqual((452_100_000, "\u7cbe\u786e"), normalize_amount("18360.00 16850.00 10000.00", "\u4e07\u5143"))

    def test_location_where_supports_city_level_and_district_level(self):
        province_where = build_location_where(province="\u9655\u897f\u7701")
        self.assertIn("Location = _utf8mb4 0xE99995E8A5BFE79C81", province_where)
        self.assertIn("Location LIKE _utf8mb4 0xE99995E8A5BFE79C812D25", province_where)

        city_where = build_location_where(province="\u9655\u897f\u7701", city="\u897f\u5b89\u5e02")
        self.assertIn("Location = _utf8mb4 0xE99995E8A5BFE79C812DE8A5BFE5AE89E5B882", city_where)
        self.assertIn("Location LIKE _utf8mb4 0xE99995E8A5BFE79C812DE8A5BFE5AE89E5B8822D25", city_where)

        district_where = build_location_where(province="\u9655\u897f\u7701", city="\u897f\u5b89\u5e02", district="\u96c1\u5854\u533a")
        self.assertIn("Location = _utf8mb4 0xE99995E8A5BFE79C812DE8A5BFE5AE89E5B8822DE99B81E5A194E58CBA", district_where)
        self.assertNotIn("LIKE _utf8mb4 0xE99995E8A5BFE79C812DE8A5BFE5AE89E5B8822D25", district_where)

    def test_sort_projects_places_parseable_amount_before_undisclosed(self):
        rows = [
            {"enterName": "undisclosed-new", "invAmount_normalized_yuan": None, "invAmountTier": "\u672a\u62ab\u9732", "year": 2025},
            {"enterName": "five-million", "invAmount_normalized_yuan": 5_000_000, "invAmountTier": "\u7cbe\u786e", "year": 2017},
            {"enterName": "fuzzy-large", "invAmount_normalized_yuan": 500_000_000, "invAmountTier": "\u6a21\u7cca", "year": 2025},
            {"enterName": "ten-million", "invAmount_normalized_yuan": 10_000_000, "invAmountTier": "\u7cbe\u786e", "year": 2016},
            {"enterName": "undisclosed-old", "invAmount_normalized_yuan": None, "invAmountTier": "\u672a\u62ab\u9732", "year": 2018},
        ]
        self.assertEqual(["ten-million", "five-million", "fuzzy-large", "undisclosed-new", "undisclosed-old"], [row["enterName"] for row in sort_projects(rows)])

    def test_invAmountDisplay_contains_unit(self):
        self.assertEqual("800000 \u4e07\u5143", build_amount_display("800000", "\u4e07\u5143"))
        self.assertEqual("\u6570\u5343\u4e07 \u5143", build_amount_display("\u6570\u5343\u4e07", "\u5143"))
        self.assertEqual("\u5343\u4e07\uff08\u7ea7\uff09 \u7f8e\u5143", build_amount_display("\u5343\u4e07\uff08\u7ea7\uff09", "\u7f8e\u5143"))
        self.assertEqual("\u672a\u62ab\u9732", build_amount_display("\u672a\u62ab\u9732 \u672a\u62ab\u9732", None))


    def test_multi_round_amount_aggregates_to_total(self):
        self.assertEqual("\u7d2f\u8ba1 21500 \u4e07\u5143 (3 \u7b14)", build_amount_display("15000.00 5000.00 1500.00", "\u4e07\u5143"))

    def test_overseas_flag_present(self):
        local = normalize_project_row({"FullNmEnter": "A", "Location": "\u9655\u897f\u7701-\u897f\u5b89\u5e02", "InvAmount": "1000", "Unit3": "\u4e07\u5143", "Yr": "2024"})
        foreign = normalize_project_row({"FullNmEnter": "B", "Location": "\u7f8e\u56fd", "InvAmount": "1000", "Unit3": "\u4e07\u7f8e\u5143", "Yr": "2024"})
        self.assertIn("is_overseas", local)
        self.assertFalse(local["is_overseas"])
        self.assertTrue(foreign["is_overseas"])
        self.assertTrue(is_china_location("\u9655\u897f\u7701-\u897f\u5b89\u5e02"))
        self.assertFalse(is_china_location("\u7f8e\u56fd"))

    def test_exclude_overseas_default_strips_foreign(self):
        db = get_test_db()
        provinces = province_options(db)
        self.assertNotIn("\u7f8e\u56fd", provinces)
        self.assertNotIn("\u5370\u5ea6", provinces)
        self.assertIn("\u5e7f\u4e1c\u7701", provinces)

    def test_uav_only_default_filters_civil_aviation(self):
        db = get_test_db()
        rows = projects(db, uav_only=True, min_year=2020, exclude_overseas=True, limit=80)
        names = {row["enterName"] for row in rows}
        self.assertNotIn("\u5927\u65b0\u534e\u822a\u7a7a\u6709\u9650\u516c\u53f8", names)
        self.assertNotIn("\u56db\u5ddd\u822a\u7a7a\u96c6\u56e2\u6709\u9650\u8d23\u4efb\u516c\u53f8", names)
        self.assertTrue(all((row.get("year") or 0) >= 2020 for row in rows))
        self.assertTrue(all(not row.get("is_overseas") for row in rows))

    def test_min_year_default_excludes_old_data(self):
        db = get_test_db()
        rows = projects(db, uav_only=True, min_year=2020, exclude_overseas=True, limit=200)
        self.assertTrue(all((row.get("year") or 0) >= 2020 for row in rows))
        self.assertNotIn("\u5927\u65b0\u534e\u822a\u7a7a\u6709\u9650\u516c\u53f8", {row["enterName"] for row in rows})

    def test_disable_filters_returns_all(self):
        db = get_test_db()
        rows = projects(db, uav_only=False, min_year=None, exclude_overseas=False, limit=200)
        names = {row["enterName"] for row in rows}
        self.assertIn("\u5927\u65b0\u534e\u822a\u7a7a\u6709\u9650\u516c\u53f8", names)
        self.assertTrue(any((row.get("year") or 0) < 2020 for row in rows))


if __name__ == "__main__":
    unittest.main()
