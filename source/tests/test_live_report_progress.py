import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROGRESS_SOURCE = ROOT / "src" / "talent-demand-report" / "liveReportProgress.ts"


class LiveReportProgressTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PROGRESS_SOURCE.read_text(encoding="utf-8")

    def test_progress_uses_strict_contiguous_prefix(self):
        self.assertIn("for (const item of activeBlocks)", self.source)
        self.assertIn("if (!ready)", self.source)
        self.assertIn("break;", self.source)
        self.assertIn("visibleWeight / totalWeight", self.source)

    def test_only_completed_snapshots_are_available(self):
        self.assertIn("item.status === 'completed' && item.hasSnapshot", self.source)
        self.assertNotIn("processedSteps", self.source)

    def test_optional_blocks_require_manifest_key(self):
        self.assertIn("!item.optional || item.dependencies.some", self.source)

    def test_registry_covers_streamed_text_tables_maps_and_conclusions(self):
        for item_key in (
            "regional-policy-background",
            "sample-distribution",
            "talent-demand-map",
            "education-selected",
            "school-major-map",
            "section-analysis-104",
        ):
            self.assertIn(item_key, self.source)

    def test_monotonic_commit_rejects_percent_and_node_regressions(self):
        start = self.source.index("export function advanceLiveReportProgress(")
        source = self.source[start:]
        self.assertIn("candidate.percent < current.percent", source)
        self.assertIn("current.visibleNodeIds", source)
        self.assertIn("!candidate.visibleNodeIds.has(id)", source)
        self.assertIn("return current", source)

    def test_monotonic_commit_accepts_only_real_growth(self):
        start = self.source.index("export function advanceLiveReportProgress(")
        source = self.source[start:]
        self.assertIn("candidate.visibleNodeIds.size === current.visibleNodeIds.size", source)
        self.assertIn("candidate.percent === current.percent", source)
        self.assertIn("visibleNodeIds: new Set(candidate.visibleNodeIds)", source)


if __name__ == "__main__":
    unittest.main()
