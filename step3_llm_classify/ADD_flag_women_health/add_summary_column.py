#!/usr/bin/env python3
"""
Add a summary column (first 150 words of each bill's _summary.txt) to
llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag.csv.

Input:  ADD_flag_women_health/llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag.csv
Output: ADD_flag_women_health/llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv

The summary column is inserted after policy_area, matching the column order
used in 3_regen_manual_review_full_08_10.py.
Summary text files are read from step3_llm_classify/INPUT/llm_input_texts_no_prefilter/
(same TEXT_DIR as flag_womens_health_qwen.py).
"""

import csv
from pathlib import Path

csv.field_size_limit(10_000_000)

SCRIPT_DIR  = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent   # step3_llm_classify/

INPUT_CSV  = SCRIPT_DIR / "llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag.csv"
OUTPUT_CSV = SCRIPT_DIR / "llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv"
TEXT_DIR   = Path(r"D:\bill_summary\llm_input_texts_no_prefilter\llm_input_texts_no_prefilter")


def get_summary(bill_id: str) -> str:
    txt = TEXT_DIR / f"{bill_id}_summary.txt"
    if not txt.exists():
        return ""
    words = txt.read_text(encoding="utf-8").strip().split()
    return " ".join(words[:150])


rows = list(csv.DictReader(open(INPUT_CSV, encoding="utf-8")))
print(f"Rows read: {len(rows)}")

missing = 0
for r in rows:
    summary = get_summary(r["bill_id"])
    if not summary:
        missing += 1
    r["summary"] = summary

print(f"Summary text found: {len(rows) - missing} / {len(rows)}  ({missing} blank)")

# Insert summary after policy_area; preserve all other columns in original order
original_cols = list(rows[0].keys())
original_cols.remove("summary")   # was just added; reinsert at the right position
insert_after = "policy_area"
if insert_after in original_cols:
    pos = original_cols.index(insert_after) + 1
else:
    pos = len(original_cols)        # fall back to end if column not found
out_fields = original_cols[:pos] + ["summary"] + original_cols[pos:]

with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=out_fields)
    writer.writeheader()
    writer.writerows(rows)

print(f"Saved: {OUTPUT_CSV}")
