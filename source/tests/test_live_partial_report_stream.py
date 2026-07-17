import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "src" / "talent-demand-report" / "reportTaskStore.ts"
LIST_VIEW = ROOT / "src" / "app" / "views" / "drone_data_platform" / "talent_demand_report_list.vue"
REPORT_VIEW = ROOT / "src" / "app" / "views" / "drone_data_platform" / "talent_demand_report.vue"
SERVER = ROOT / "scripts" / "policy_content_server.py"


class LivePartialReportStreamTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = STORE.read_text(encoding="utf-8")
        cls.list_view = LIST_VIEW.read_text(encoding="utf-8")
        cls.report_view = REPORT_VIEW.read_text(encoding="utf-8")
        cls.server = SERVER.read_text(encoding="utf-8")

    def test_partial_snapshot_registration_is_separate_from_complete_validation(self):
        partial_start = self.store.index("function mergePartialReportTaskSnapshot(")
        partial_end = self.store.index("export function getRegisteredReportTaskSnapshotKeys", partial_start)
        partial_source = self.store[partial_start:partial_end]
        self.assertNotIn("validateReportTaskSnapshotManifest", partial_source)
        self.assertNotIn("registerReportTaskSnapshot", partial_source)
        self.assertIn("item.status === 'completed' && item.hasSnapshot", partial_source)
        self.assertIn("增量报告快照包含未完成数据项", partial_source)

        complete_start = self.store.index("function validateReportTaskSnapshotManifest(")
        complete_end = self.store.index("function registerReportTaskSnapshot(", complete_start)
        complete_source = self.store[complete_start:complete_end]
        self.assertIn("manifest.status !== 'completed' || !manifest.snapshotReady", complete_source)

    def test_partial_hydration_only_fetches_new_completed_items(self):
        start = self.store.index("export async function hydratePartialReportTaskSnapshot(")
        end = self.store.index("async function sha256Hex", start)
        source = self.store[start:end]
        self.assertIn("!registeredKeys.has(key)", source)
        self.assertIn("fetchReportTaskSnapshotBatch", source)
        self.assertIn("newItemKeys", source)

    def test_generating_backend_task_can_open_but_cannot_download(self):
        open_start = self.list_view.index("function openReport(task: ReportTask)")
        open_end = self.list_view.index("function withDownloadFlag", open_start)
        open_source = self.list_view[open_start:open_end]
        self.assertIn("if (!task.backendTask && !isReportTaskCacheComplete(task))", open_source)
        self.assertIn("navigateWithFallback(task.reportUrl)", open_source)
        self.assertIn("v-if=\"taskReady(task)\"", self.list_view)
        self.assertIn("查看生成中报告", self.list_view)
        self.assertIn("/^pending-/u.test(task.id)", self.list_view)

    def test_report_tree_and_catalog_share_the_same_live_prefix(self):
        self.assertIn('v-for="chapter in displayedReportSections"', self.report_view)
        self.assertIn("visit(displayedReportSections.value)", self.report_view)
        self.assertIn("filterLiveReportNodes", self.report_view)
        self.assertIn("liveReportVisibleNodeIds", self.report_view)

    def test_live_mode_never_falls_back_to_business_queries(self):
        self.assertIn("X-Talent-Report-Snapshot-Pending", self.report_view)
        self.assertIn("status: 425", self.report_view)
        self.assertIn("该部分报告仍在生成", self.report_view)
        self.assertIn("hydratePartialReportTaskSnapshot", self.report_view)

    def test_normal_and_completed_paths_remain_isolated(self):
        self.assertIn("if (!isReportTaskView.value)", self.report_view)
        self.assertIn("hydrateReportTaskSnapshotBundle", self.report_view)
        self.assertIn("manifest.status !== 'completed' || !manifest.snapshotReady", self.store)
        self.assertIn("if (isLiveGeneratingTaskView.value", self.report_view)

    def test_polling_is_incremental_and_cleaned_up(self):
        self.assertIn("snapshot.newItemKeys", self.report_view)
        self.assertIn("scheduleLiveReportRefresh(token)", self.report_view)
        self.assertIn("clearLiveReportPollTimer()", self.report_view)
        self.assertIn("stopLiveReport({ reset: true })", self.report_view)

    def test_backend_progress_uses_successfully_completed_snapshots(self):
        generation_start = self.server.index("def run_report_task_generation(")
        generation_end = self.server.index("def start_report_task_async", generation_start)
        generation_source = self.server[generation_start:generation_end]
        self.assertIn("round((completed / max(total_steps, 1)) * 100)", generation_source)
        self.assertNotIn("round((processed / max(total_steps, 1)) * 100)", generation_source)
        self.assertNotIn("round((max(processed, completed) / max(total_steps, 1)) * 100)", generation_source)

    def test_backend_generation_order_is_report_first(self):
        order_start = self.server.index("report_order = [")
        order_end = self.server.index("return steps", order_start)
        order_source = self.server[order_start:order_end]
        self.assertLess(order_source.index('"policy-store"'), order_source.index('"regional-policy-background"'))
        self.assertLess(order_source.index('"sample-distribution"'), order_source.index('"industry-scale"'))
        self.assertLess(order_source.index('"national-demand-analysis"'), order_source.index('"talent-demand-map"'))
        self.assertLess(order_source.index('"school-major-map"'), order_source.index('"section-analysis-101"'))

    def test_sidebar_progress_is_above_completion_and_remains_visible(self):
        progress_index = self.report_view.index('class="sidebar-generation-progress"')
        completion_index = self.report_view.index('class="completion"')
        self.assertLess(progress_index, completion_index)
        self.assertIn("sidebarGenerationPercent", self.report_view)
        self.assertIn("sidebarReportCompleted", self.report_view)
        self.assertIn("sidebarCompletionText", self.report_view)
        self.assertIn("sidebar-generation-progress-track", self.report_view)
        sidebar_style_start = self.report_view.index(".report-sidebar {")
        sidebar_style_end = self.report_view.index("}", sidebar_style_start)
        self.assertIn("padding-top: 16px", self.report_view[sidebar_style_start:sidebar_style_end])

    def test_live_progress_is_committed_monotonically(self):
        self.assertIn("advanceLiveReportProgress", self.report_view)
        refresh_start = self.report_view.index("async function refreshLiveReportSnapshot(")
        refresh_end = self.report_view.index("function startLiveReport()", refresh_start)
        refresh_source = self.report_view[refresh_start:refresh_end]
        self.assertIn("commitLiveReportProgress({", refresh_source)
        self.assertNotIn("liveReportVisibleNodeIds.value = new Set(progress.visibleNodeIds)", refresh_source)

    def test_completion_releases_gate_after_full_snapshot_is_ready(self):
        finish_start = self.report_view.index("async function finishLiveReportSnapshot(")
        finish_end = self.report_view.index("async function refreshLiveReportSnapshot(", finish_start)
        finish_source = self.report_view[finish_start:finish_end]
        hydrate_index = finish_source.index("hydrateReportTaskSnapshotBundle")
        release_index = finish_source.index("liveReportActive.value = false")
        self.assertLess(hydrate_index, release_index)
        self.assertIn("commitCompleteLiveReportProgress()", finish_source)

    def test_catalog_rows_use_stable_keyed_enter_transitions(self):
        self.assertIn('<TransitionGroup name="catalog-stream">', self.report_view)
        self.assertIn(':key="item.id"', self.report_view)
        self.assertIn(".catalog-stream-enter-active", self.report_view)

    def test_catalog_titles_wait_for_visible_body_headings(self):
        self.assertIn("const snapshotCatalogItems = computed<CatalogItem[]>(() =>", self.report_view)
        self.assertIn("const streamVisibleCatalogIds = ref<Set<string>>(new Set())", self.report_view)
        catalog_start = self.report_view.index("const catalogItems = computed<CatalogItem[]>(() =>")
        catalog_end = self.report_view.index("function createWorkflowSteps", catalog_start)
        catalog_source = self.report_view[catalog_start:catalog_end]
        self.assertIn("snapshotCatalogItems.value", catalog_source)
        self.assertIn("streamVisibleCatalogIds.value.has(item.id)", catalog_source)

        sync_start = self.report_view.index("function syncCatalogCompletionFromVisibleHeadings()")
        sync_end = self.report_view.index("function syncCatalogWithStreamElement", sync_start)
        sync_source = self.report_view[sync_start:sync_end]
        self.assertIn("snapshotCatalogItems.value", sync_source)
        self.assertIn("!committed.has(item.id) && !isCatalogHeadingVisible(item.id)", sync_source)
        self.assertIn("streamVisibleCatalogIds.value = visible", sync_source)

    def test_live_stream_waits_instead_of_finishing_between_snapshots(self):
        finish_start = self.report_view.index("function finishReportStream(): void")
        finish_end = self.report_view.index("function refreshReportStreamDynamicContent", finish_start)
        finish_source = self.report_view[finish_start:finish_end]
        wait_index = finish_source.index("liveReportActive.value && !reportTaskContentReady.value")
        complete_index = finish_source.index("reportStreamCompleted.value = true")
        self.assertLess(wait_index, complete_index)
        self.assertIn("reportStreamCurrentLabel.value = '等待后续内容'", finish_source)
        self.assertIn("return", finish_source[wait_index:complete_index])

    def test_frontend_stream_playback_uses_double_speed_multiplier(self):
        self.assertIn("const REPORT_STREAM_PLAYBACK_TIME_SCALE = 0.5", self.report_view)
        self.assertIn("function reportStreamPlaybackDelay(milliseconds: number)", self.report_view)
        for delay in (20, 90, 58, 82, 110, 180):
            self.assertIn(f"reportStreamPlaybackDelay({delay})", self.report_view)
        self.assertIn("--report-stream-playback-duration", self.report_view)
        self.assertIn("var(--report-stream-playback-duration, 90ms) ease-out", self.report_view)
        self.assertIn("animation: report-stream-enter var(--report-stream-playback-duration, 90ms) ease both", self.report_view)

    def test_reliability_waits_are_not_accelerated(self):
        self.assertIn("const REPORT_STREAM_VISUAL_MIN_WAIT_MS = 450", self.report_view)
        self.assertIn("const REPORT_STREAM_VISUAL_MAX_WAIT_MS = 2000", self.report_view)
        self.assertIn("const REPORT_STREAM_VISUAL_POLL_MS = 140", self.report_view)
        self.assertIn("function scheduleLiveReportRefresh(token: number, delay = 1500)", self.report_view)
        self.assertNotIn("reportStreamPlaybackDelay(REPORT_STREAM_VISUAL_POLL_MS)", self.report_view)


if __name__ == "__main__":
    unittest.main()
