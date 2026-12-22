"""Compare ProPublica bulk JSON with the frozen Step 1 inputs. Windows, Python 3.12+."""
import csv
import hashlib
import json
import sqlite3
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "INPUT"
OUT = ROOT / "OUTPUT"
ARCHIVE = (ROOT.parents[3] / "z__Archive_1.18.24/Congress Bill Voting"
           / "Project Congress Bills Voting -- all/data/bill.db")
SAMPLE = ROOT.parents[1] / "step1_pull_bills/llm_input_metadata_no_prefilter.csv"
URL = "https://s3.amazonaws.com/pp-projects-static/congress/bills/"
TYPES = {"hr", "s", "hjres", "sjres"}


def write(name, fields, rows):
    with (OUT / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields.split())
        w.writerows(rows)


def baseline():
    db = sqlite3.connect(ARCHIVE.as_uri() + "?mode=ro", uri=True)
    dates = dict(db.execute("SELECT bill_id, introduced_at FROM meta "
                            "WHERE introduced_at BETWEEN '2000-01-01' AND '2019-12-31'"))
    summaries = {i: s.strip() for i, s in db.execute("SELECT bill_id,text FROM summary")
                 if i in dates and s and s.strip()}
    db.close()
    with SAMPLE.open(encoding="utf-8-sig", newline="") as f:
        ids = [r["bill_id"] for r in csv.DictReader(f)]
    assert len(dates) == 102593 and len(ids) == len(set(ids)) == 94365
    assert summaries.keys() == set(ids), "Original cohort changed"
    return dates, summaries


def refresh():
    records, sources = {}, []
    for term in range(106, 117):
        path = RAW / f"{term}.zip"
        if not path.exists():
            temp = path.with_suffix(".part")
            subprocess.run(["curl.exe", "-fsS", "--retry", "3", "--remote-time",
                            "-o", str(temp), URL + path.name], check=True)
            with ZipFile(temp):
                pass
            temp.rename(path)
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        before = len(records)
        with ZipFile(path) as z:
            for name in z.namelist():
                parts = name.split("/")
                if parts[-1] != "data.json" or parts[-3] not in TYPES:
                    continue
                d = json.loads(z.read(name))
                i, date = d["bill_id"], d["introduced_at"]
                assert i == f"{parts[-2]}-{term}", (path, name, i)
                if "2000-01-01" <= date <= "2019-12-31":
                    assert i not in records, i
                    s = d.get("summary") or {}
                    records[i] = (date, (s.get("text") or "").strip(),
                                  d["official_title"], d.get("short_title"), s.get("date"))
        count = len(records) - before
        assert count > 0, path
        stat = path.stat()
        modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
        acquired = datetime.fromtimestamp(stat.st_birthtime).astimezone().isoformat()
        sources.append((term, URL + path.name, acquired, modified, digest, count))
        print(term, count, flush=True)
    write("sources", "congress url local_file_created source_modified_utc sha256 measures_in_window", sources)
    return records


def main():
    for folder in (RAW, OUT):
        folder.mkdir(exist_ok=True)
    old, original = baseline()
    new = refresh()
    cutoff = max(old.values())
    counts = {str(y): Counter() for y in range(2000, 2020)}
    for i, date in old.items():
        row = counts[date[:4]]
        row["frozen"] += 1
        row["original_sample"] += int(i in original)
        row["absent_in_refresh"] += int(i not in new)
    additions, changed, missing, audit = [], [], [], []
    for i, (date, text, title, short, summary_date) in sorted(new.items(), key=lambda p: (p[1][0], p[0])):
        row = counts[date[:4]]
        row["refreshed"] += 1
        row["with_summary"] += bool(text)
        if i in original:
            reason = "unchanged" if text == original[i] else "changed" if text else "summary_lost"
            if reason == "changed":
                changed.append((i, date, original[i], text))
        elif not text:
            reason = "still_missing" if i in old else "new_missing"
            missing.append((i, date, reason, title))
        else:
            reason = ("recovered" if i in old else
                      "after_cutoff" if date > cutoff else "other_new")
            additions.append((i, date, reason, title, short, summary_date, text))
            row["incremental"] += 1
        row[reason] += 1
        audit.append((i, old.get(i), date, reason))
    audit.extend((i, old[i], "", "absent_in_refresh") for i in sorted(old.keys() - new.keys()))
    fields = ("frozen original_sample refreshed with_summary recovered after_cutoff other_new "
              "incremental still_missing new_missing changed summary_lost absent_in_refresh combined_sample")
    for row in counts.values():
        row["combined_sample"] = row["original_sample"] + row["incremental"]
    counts["Total"] = sum(counts.values(), Counter())
    assert len({a[0] for a in additions} - original.keys()) == len(additions)
    assert len(audit) == len(old.keys() | new.keys())
    write("annual_coverage_audit", "year " + fields,
          ([y] + [r[k] for k in fields.split()] for y, r in counts.items()))
    write("bill_comparison", "bill_id original_date refreshed_date status", audit)
    write("incremental_bill_ids", "bill_id introduced_at reason official_title short_title summary_date summary", additions)
    write("changed_existing_summaries", "bill_id introduced_at original_summary refreshed_summary", changed)
    write("missing_summaries", "bill_id introduced_at reason official_title", missing)
    print(counts["Total"])


if __name__ == "__main__":
    main()
