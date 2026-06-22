import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from policy_content_server import sanitize_report_body_citations, strip_report_body_citations


class ReportBodyCitationSanitizerTest(unittest.TestCase):
    def test_strip_body_citation_markers_without_touching_numbers(self):
        text = "产业规模达到8591.7亿元[1][2]，2026年突破1万亿元[7][8]。"

        self.assertEqual("产业规模达到8591.7亿元，2026年突破1万亿元。", strip_report_body_citations(text))

    def test_sanitize_payload_keeps_sources_and_evidence_metadata(self):
        payload = {
            "ok": True,
            "data": {
                "content": "规模达到8591.7亿元[1][2]。",
                "analysis": "岗位需求增长30%[7]，普通数字保留。",
                "paragraphs": ["第一段[3]。", "第二段含2026年。"],
                "sources": [{"index": 1, "title": "来源[1]", "url": "https://example.test/a[1]"}],
                "evidence": ["证据[2]保留"],
                "sourceData": {"note": "元数据[3]保留"},
            },
        }

        sanitized = sanitize_report_body_citations(payload)

        self.assertEqual("规模达到8591.7亿元。", sanitized["data"]["content"])
        self.assertEqual("岗位需求增长30%，普通数字保留。", sanitized["data"]["analysis"])
        self.assertEqual(["第一段。", "第二段含2026年。"], sanitized["data"]["paragraphs"])
        self.assertEqual(payload["data"]["sources"], sanitized["data"]["sources"])
        self.assertEqual(payload["data"]["evidence"], sanitized["data"]["evidence"])
        self.assertEqual(payload["data"]["sourceData"], sanitized["data"]["sourceData"])


if __name__ == "__main__":
    unittest.main()
