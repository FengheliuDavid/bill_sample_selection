#!/usr/bin/env python3
"""
Pull full bill text from bill_text.db for a given list of bill_ids and save
each as {bill_id}_full_text.txt in the same directory as this script.

Reads bill_ids from:
  step3_llm_classify/OUTPUT/4_scoped_in_bills/4_scoped_in_bills.csv
  (all 1,132 scoped-in bills, pre- and post-2010)

Databases (same source as step1_pull_bills/prepare_llm_input.py):
  D:/Dropbox/Legislator_PACs_AR_AS/z__Archive_1.18.24/
      Congress Bill Voting/
      Project Congress Bills Voting -- all/data/
          bill.db
          bill_text.db

Output: INPUT/full_text/{bill_id}_full_text.txt  (one file per bill with available text)
        INPUT/pull_full_texts_coverage.txt  (coverage report)

Already-existing _full_text.txt files are skipped (not re-extracted).
"""

import csv
import sqlite3
from pathlib import Path

from bs4 import BeautifulSoup

SCRIPT_DIR  = Path(__file__).resolve().parent          # step5.../INPUT/
STEP5_DIR   = SCRIPT_DIR.parent                        # step5.../
STEP3_DIR   = STEP5_DIR.parent / "step3_llm_classify"

SCOPED_IN_CSV = STEP3_DIR / "OUTPUT" / "4_scoped_in_bills" / "4_scoped_in_bills.csv"
ARCHIVE_DIR = Path(r"D:\Dropbox\Legislator_PACs_AR_AS\z__Archive_1.18.24\Congress Bill Voting\Project Congress Bills Voting -- all")
DB_BILL     = ARCHIVE_DIR / "data" / "bill.db"
DB_TEXT     = ARCHIVE_DIR / "data" / "bill_text.db"

OUT_DIR     = SCRIPT_DIR / "full_text"   # save _full_text.txt files here
OUT_DIR.mkdir(exist_ok=True)
COVERAGE    = SCRIPT_DIR / "pull_full_texts_coverage.txt"

# ---------------------------------------------------------------------------
# Load bill_ids from scoped-in set
# ---------------------------------------------------------------------------
with open(SCOPED_IN_CSV, encoding="utf-8") as f:
    bill_ids = [r["bill_id"] for r in csv.DictReader(f)]

print(f"Bill IDs in scoped-in set: {len(bill_ids)}")

# ---------------------------------------------------------------------------
# Connect to databases
# ---------------------------------------------------------------------------
conn = sqlite3.connect(DB_TEXT)
conn.executescript(f"attach database '{DB_BILL}' as bill")
cursor = conn.cursor()

# ---------------------------------------------------------------------------
# Pull full text via package_name join (same logic as step1_pull_bills)
# ---------------------------------------------------------------------------
sql_ids = ",".join(f"'{b}'" for b in bill_ids)

cursor.execute(f"""
    SELECT bm.bill_id, dd.text_html
    FROM   bill_meta bm
    JOIN   download_data dd ON dd.package_name = bm.package_name
    WHERE  bm.bill_id IN ({sql_ids})
""")
raw_rows = cursor.fetchall()
conn.close()

print(f"Raw rows returned from bill_text.db: {len(raw_rows)}")

# Deduplicate: keep one row per bill_id (first occurrence)
seen = set()
rows = []
for bill_id, text_html in raw_rows:
    if bill_id not in seen:
        seen.add(bill_id)
        rows.append((bill_id, text_html))

print(f"Unique bill_ids with text:          {len(rows)}")

# ---------------------------------------------------------------------------
# Parse HTML -> plain text and save
# ---------------------------------------------------------------------------
saved = 0
skipped_existing = 0
empty_html = 0

for bill_id, text_html in rows:
    out_path = OUT_DIR / f"{bill_id}_full_text.txt"
    if out_path.exists():
        skipped_existing += 1
        continue
    if not text_html:
        empty_html += 1
        continue
    plain = BeautifulSoup(text_html, "lxml").get_text()
    out_path.write_text(plain, encoding="utf-8")
    saved += 1

missing = len(bill_ids) - len(rows)

# ---------------------------------------------------------------------------
# Coverage report
# ---------------------------------------------------------------------------
total_on_disk = sum(1 for b in bill_ids if (OUT_DIR / f"{b}_full_text.txt").exists())
lines = [
    f"pull_full_texts.py coverage report",
    f"===================================",
    f"Bills in scoped-in set:           {len(bill_ids)}",
    f"Rows found in bill_text.db:       {len(rows)}",
    f"  - already existed (skipped):    {skipped_existing}",
    f"  - newly saved as _full_text.txt: {saved}",
    f"  - empty text_html (skipped):    {empty_html}",
    f"Missing from bill_text.db:        {missing}",
    f"",
    f"Total _full_text.txt on disk: {total_on_disk}/{len(bill_ids)} ({total_on_disk/len(bill_ids)*100:.1f}%)",
]
print("\n".join(lines))
COVERAGE.write_text("\n".join(lines), encoding="utf-8")
print(f"\nCoverage report saved: {COVERAGE}")
