#!/usr/bin/env python3
"""
Regenerate manual_review_full_08_10_4o_opus.xlsx from the final output CSV.
Adds introduced_at column (from metadata) right after bill_id.
"""

import csv
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

csv.field_size_limit(10_000_000)

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR   = SCRIPT_DIR.parent

OUTPUT_CSV = SCRIPT_DIR / "OUTPUT" / "llm_bill_VT27_compare_full_08_10_4o_opus.csv"
META_CSV   = SCRIPT_DIR / "INPUT" / "llm_input_metadata_no_prefilter.csv"
TEXT_DIR   = Path(r"D:\bill_summary\llm_input_texts_no_prefilter\llm_input_texts_no_prefilter")
REVIEW_XLS = REPO_DIR / "manual_review_full_08_10_4o_opus.xlsx"

# ---------------------------------------------------------------------------
# Load output CSV
# ---------------------------------------------------------------------------
rows = list(csv.DictReader(open(OUTPUT_CSV, encoding="utf-8")))
print(f"Total rows: {len(rows)}")

# ---------------------------------------------------------------------------
# Load metadata for introduced_at
# ---------------------------------------------------------------------------
meta = {}
with open(META_CSV, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        meta[r["bill_id"]] = r.get("introduced_at", "")

# ---------------------------------------------------------------------------
# Filter to GPT vs Opus disagreements
# ---------------------------------------------------------------------------
def is_flagged(val):
    return str(val).strip() not in ("", "0", "0.0", "[]", "API error")

disagree_rows = [r for r in rows if is_flagged(r["category_4o"]) != is_flagged(r["category_opus"])]
print(f"GPT-4o vs Opus disagreements: {len(disagree_rows)}")

# ---------------------------------------------------------------------------
# Build xlsx
# ---------------------------------------------------------------------------
def get_summary(bill_id: str) -> str:
    txt = TEXT_DIR / f"{bill_id}_summary.txt"
    if not txt.exists():
        return ""
    words = txt.read_text(encoding="utf-8").strip().split()
    return " ".join(words[:150])

header_font        = Font(bold=True, color="FFFFFF")
header_fill_4o     = PatternFill("solid", fgColor="1F4E79")
header_fill_opus   = PatternFill("solid", fgColor="3B1A6B")
header_fill_meta   = PatternFill("solid", fgColor="404040")
header_fill_manual = PatternFill("solid", fgColor="7B2C2C")

fill_4o_yes   = PatternFill("solid", fgColor="BDD7EE")
fill_opus_yes = PatternFill("solid", fgColor="D9C9F0")

# (header_label, field_key_or_special, col_width, group)
# field_key "__introduced__" and "__summary__" are handled specially
columns = [
    ("bill_id",         "bill_id",              14, "meta"),
    ("introduced_at",   "__introduced__",        14, "meta"),
    ("official_title",  "official_title",        60, "meta"),
    ("short_title",     "short_title",           30, "meta"),
    ("policy_area",     "policy_area",           20, "meta"),
    ("summary",         "__summary__",           60, "meta"),
    ("4o_cat",          "category_4o",            7, "4o"),
    ("4o_type",         "bill_type_4o",          14, "4o"),
    ("4o_bill_cat",     "bill_category_4o",      12, "4o"),
    ("4o_reason",       "reason_4o",             60, "4o"),
    ("opus_cat",        "category_opus",          8, "opus"),
    ("opus_type",       "bill_type_opus",        14, "opus"),
    ("opus_bill_cat",   "bill_category_opus",    12, "opus"),
    ("opus_reason",     "reason_opus",           60, "opus"),
    ("manual_decision", None,                    16, "manual"),
    ("notes",           None,                    40, "manual"),
]

fill_map = {
    "meta":   header_fill_meta,
    "4o":     header_fill_4o,
    "opus":   header_fill_opus,
    "manual": header_fill_manual,
}

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Manual Review"

for col_idx, (header, _, width, group) in enumerate(columns, 1):
    cell = ws.cell(row=1, column=col_idx, value=header)
    cell.font = header_font
    cell.fill = fill_map[group]
    cell.alignment = Alignment(wrap_text=False, vertical="center")
    ws.column_dimensions[cell.column_letter].width = width

ws.row_dimensions[1].height = 20

for row_idx, r in enumerate(disagree_rows, 2):
    flagged_4o   = is_flagged(r["category_4o"])
    flagged_opus = is_flagged(r["category_opus"])

    for col_idx, (_, field, _, group) in enumerate(columns, 1):
        if field == "__introduced__":
            value = meta.get(r["bill_id"], "")
        elif field == "__summary__":
            value = get_summary(r["bill_id"])
        else:
            value = r.get(field, "") if field else ""
        cell = ws.cell(row=row_idx, column=col_idx, value=value)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if group == "4o" and flagged_4o:
            cell.fill = fill_4o_yes
        elif group == "opus" and flagged_opus:
            cell.fill = fill_opus_yes

ws.freeze_panes = "A2"
wb.save(REVIEW_XLS)
print(f"Saved: {REVIEW_XLS}")
