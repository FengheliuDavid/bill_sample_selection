"""Reuse the original text inputs, then the frozen database, then GovInfo."""
import argparse
import csv
import os
import re
import sqlite3
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import requests
from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
INPUT = HERE / "INPUT"
ZIP = INPUT / "materials.zip"
REPORT = INPUT / "coverage.csv"
DB = BASE.parents[1] / "z__Archive_1.18.24/Congress Bill Voting/Project Congress Bills Voting -- all/data/bill_text.db"
SUM = Path("D:/bill_summary/llm_input_texts_no_prefilter/llm_input_texts_no_prefilter")
OLD = BASE / "step4_llm_regulation_classify/INPUT/full_text"


# The first archived version of each of these bills is a Senate amendment
# (EAS). Use the complete enrolled text corresponding to the CRS summary.
ENROLLED = {"hr3108-108", "hr493-110", "hr4872-111"}


def verify(i, text):
    # Check the congressional header and bill number, allowing spaces and periods.
    number, congress = i.split("-")
    header = re.sub(r"[\s.]", "", text[:1600].lower())
    if (len(text) < 200 or congress+"thcongress" not in header or
            not re.search(re.escape(number) + r"(?!\d)", header)):
        raise ValueError(f"Check text for {i}: {text[:120]!r}")


def archive(db, wanted):
    # Scan bill_meta in the same order as the original Step 4 join. Read only
    # matching packages, avoiding a multi-GB automatic index on text_html.
    with sqlite3.connect(db.resolve().as_uri()+"?mode=ro", uri=True) as conn:
        pairs = [(i, k) for i, k in conn.execute("SELECT bill_id, package_name FROM bill_meta ORDER BY rowid")
                 if i in wanted and (i not in ENROLLED or k.endswith("enr"))]
        conn.execute("CREATE TEMP TABLE wanted (name TEXT PRIMARY KEY)")
        conn.executemany("INSERT OR IGNORE INTO wanted VALUES (?)", [(k,) for _, k in pairs])
        html = dict(conn.execute("SELECT package_name,text_html FROM download_data WHERE package_name IN (SELECT name FROM wanted)"))
    result = {}
    for i, k in pairs:
        if i not in result and html.get(k):
            text = BeautifulSoup(html[k], "lxml").get_text().strip()
            if text:
                verify(i, text)
                result[i] = ("archive", k, text)
    return result


def download(i):
    number, congress = i.split("-")
    suffix = "ih" if number.startswith("h") else "is"
    package = f"BILLS-{congress}{number}{suffix}"
    url = f"https://www.govinfo.gov/content/pkg/{package}/html/{package}.htm"
    for attempt in range(4):
        try:
            response = requests.get(url, timeout=(10, 45))
            response.raise_for_status()
            html = response.content.decode("utf-8")
            text = BeautifulSoup(html, "lxml").get_text().strip()
            verify(i, text)
            return i, ("govinfo", package, text)
        except (requests.RequestException, ValueError) as e:
            if attempt == 3:
                print(i, str(e)[:220], flush=True)
                return i, None
            time.sleep(2**attempt)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, default=DB)
    p.add_argument("--summaries", type=Path, default=SUM)
    p.add_argument("--fetch", action="store_true", help="Download remaining gaps from public GovInfo")
    args = p.parse_args()
    with (INPUT/"bills.csv").open(encoding="utf-8-sig") as f:
        bills = list(csv.DictReader(f))
    ids = {r["bill_id"] for r in bills}
    if len(ids) != len(bills) or len(ids) != 1162 or not all(re.fullmatch(r"(hr|s|hjres|sjres)\d+-\d+", i) for i in ids):
        raise ValueError("Run 1_select_bills.py first")
    summaries, texts = {}, {}
    # Resume previously validated downloads from the single local ZIP.
    if ZIP.exists() and REPORT.exists():
        with ZipFile(ZIP) as z, REPORT.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                i = row["bill_id"]
                if i in ids and row["text_source"] == "govinfo":
                    text = z.read(i+"_full_text.txt").decode()
                    verify(i, text)
                    texts[i] = ("govinfo", row["package"], text)
    inc_zip = HERE.parent / "step1_pull_bills/OUTPUT/incremental_qwen_input.zip"
    with ZipFile(inc_zip) as z:
        for row in bills:
            i = row["bill_id"]
            name = i+"_summary.txt"
            summary = ((args.summaries/name).read_text(encoding="utf-8") if row["origin"] == "original"
                       else z.read("llm_input_texts_no_prefilter/"+name).decode())
            if not summary.strip():
                raise ValueError("Empty summary: "+i)
            summaries[i] = summary.strip()
            path = OLD/(i+"_full_text.txt")
            if i not in ENROLLED and path.exists():
                text = path.read_text(encoding="utf-8").strip()
                if text:
                    verify(i, text)
                    texts[i] = ("original_file", "", text)
    print("Existing files and cached downloads:", len(texts), flush=True)
    texts.update(archive(args.db, ids-texts.keys()))
    missing = sorted(ids-texts.keys())
    print("Uncovered after local sources:", len(missing), flush=True)
    if ENROLLED.intersection(missing):
        raise ValueError("Missing enrolled text. Check the original archive.")
    if args.fetch:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for i, record in pool.map(download, missing):
                if record:
                    texts[i] = record
    with ZipFile(ZIP.with_suffix(".tmp"), "w", ZIP_DEFLATED) as z, REPORT.with_suffix(".tmp").open(
            "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bill_id","origin","text_source","package","summary_chars","text_chars","truncated","version","summary_reference_only"])
        for row in bills:
            i = row["bill_id"]
            source, package, text = texts.get(i, ("missing", "", ""))
            z.writestr(i+"_summary.txt", summaries[i])
            if text:
                z.writestr(i+"_full_text.txt", text)
            version = re.search(r"\(([A-Z0-9]+)\)\]", text[:450])
            w.writerow([i, row["origin"], source, package, len(summaries[i]), len(text), len(text)>60000,
                        version.group(1) if version else "", summaries[i].startswith("See summary of:")])
    os.replace(ZIP.with_suffix(".tmp"), ZIP)
    os.replace(REPORT.with_suffix(".tmp"), REPORT)
    print(Counter(v[0] for v in texts.values()))
    if ids-texts.keys():
        raise SystemExit("Incomplete, rerun with --fetch. See INPUT/coverage.csv.")


if __name__ == "__main__":
    main()
