"""Turn a transfer-list workbook into the anonymised JSON the site serves.

Same shape as backend/data/transfer_gpa_2024.json, minus the original row number:
the publication order is dropped and the records are shuffled so the file cannot
be lined up row-by-row with the school's published list.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import random
import statistics
from collections import defaultdict

import openpyxl

HEADER_ROW = 4
FIRST_DATA_ROW = 5


def clean(value) -> str:
    return " ".join(str(value or "").split()).strip()


def read_records(path: pathlib.Path) -> list[dict]:
    sheet = openpyxl.load_workbook(path, data_only=True).worksheets[0]
    records = []
    for row in range(FIRST_DATA_ROW, sheet.max_row + 1):
        values = [sheet.cell(row, col).value for col in range(1, 7)]
        if values[0] is None:
            continue
        gpa = values[5]
        if gpa is None:
            continue
        records.append(
            {
                "from_major": clean(values[1]),
                "to_major": clean(values[2]),
                "category": clean(values[3]),
                "choice": clean(values[4]),
                "gpa": round(float(gpa), 6),
            }
        )
    return records


def summarise(records: list[dict]) -> dict:
    by_major = defaultdict(list)
    for record in records:
        by_major[record["to_major"]].append(record["gpa"])
    summary = {}
    for major, values in by_major.items():
        values.sort()
        summary[major] = {
            "count": len(values),
            "min": round(min(values), 4),
            "p25": round(values[max(0, int(len(values) * 0.25) - 1)], 4),
            "median": round(statistics.median(values), 4),
            "p75": round(values[min(len(values) - 1, int(len(values) * 0.75))], 4),
            "max": round(max(values), 4),
        }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("xlsx", type=pathlib.Path)
    BASE = pathlib.Path(__file__).resolve().parent.parent
    parser.add_argument("--output", type=pathlib.Path, default=None)
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--seed", type=int, default=20251201)
    args = parser.parse_args()

    output = args.output or (BASE / "data" / f"transfer_gpa_{args.year}.json")
    records = read_records(args.xlsx)
    random.Random(args.seed).shuffle(records)

    payload = {
        "title": f"{args.year}级普教本科生专业二次选择拟转专业学生名单",
        "year": args.year,
        "note": (
            "匿名化统计：仅保留专业、类别、志愿与绩点；不含姓名和完整学号，"
            "记录顺序已打乱。名单为拟转专业公示名单，不等同于最终录取结果。"
        ),
        "records": records,
        "summary": summarise(records),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"records={len(records)} majors={len(payload['summary'])} -> {output}")


if __name__ == "__main__":
    main()
