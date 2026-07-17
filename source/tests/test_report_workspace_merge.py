import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VIEWS = ROOT / "src" / "app" / "views" / "drone_data_platform"
LIST_VIEW = VIEWS / "talent_demand_report_list.vue"
SELECT_VIEW = VIEWS / "talent_demand_select.vue"
ROUTER = ROOT / "src" / "talent-demand-report" / "router.ts"


class ReportWorkspaceMergeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.list_source = LIST_VIEW.read_text(encoding="utf-8")
        cls.select_source = SELECT_VIEW.read_text(encoding="utf-8")
        cls.router_source = ROUTER.read_text(encoding="utf-8")

    def test_generator_is_embedded_above_report_list(self):
        generator_index = self.list_source.index("<TalentDemandSelect")
        list_index = self.list_source.index('class="tdr-list-panel"')
        self.assertLess(generator_index, list_index)
        self.assertIn("embedded", self.list_source[generator_index:list_index])
        self.assertIn('@task-created="handleTaskCreated"', self.list_source)

    def test_create_report_interstitial_is_removed(self):
        self.assertNotIn("创建新报告", self.list_source)
        self.assertNotIn("进入配置", self.list_source)
        self.assertNotIn("tdr-create-row", self.list_source)

    def test_embedded_generator_emits_task_without_navigation(self):
        self.assertIn("defineProps<{ embedded?: boolean }>", self.select_source)
        self.assertIn("(event: 'task-created', task: ReportTask)", self.select_source)
        self.assertIn("emit('task-created', task)", self.select_source)
        self.assertIn("if (!props.embedded) router.push(REPORT_LIST_PATH)", self.select_source)
        self.assertIn("v-if=\"!embedded\" class=\"tdr-hero\"", self.select_source)
        self.assertIn("tdr-card--embedded", self.select_source)
        self.assertIn("box-sizing: border-box", self.select_source)
        self.assertIn(".tdr-body--embedded", self.select_source)

    def test_legacy_select_route_redirects_with_query_and_hash(self):
        route_start = self.router_source.index("path: reportSelectPath")
        route_end = self.router_source.index("path: reportPath", route_start)
        route_source = self.router_source[route_start:route_end]
        self.assertIn("path: reportListPath", route_source)
        self.assertIn("query: to.query", route_source)
        self.assertIn("hash: to.hash", route_source)
        self.assertNotIn("talent_demand_select.vue", route_source)

    def test_new_task_scrolls_to_the_report_list(self):
        self.assertIn("function handleTaskCreated", self.list_source)
        self.assertIn("tasks.value = getReportTasks()", self.list_source)
        self.assertIn("taskListPanel.value?.scrollIntoView", self.list_source)

    def test_report_cards_use_responsive_two_column_grid(self):
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr))", self.list_source)
        self.assertIn("min-height: 270px", self.list_source)
        responsive_start = self.list_source.index("@media (max-width: 980px)")
        responsive_source = self.list_source[responsive_start:]
        self.assertIn(".tdr-task-list", responsive_source)
        self.assertIn("grid-template-columns: 1fr", responsive_source)


if __name__ == "__main__":
    unittest.main()
