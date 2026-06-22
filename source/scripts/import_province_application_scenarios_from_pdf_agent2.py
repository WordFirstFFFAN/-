#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent PDF -> JSON parser for province application scenarios.

This script intentionally does not touch the database or the main importer.
It uses pypdf layout text extraction, splits the PDF into province sections,
then reconstructs rows from the table's visual columns.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

from pypdf import PdfReader


PDF_PATH = Path("D:/person/Desktop/\u68f1\u5883-\u8c03\u7814\u62a5\u544a-\u5404\u7701\u5e94\u7528\u573a\u666f.pdf")
OUT_JSON = Path(__file__).resolve().parent / "data" / "province_application_scenarios_from_pdf_agent2.json"
DIAG_JSON = Path(__file__).resolve().parent / "generated" / "province_application_scenarios_from_pdf_agent2_diagnostics.json"
LAYOUT_TXT = Path(__file__).resolve().parent / "generated" / "province_application_scenarios_from_pdf_agent2_layout.txt"

PROVINCE_TITLE_RE = re.compile(
    r"(?m)^\s*(?P<idx>\d{1,2})\.\s*(?P<province>[^\n]+?(?:省|市|自治区|特别行政区))\s*$"
)
HEADER_KEYWORDS = ("本地产业", "低空技术赋能点", "需求岗位")
TABLE_HEADER_RE = re.compile(r"序\s*号|序号|本地产业|低空技术赋能点|需求岗位")
SEQ_RE = re.compile(r"^\s*(?P<seq>\d{1,2})(?=\s|$)")
TITLE_LINE_RE = re.compile(r"^\s*(?P<idx>\d{1,2})\.\s*(?P<province>.+?(?:省|市|自治区|特别行政区))\s*$")


def estimate_width(text: str) -> float:
    width = 0.0
    for ch in text:
        if ch.isspace():
            width += 3.0
        elif "\u4e00" <= ch <= "\u9fff":
            width += 9.0
        elif ch in "，。、；：（）“”":
            width += 6.0
        else:
            width += 5.0
    return width


def compact_text(text: str) -> str:
    """Normalize spaces introduced by PDF extraction without damaging Chinese text."""
    text = text.replace("\u3000", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"\s*([、，。；：（）“”])\s*", r"\1", text)
    text = re.sub(r"(?<=[A-Za-z])\s+(?=[A-Za-z])", " ", text)
    text = re.sub(r"(?<=[A-Za-z])\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[A-Za-z])", "", text)
    text = re.sub(r"(?<=[0-9])\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[0-9])", "", text)
    return text.strip()


def row_columns_from_line(line: str) -> tuple[str | None, str, str, str]:
    """Split one visual table line into seq/local/enablement/jobs columns.

    pypdf's layout extraction keeps enough horizontal whitespace for the
    original table. These character bands were checked against the PDF:
    seq ~= 0-5, local ~= 6-22, enablement ~= 23-47, jobs >= 48.
    """
    seq_match = SEQ_RE.match(line[:6])
    seq = seq_match.group("seq") if seq_match else None

    local = line[6:23]
    enablement = line[23:48]
    jobs = line[48:]

    # Some pages have a slightly wider local-industry column. If the primary
    # cut leaves the enablement column blank while there is text just to the
    # left, fall back to a later split.
    if not enablement.strip() and line[23:30].strip():
        local = line[6:28]
        enablement = line[28:51]
        jobs = line[51:]

    return seq, local.strip(), enablement.strip(), jobs.strip()


def append_col(row: dict[str, Any], key: str, text: str) -> None:
    text = compact_text(text)
    if not text:
        return
    row[key].append(text)


def extract_fragment_lines(reader: PdfReader) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []

    for page_index, page in enumerate(reader.pages):
        fragments: list[dict[str, Any]] = []
        last_y: float | None = None
        last_end_x: float | None = None

        def visitor(text: str, _cm: Any, tm: Any, _font_dict: Any, _font_size: float) -> None:
            nonlocal last_y, last_end_x
            stripped_newline = text.strip("\n")
            if not stripped_newline.strip():
                return

            text_value = stripped_newline.strip()
            x = float(tm[4])
            y = float(tm[5])
            if x == 0 and y == 0 and last_y is not None and last_end_x is not None:
                x = last_end_x
                y = last_y

            fragment = {
                "page": page_index,
                "x": x,
                "y": y,
                "gy": page_index * 1000.0 + y,
                "text": text_value,
            }
            fragments.append(fragment)
            last_y = y
            last_end_x = x + estimate_width(text_value)

        page.extract_text(visitor_text=visitor)

        fragments.sort(key=lambda item: (item["y"], item["x"]))
        page_lines: list[dict[str, Any]] = []
        for fragment in fragments:
            if not page_lines or abs(page_lines[-1]["y"] - fragment["y"]) > 2.0:
                page_lines.append(
                    {
                        "page": page_index,
                        "y": fragment["y"],
                        "gy": fragment["gy"],
                        "fragments": [fragment],
                    }
                )
            else:
                page_lines[-1]["fragments"].append(fragment)

        for line in page_lines:
            line["fragments"].sort(key=lambda item: item["x"])
            line["text"] = compact_text("".join(item["text"] for item in line["fragments"]))
        lines.extend(page_lines)

    return lines


def parse_rows_from_fragments(lines: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    province_lines: dict[str, list[dict[str, Any]]] = {}
    current_province: str | None = None
    in_table = False

    for line in sorted(lines, key=lambda item: (item["page"], item["y"])):
        title = TITLE_LINE_RE.match(line["text"])
        if title:
            current_province = compact_text(title.group("province"))
            province_lines.setdefault(current_province, [])
            in_table = False
            continue

        if current_province is None:
            continue

        if all(keyword in line["text"] for keyword in HEADER_KEYWORDS):
            in_table = True
            continue
        if in_table and line["text"] == "号":
            continue
        if in_table:
            province_lines[current_province].append(line)

    return {
        province: build_rows_from_province_lines(table_lines)
        for province, table_lines in province_lines.items()
    }


def build_rows_from_province_lines(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    fragments = [
        fragment
        for line in lines
        for fragment in line["fragments"]
        if not TABLE_HEADER_RE.search(fragment["text"]) and fragment["text"] != "号"
    ]
    seqs = [
        {
            "sequence": int(fragment["text"]),
            "gy": fragment["gy"],
        }
        for fragment in fragments
        if 70 <= fragment["x"] <= 115 and re.fullmatch(r"\d{1,2}", fragment["text"])
    ]
    seqs.sort(key=lambda item: item["gy"])

    rows: list[dict[str, Any]] = []
    for index, seq in enumerate(seqs):
        previous_gy = seqs[index - 1]["gy"] if index else None
        next_gy = seqs[index + 1]["gy"] if index + 1 < len(seqs) else None
        low = ((previous_gy + seq["gy"]) / 2.0) if previous_gy is not None else -1.0
        high = ((seq["gy"] + next_gy) / 2.0) if next_gy is not None else float("inf")

        row_fragments = [
            fragment
            for fragment in fragments
            if low < fragment["gy"] < high
            and not (70 <= fragment["x"] <= 115 and re.fullmatch(r"\d{1,2}", fragment["text"]))
        ]
        columns = {"localIndustry": [], "enablement": [], "demandJobs": []}
        for key, min_x, max_x in (
            ("localIndustry", 120, 235),
            ("enablement", 235, 380),
            ("demandJobs", 380, 1000),
        ):
            col_lines: dict[float, list[dict[str, Any]]] = {}
            for fragment in row_fragments:
                if min_x <= fragment["x"] < max_x:
                    col_lines.setdefault(fragment["gy"], []).append(fragment)
            for gy in sorted(col_lines):
                line_text = "".join(
                    item["text"]
                    for item in sorted(col_lines[gy], key=lambda item: item["x"])
                )
                columns[key].append(line_text)

        rows.append(
            {
                "sequence": seq["sequence"],
                "localIndustry": compact_text("".join(columns["localIndustry"])),
                "enablement": compact_text("".join(columns["enablement"])),
                "demandJobs": compact_text("".join(columns["demandJobs"])),
            }
        )

    return rows


def find_table_start(body: str) -> int:
    """Return the character offset where the province table starts."""
    offset = 0
    for line in body.splitlines(keepends=True):
        if all(keyword in line for keyword in HEADER_KEYWORDS):
            return offset
        offset += len(line)
    return -1


def split_sections(layout_text: str) -> list[dict[str, Any]]:
    matches = list(PROVINCE_TITLE_RE.finditer(layout_text))
    sections: list[dict[str, Any]] = []
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(layout_text)
        body = layout_text[start:end].strip("\n")
        sections.append(
            {
                "sequence": int(match.group("idx")),
                "province": compact_text(match.group("province")),
                "body": body,
            }
        )
    return sections


def parse_section(section: dict[str, Any], rows_by_province: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    body = section["body"]
    table_start = find_table_start(body)
    if table_start >= 0:
        paragraph_text = body[:table_start].strip()
        table_text = body[table_start:]
    else:
        paragraph_text = body.strip()
        table_text = ""

    paragraphs = [
        compact_text(p)
        for p in re.split(r"\n\s*\n", paragraph_text)
        if compact_text(p)
    ]
    if len(paragraphs) > 1:
        paragraphs = [compact_text("".join(paragraphs))]

    return {
        "province": section["province"],
        "paragraphs": paragraphs,
        "rows": rows_by_province.get(section["province"], []),
    }


def main() -> None:
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"PDF not found: {PDF_PATH}")

    reader = PdfReader(str(PDF_PATH))
    page_texts = [
        page.extract_text(extraction_mode="layout") or ""
        for page in reader.pages
    ]
    layout_text = "\n".join(page_texts)

    sections = split_sections(layout_text)
    fragment_lines = extract_fragment_lines(reader)
    rows_by_province = parse_rows_from_fragments(fragment_lines)
    regions = [parse_section(section, rows_by_province) for section in sections]

    payload = {
        "generatedAt": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "sourcePdfFile": str(PDF_PATH),
        "parser": Path(__file__).name,
        "pageCount": len(reader.pages),
        "provinceCount": len(regions),
        "rowCount": sum(len(region["rows"]) for region in regions),
        "regions": regions,
    }

    diagnostics = {
        "provinceCount": payload["provinceCount"],
        "rowCount": payload["rowCount"],
        "provinceRows": {
            region["province"]: len(region["rows"])
            for region in regions
        },
        "emptyFieldRows": [
            {
                "province": region["province"],
                "sequence": row["sequence"],
                "emptyFields": [
                    key
                    for key in ("localIndustry", "enablement", "demandJobs")
                    if not row.get(key)
                ],
            }
            for region in regions
            for row in region["rows"]
            if any(not row.get(key) for key in ("localIndustry", "enablement", "demandJobs"))
        ],
        "provinces": [region["province"] for region in regions],
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    DIAG_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    DIAG_JSON.write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
    LAYOUT_TXT.write_text(layout_text, encoding="utf-8")

    print(f"script={Path(__file__).as_posix()}")
    print(f"json={OUT_JSON.as_posix()}")
    print(f"diagnostics={DIAG_JSON.as_posix()}")
    print(f"province_count={payload['provinceCount']}")
    print(f"row_count={payload['rowCount']}")
    print(f"empty_field_rows={len(diagnostics['emptyFieldRows'])}")


if __name__ == "__main__":
    main()
