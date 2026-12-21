# REPLICATE_ORIGINAL_FINANCIAL_BILL_SELECTION — Deprecated

**What it was:** A sanity-check script (`3_select_export_bills.py`) to replicate the financial bill selection from an earlier working paper, pulling from the same SQLite databases (`bill.db`, `bill_subjects.db`, `bill_text.db`) to verify the bill counts match. Applied the same policy area + subjects pre-filter (`selected_bill_policies_subjects.json`) plus an additional keyword scan against full text and summary (`keywords.txt`).

**Why deprecated:** The databases were confirmed to be working correctly. This folder is not part of the current pipeline (which classifies wage/hour bills across all categories via LLMs); it belongs to a separate financial bills project.
