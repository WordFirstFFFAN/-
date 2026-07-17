from __future__ import annotations

import base64
import hashlib
import json
import zlib
from dataclasses import dataclass
from typing import Any


DEFAULT_MAX_SNAPSHOT_ITEM_BYTES = 16 * 1024 * 1024


class ReportSnapshotError(ValueError):
    pass


@dataclass(frozen=True)
class EncodedReportSnapshot:
    payload_base64: str
    payload_sha256: str
    uncompressed_bytes: int
    compressed_bytes: int
    content_encoding: str = "zlib"
    content_type: str = "application/json"


def validate_report_snapshot_payload(payload: Any) -> None:
    if payload is None:
        raise ReportSnapshotError("snapshot payload is empty")
    if isinstance(payload, dict):
        if payload.get("ok") is False:
            raise ReportSnapshotError(str(payload.get("error") or "snapshot payload returned ok=false"))
        if payload.get("success") is False:
            raise ReportSnapshotError(str(payload.get("error") or "snapshot payload returned success=false"))


def encode_report_snapshot(
    payload: Any,
    *,
    max_uncompressed_bytes: int = DEFAULT_MAX_SNAPSHOT_ITEM_BYTES,
) -> EncodedReportSnapshot:
    validate_report_snapshot_payload(payload)
    try:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ReportSnapshotError(f"snapshot payload is not JSON serializable: {exc}") from exc
    if len(raw) > max_uncompressed_bytes:
        raise ReportSnapshotError(
            f"snapshot payload exceeds {max_uncompressed_bytes} bytes: {len(raw)}"
        )
    compressed = zlib.compress(raw, level=6)
    return EncodedReportSnapshot(
        payload_base64=base64.b64encode(compressed).decode("ascii"),
        payload_sha256=hashlib.sha256(raw).hexdigest(),
        uncompressed_bytes=len(raw),
        compressed_bytes=len(compressed),
    )


def decode_report_snapshot(
    payload_base64: str,
    *,
    expected_sha256: str = "",
    expected_uncompressed_bytes: int | None = None,
    content_encoding: str = "zlib",
) -> Any:
    if content_encoding != "zlib":
        raise ReportSnapshotError(f"unsupported snapshot encoding: {content_encoding}")
    try:
        compressed = base64.b64decode(payload_base64.encode("ascii"), validate=True)
        raw = zlib.decompress(compressed)
    except (ValueError, zlib.error) as exc:
        raise ReportSnapshotError(f"snapshot payload cannot be decoded: {exc}") from exc
    if expected_uncompressed_bytes is not None and len(raw) != expected_uncompressed_bytes:
        raise ReportSnapshotError(
            f"snapshot payload size mismatch: expected {expected_uncompressed_bytes}, got {len(raw)}"
        )
    actual_sha256 = hashlib.sha256(raw).hexdigest()
    if expected_sha256 and actual_sha256 != expected_sha256:
        raise ReportSnapshotError(
            f"snapshot payload checksum mismatch: expected {expected_sha256}, got {actual_sha256}"
        )
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReportSnapshotError(f"snapshot payload is not valid UTF-8 JSON: {exc}") from exc
