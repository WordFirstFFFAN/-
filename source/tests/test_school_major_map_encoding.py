import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from policy_content_server import PolicyContentState


def mysql_hex(value: str) -> str:
    return value.encode("utf-8").hex().upper()


class FakeSchoolMajorMapState(PolicyContentState):
    def __init__(self):
        self.queries = []

    def run_lengjing_query(self, query):
        self.queries.append(query)
        if "AS title_hex" in query:
            return [
                {
                    "id": "22",
                    "title_hex": mysql_hex("低空技术与工程"),
                    "code_hex": mysql_hex("140003TK"),
                    "grade": "1",
                    "school_count": "12",
                }
            ]
        if "AS national_total" in query:
            return [{"national_total": "12"}]
        if "AS unclassified_count" in query:
            return [{"unclassified_count": "0"}]
        return []


class SchoolMajorMapEncodingTest(unittest.TestCase):
    def test_major_title_and_code_are_read_from_utf8_hex_columns(self):
        state = FakeSchoolMajorMapState()

        payload = state.get_school_major_map(None, "普通本科")

        self.assertEqual(
            [
                {
                    "id": 22,
                    "title": "低空技术与工程",
                    "code": "140003TK",
                    "level": "本科",
                    "school_count": 12,
                }
            ],
            payload["majors"],
        )
        major_query = next(query for query in state.queries if "AS title_hex" in query)
        self.assertIn("HEX(COALESCE(m.title, '')) AS title_hex", major_query)
        self.assertIn("HEX(COALESCE(m.code, '')) AS code_hex", major_query)


if __name__ == "__main__":
    unittest.main()
