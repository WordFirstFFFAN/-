import base64
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from report_snapshot_codec import (
    ReportSnapshotError,
    decode_report_snapshot,
    encode_report_snapshot,
)


class ReportSnapshotCodecTest(unittest.TestCase):
    def test_round_trip_preserves_unicode_json(self):
        payload = {"ok": True, "data": {"title": "无人机应用技术", "rows": [1, 2, 3]}}

        encoded = encode_report_snapshot(payload)
        decoded = decode_report_snapshot(
            encoded.payload_base64,
            expected_sha256=encoded.payload_sha256,
            expected_uncompressed_bytes=encoded.uncompressed_bytes,
        )

        self.assertEqual(payload, decoded)
        self.assertGreater(encoded.uncompressed_bytes, 0)
        self.assertGreater(encoded.compressed_bytes, 0)
        self.assertTrue(encoded.payload_base64)

    def test_rejects_failed_api_payload(self):
        with self.assertRaisesRegex(ReportSnapshotError, "query failed"):
            encode_report_snapshot({"ok": False, "error": "query failed"})

    def test_rejects_oversized_payload(self):
        with self.assertRaisesRegex(ReportSnapshotError, "exceeds"):
            encode_report_snapshot({"data": "x" * 200}, max_uncompressed_bytes=32)

    def test_detects_checksum_mismatch(self):
        encoded = encode_report_snapshot({"ok": True, "data": [1, 2, 3]})

        with self.assertRaisesRegex(ReportSnapshotError, "checksum mismatch"):
            decode_report_snapshot(encoded.payload_base64, expected_sha256="0" * 64)

    def test_rejects_corrupt_compressed_data(self):
        corrupt = base64.b64encode(b"not-zlib").decode("ascii")

        with self.assertRaisesRegex(ReportSnapshotError, "cannot be decoded"):
            decode_report_snapshot(corrupt)


if __name__ == "__main__":
    unittest.main()
