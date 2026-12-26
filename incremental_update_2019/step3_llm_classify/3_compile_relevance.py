"""Apply the December 23 final workbook to the incremental model comparison."""
import csv
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "OUTPUT"
FINAL = ROOT / "manual_review/manual_review_incremental_4o_opus_with_dates_AS_AR_12.23.26_final.xlsx"
ORIGINAL = ROOT.parents[1] / "step1_pull_bills/llm_input_metadata_no_prefilter.csv"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def decisions(sheet, field, bills, choices):
    rows = iter(sheet.values)
    headers = list(next(rows))
    # The final Manual Review sheet labels its bill ID column "4o".
    if headers[0] == "4o" and sheet.title == "Manual Review":
        headers[0] = "bill_id"
    result = {}
    for values in rows:
        if not any(values):
            continue
        row = dict(zip(headers, values))
        key = row["bill_id"]
        if key in result or key not in bills or row["official_title"] != bills[key]["official_title"]:
            raise ValueError(f"Check ID and title on {sheet.title}: {key}")
        label = row[field]
        if label not in choices:
            raise ValueError(f"Unknown decision for {key}: {label}")
        result[key] = (choices[label], label, row.get("same_bill_as"), row.get("notes"))
    return result


def main():
    rows = read_csv(OUT / "compare_incremental_4o_opus.csv")
    bills = {r["bill_id"]: r for r in rows}
    if len(bills) != 241 or len(rows) != len(bills):
        raise ValueError("Expected 241 distinct candidates")
    if any(r["bill_id"] in bills for r in read_csv(ORIGINAL)):
        raise ValueError("Overlap with the original Step 1 sample")

    votes = {i: (r["category_4o"], r["category_opus"]) for i, r in bills.items()}
    if any(v not in ("", "1") for pair in votes.values() for v in pair):
        raise ValueError("Unresolved model response")
    book = load_workbook(FINAL, read_only=True, data_only=True)
    manual = decisions(book["Manual Review"], "manual_decision", bills,
                       {"4o-Yes": True, "Opus-Yes": True, "4o-No": False, "Opus-No": False})
    extra = decisions(book["additional 3 bills"], "final_decision", bills,
                      {"Relevant": True, "Not relevant": False})
    book.close()
    if len(manual) != 54 or set(manual) != {i for i, (a, b) in votes.items() if a != b}:
        raise ValueError("Manual decisions must cover exactly the 54 disagreements")
    if len(extra) != 3 or manual.keys() & extra.keys():
        raise ValueError("Expected three distinct agreement decisions")

    for i, row in bills.items():
        source = "model agreement"
        if i in manual or i in extra:
            source = "Manual Review" if i in manual else "additional 3 bills"
            keep, label, match, notes = (manual if i in manual else extra)[i]
        else:
            keep, label, match, notes = votes[i][0] == "1", "", "", ""
        row.update(decision_source=source, review_decision=label, same_bill_as=match,
                   review_notes=notes, relevant=int(keep))

    selected = [r for r in rows if r["relevant"]]
    for filename, data in [("incremental_relevance_audit.csv", rows),
                           ("incremental_relevant_bills.csv", selected)]:
        with (OUT / filename).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(data)
    print(Counter((r["decision_source"], r["relevant"]) for r in rows))
    print(f"Selected {len(selected)} of {len(rows)} bills")


if __name__ == "__main__":
    main()
