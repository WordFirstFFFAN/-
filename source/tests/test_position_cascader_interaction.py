import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SELECT_VIEW = ROOT / "src" / "app" / "views" / "drone_data_platform" / "talent_demand_select.vue"


class PositionCascaderInteractionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SELECT_VIEW.read_text(encoding="utf-8")

    def test_leaf_name_click_forwards_to_enabled_native_checkbox(self):
        self.assertIn('@click="onPositionOptionClick($event, data)"', self.source)
        self.assertIn("hasPositionOptionChildren(data) || data.disabled || data.includedByParent", self.source)
        self.assertIn(".el-checkbox:not(.is-disabled)", self.source)
        self.assertIn("event.stopPropagation()", self.source)
        self.assertIn("checkbox.click()", self.source)

    def test_unnamed_positions_are_filtered_before_rendering(self):
        self.assertIn("function isVisiblePositionRow", self.source)
        self.assertIn("title !== '未命名岗位'", self.source)
        self.assertIn("payload.data.items.filter(isVisiblePositionRow)", self.source)

    def test_leaf_label_uses_available_row_width(self):
        self.assertIn(":global(.tdr-position-option) {", self.source)
        self.assertIn("width: 100%;", self.source)
        self.assertIn("cursor: pointer;", self.source)


if __name__ == "__main__":
    unittest.main()
