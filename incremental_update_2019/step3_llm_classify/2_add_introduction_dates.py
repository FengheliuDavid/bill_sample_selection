"""Add Excel dates to the saved Step 3 review workbook without calling either API."""
import csv
from copy import copy
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "manual_review/manual_review_incremental_4o_opus.xlsx"
OUTPUT = SOURCE.with_name(SOURCE.stem + "_with_dates.xlsx")
META = ROOT.parent / "step1_pull_bills/OUTPUT/llm_input_metadata_no_prefilter.csv"
RESULTS = ROOT / "OUTPUT/compare_incremental_4o_opus.csv"


def index(path):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = row["bill_id"]
            if not key or key in rows:
                raise ValueError(f"Missing or duplicate ID in {path.name}: {key}")
            rows[key] = row
    return rows


def contents(sheet):
    return [[(c.value, c.comment.text if c.comment else None) for c in row] for row in sheet]


def main():
    meta, results = index(META), index(RESULTS)
    expected = {i for i, r in results.items() if r["category_4o"] != r["category_opus"]}
    book = load_workbook(SOURCE)
    sheet = book["Manual Review"]
    before = contents(sheet)
    ids = [row[0][0] for row in before[1:]]
    if sheet["A1"].value != "bill_id" or len(ids) != len(expected) or set(ids) != expected:
        raise ValueError("Review rows do not match the Step 3 disagreements.")
    if "introduced_at" in [c.value for c in sheet[1]]:
        raise ValueError("Source already contains introduced_at.")

    # openpyxl shifts the cells but leaves column widths in their old positions.
    for j in range(sheet.max_column, 1, -1):
        sheet.column_dimensions[get_column_letter(j + 1)].width = (
            sheet.column_dimensions[get_column_letter(j)].width
        )
    sheet.insert_cols(2)
    sheet.column_dimensions["B"].width = 16
    sheet["B1"] = "introduced_at"
    sheet["B1"]._style = copy(sheet["A1"]._style)
    for row, key in enumerate(ids, 2):
        iso = meta[key]["introduced_at"]
        if iso != results[key]["introduced_at"]:
            raise ValueError(f"Conflicting introduction dates for {key}")
        cell = sheet.cell(row, 2, date.fromisoformat(iso))
        cell._style = copy(sheet.cell(row, 1)._style)
        cell.number_format = "yyyy-mm-dd"

    with TemporaryDirectory(dir=OUTPUT.parent) as folder:
        temp = Path(folder) / OUTPUT.name
        book.save(temp)
        checked = load_workbook(temp)["Manual Review"]
        after = contents(checked)
        if [r[:1] + r[2:] for r in after] != before:
            raise ValueError("Original review values or comments changed.")
        for row, key in enumerate(ids, 2):
            if checked.cell(row, 2).value.date().isoformat() != meta[key]["introduced_at"]:
                raise ValueError(f"Date verification failed for {key}")
        if OUTPUT.exists():
            if contents(load_workbook(OUTPUT)["Manual Review"]) != after:
                raise FileExistsError("Dated workbook differs. Preserve reviewer edits before rebuilding.")
            print("Existing dated workbook matches the verified result.")
        else:
            temp.rename(OUTPUT)
    print(f"Verified {len(ids)} dates in {OUTPUT.name}")


if __name__ == "__main__":
    main()
