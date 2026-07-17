from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = Path(r"D:\person\Desktop\区域政策.txt")
DEFAULT_OUTPUT = PROJECT_ROOT / "source" / "scripts" / "data" / "regional_policy_background.json"
EXPECTED_PROVINCE_COUNT = 31

SECTION_RE = re.compile(r"^（(?P<index>\d{1,2})）(?P<province>.+?)\s*$")
REFERENCE_RE = re.compile(r"(?:\[\s*\d+(?:\s*[-,，、]\s*\d+)*\s*\])+")


def clean_text(text: str) -> str:
    text = REFERENCE_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_sections(text: str) -> dict[str, dict[str, object]]:
    regions: dict[str, dict[str, object]] = {}
    current_province = ""
    current_index: int | None = None
    current_paragraphs: list[str] = []

    def flush() -> None:
        nonlocal current_province, current_index, current_paragraphs
        if not current_province:
            return
        paragraphs = [item for item in current_paragraphs if item]
        regions[current_province] = {
            "index": current_index,
            "province": current_province,
            "paragraphs": paragraphs,
            "content": "\n".join(paragraphs),
        }
        current_province = ""
        current_index = None
        current_paragraphs = []

    for raw_line in text.splitlines():
        line = clean_text(raw_line)
        if not line or line == "2．区域背景":
            continue
        match = SECTION_RE.match(line)
        if match:
            flush()
            current_index = int(match.group("index"))
            current_province = clean_text(match.group("province"))
            continue
        if current_province:
            current_paragraphs.append(line)
    flush()
    return regions


def build_payload(source: Path) -> dict[str, object]:
    text = source.read_text(encoding="utf-8-sig")
    regions = parse_sections(text)
    indexes = {int(item.get("index") or 0) for item in regions.values()}
    return {
        "generatedAt": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "generatedFrom": str(source),
        "sourceNote": "Parsed from user-provided regional policy TXT; runtime reads this versioned project JSON, not the desktop path.",
        "count": len(regions),
        "expectedProvinceCount": EXPECTED_PROVINCE_COUNT,
        "cleaningRule": "removed numeric bracket references and collapsed whitespace",
        "runtimeReadsDatabase": False,
        "runtimeCallsModel": False,
        "missingIndexes": sorted(set(range(1, EXPECTED_PROVINCE_COUNT + 1)) - indexes),
        "regions": regions,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build regional policy background JSON from regional policy txt.")
    parser.add_argument("--source", default=str(DEFAULT_SOURCE), help="Source txt path.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output JSON path.")
    args = parser.parse_args()

    source = Path(args.source)
    output = Path(args.output)
    if not source.exists():
        raise FileNotFoundError(source)
    payload = build_payload(source)
    if payload["count"] != EXPECTED_PROVINCE_COUNT:
        raise ValueError(f"Expected {EXPECTED_PROVINCE_COUNT} provinces, got {payload['count']}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {output} with {payload['count']} provinces")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
