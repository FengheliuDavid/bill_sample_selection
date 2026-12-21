#!/usr/bin/env python3
"""
Re-runs the 54 Opus API-error bills from the full-sample run.

Reads the existing output CSV, finds rows where category_opus == 'API error',
calls Opus only on those bills (GPT-4o results are kept as-is), updates the
CSV in-place, and regenerates the manual review xlsx.

Uses a longer inter-call sleep (15 s) and more aggressive retry backoff
(5 attempts: 10 s, 20 s, 40 s, 80 s, 160 s) to avoid rate-limit failures.
"""

import csv
import json
import os
import time
from datetime import datetime
from pathlib import Path

import anthropic
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

csv.field_size_limit(10_000_000)

# ---------------------------------------------------------------------------
# Paths (same as compare_full_sample_bills_08_10_4o_opus.py)
# ---------------------------------------------------------------------------
KEY_FILE   = Path(r"D:\Dropbox\fengheliu\tools\keys.txt")
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR   = SCRIPT_DIR.parent

META_CSV   = SCRIPT_DIR / "INPUT" / "llm_input_metadata_no_prefilter.csv"
TEXT_DIR   = Path(r"D:\bill_summary\llm_input_texts_no_prefilter\llm_input_texts_no_prefilter")
PROMPT_MD  = REPO_DIR / "HPC" / "8_llm_categorize_VT27_bills_prompt_08_10.md"
OUTPUT_CSV = SCRIPT_DIR / "OUTPUT" / "llm_bill_VT27_compare_full_08_10_4o_opus.csv"
REVIEW_XLS = REPO_DIR / "manual_review_full_08_10_4o_opus.xlsx"
COST_FILE  = SCRIPT_DIR / "OUTPUT" / "api_cost_full_08_10_4o_opus.txt"

OPUS_MODEL   = "claude-opus-4-6"
INTER_SLEEP  = 5    # seconds between successful Opus calls
MAX_ATTEMPTS = 3    # retry attempts per bill
MAX_TOKENS   = 1500 # enough for chain-of-thought + JSON output
CHECKPOINT   = SCRIPT_DIR / "OUTPUT" / "rerun_opus_errors_checkpoint.json"

# ---------------------------------------------------------------------------
# Load Anthropic key
# ---------------------------------------------------------------------------
def load_anthropic_key(key_file: Path) -> str:
    if key_file.exists():
        for line in key_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("sk-ant-"):
                return line
            if ": sk-ant-" in line:
                return line.split(": ", 1)[1].strip()
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if key:
        return key
    raise FileNotFoundError("No Anthropic key found.")

claude_client = anthropic.Anthropic(api_key=load_anthropic_key(KEY_FILE))

# ---------------------------------------------------------------------------
# Build system prompt
# ---------------------------------------------------------------------------
def build_system_prompt(md_path: Path) -> str:
    text = md_path.read_text(encoding="utf-8")
    before = text.split("## Bill Information")[0].rstrip()
    output = "## Output" + text.split("## Output")[1].rstrip()
    return before + "\n\n" + output

SYSTEM_PROMPT = build_system_prompt(PROMPT_MD)

# ---------------------------------------------------------------------------
# Load metadata (only need fields for error bills)
# ---------------------------------------------------------------------------
meta = {}
with open(META_CSV, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        meta[r["bill_id"]] = r

print(f"Metadata loaded: {len(meta)} bills")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def build_user_message(bill_id: str, row: dict) -> str:
    text_file = TEXT_DIR / f"{bill_id}_summary.txt"
    summary   = text_file.read_text(encoding="utf-8").strip() if text_file.exists() else row.get("summary", "")
    return (
        f"## Bill Information\n\n"
        f"**Official title:** {row['official_title']}\n"
        f"**Short title:** {row['short_title']}\n"
        f"**Policy area:** {row['policy_area']}\n"
        f"**Subjects:** {row['subjects']}\n"
        f"**Summary:**\n{summary}"
    )

def strip_code_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        if text.endswith("```"):
            text = text[:-3].rstrip()
        return text
    # Handle chain-of-thought: Opus sometimes prepends reasoning before the JSON
    if not text.startswith(("{", "[")):
        idx = text.rfind("\n{")
        if idx >= 0:
            return text[idx + 1:]
        idx = text.rfind("{")
        if idx >= 0:
            return text[idx:]
    return text

def parse_response(content: str) -> tuple[str, str, str, str]:
    # raw_decode parses the first valid JSON object and ignores trailing text
    # (handles Opus adding commentary after the closing })
    parsed, _ = json.JSONDecoder().raw_decode(content.strip())
    cats          = parsed.get("categories", [])
    bill_type     = parsed.get("bill_type", "")
    bill_category = parsed.get("bill_category", "")
    reason        = parsed.get("reason", "")
    cats_str      = ";".join(str(c) for c in cats) if cats else ""
    return cats_str, bill_type, bill_category, reason

out_fields = [
    "bill_id", "official_title", "short_title", "policy_area", "subjects",
    "category_qwen",   "bill_type_qwen",   "bill_category_qwen",   "reason_qwen",
    "category_4o",     "bill_type_4o",     "bill_category_4o",     "reason_4o",
    "category_opus",   "bill_type_opus",   "bill_category_opus",   "reason_opus",
]

# ---------------------------------------------------------------------------
# Load existing output CSV
# ---------------------------------------------------------------------------
rows: list[dict] = []
with open(OUTPUT_CSV, encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

error_rows = [r for r in rows if r["category_opus"].strip() == "API error"]
print(f"Rows with Opus API error: {len(error_rows)}")

# ---------------------------------------------------------------------------
# Load checkpoint (skip already-fixed bills from a previous interrupted run)
# ---------------------------------------------------------------------------
done: dict[str, dict] = {}
if CHECKPOINT.exists():
    import json as _json
    done = _json.loads(CHECKPOINT.read_text(encoding="utf-8"))
    print(f"Checkpoint loaded: {len(done)} bills already fixed.")

# ---------------------------------------------------------------------------
# Re-run Opus on error bills
# ---------------------------------------------------------------------------
opus_input_tokens = opus_output_tokens = 0
fixed = len(done)
still_failed = 0

for i, row in enumerate(error_rows, 1):
    bill_id = row["bill_id"]

    # Already fixed in a previous run — apply saved result and skip API call
    if bill_id in done:
        saved = done[bill_id]
        row["category_opus"]      = saved["category_opus"]
        row["bill_type_opus"]     = saved["bill_type_opus"]
        row["bill_category_opus"] = saved["bill_category_opus"]
        row["reason_opus"]        = saved["reason_opus"]
        print(f"[{i}/{len(error_rows)}] {bill_id} — restored from checkpoint")
        continue

    m = meta.get(bill_id)
    if not m:
        print(f"[{i}/{len(error_rows)}] {bill_id} — no metadata, skipping")
        still_failed += 1
        continue

    print(f"\n[{i}/{len(error_rows)}] {bill_id}")
    user_msg = build_user_message(bill_id, m)

    op_cats = op_bt = op_bc = op_reason = "API error"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = claude_client.messages.create(
                model=OPUS_MODEL,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
                temperature=0.0,
                max_tokens=MAX_TOKENS,
            )
            content = strip_code_fence(resp.content[0].text)
            op_cats, op_bt, op_bc, op_reason = parse_response(content)
            opus_input_tokens  += resp.usage.input_tokens
            opus_output_tokens += resp.usage.output_tokens
            print(f"  Opus: [{op_cats or '-'}] [{op_bt or '-'}] [{op_bc or '-'}] -- {op_reason[:80]}")
            fixed += 1
            break
        except Exception as e:
            wait = 5 * (2 ** (attempt - 1))   # 5, 10, 20 s
            print(f"  Opus retry {attempt}/{MAX_ATTEMPTS}: {e}  (waiting {wait}s)")
            time.sleep(wait)

    # Update row in-place
    row["category_opus"]      = op_cats
    row["bill_type_opus"]     = op_bt
    row["bill_category_opus"] = op_bc
    row["reason_opus"]        = op_reason

    # Save to checkpoint if successful
    if op_cats != "API error":
        done[bill_id] = {
            "category_opus":      op_cats,
            "bill_type_opus":     op_bt,
            "bill_category_opus": op_bc,
            "reason_opus":        op_reason,
        }
        import json as _json
        CHECKPOINT.write_text(_json.dumps(done, ensure_ascii=False, indent=2), encoding="utf-8")

    # Sleep between calls to stay under rate limit
    if i < len(error_rows):
        time.sleep(INTER_SLEEP)

print(f"\nFixed: {fixed} / {len(error_rows)}   Still failed: {len(error_rows) - fixed}")

# ---------------------------------------------------------------------------
# Write updated CSV
# ---------------------------------------------------------------------------
with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=out_fields)
    writer.writeheader()
    writer.writerows(rows)

print(f"Updated CSV saved: {OUTPUT_CSV}")

# Remove checkpoint on successful completion
if CHECKPOINT.exists():
    CHECKPOINT.unlink()
    print("Checkpoint deleted.")

# ---------------------------------------------------------------------------
# Regenerate manual review xlsx
# ---------------------------------------------------------------------------
def is_flagged(val):
    return str(val).strip() not in ("", "0", "0.0", "[]", "API error")

def get_summary(bill_id: str) -> str:
    txt = TEXT_DIR / f"{bill_id}_summary.txt"
    if not txt.exists():
        return ""
    words = txt.read_text(encoding="utf-8").strip().split()
    return " ".join(words[:150])

disagree_rows = [r for r in rows if is_flagged(r["category_4o"]) != is_flagged(r["category_opus"])]
print(f"\nGPT-4o vs Opus disagreements (updated): {len(disagree_rows)}")

header_font        = Font(bold=True, color="FFFFFF")
header_fill_4o     = PatternFill("solid", fgColor="1F4E79")
header_fill_opus   = PatternFill("solid", fgColor="3B1A6B")
header_fill_meta   = PatternFill("solid", fgColor="404040")
header_fill_manual = PatternFill("solid", fgColor="7B2C2C")

fill_4o_yes   = PatternFill("solid", fgColor="BDD7EE")
fill_opus_yes = PatternFill("solid", fgColor="D9C9F0")

columns = [
    ("bill_id",         "bill_id",              14, "meta"),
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

fill_map = {"meta": header_fill_meta, "4o": header_fill_4o,
            "opus": header_fill_opus, "manual": header_fill_manual}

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
        if field == "__summary__":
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
print(f"Manual review workbook saved: {REVIEW_XLS}")

# ---------------------------------------------------------------------------
# Append cost to existing cost file
# ---------------------------------------------------------------------------
OPUS_INPUT_PRICE  = 15.00 / 1_000_000
OPUS_OUTPUT_PRICE = 75.00 / 1_000_000
opus_cost = opus_input_tokens * OPUS_INPUT_PRICE + opus_output_tokens * OPUS_OUTPUT_PRICE

addendum = f"""
--- Re-run of {len(error_rows)} Opus API-error bills ---
Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Fixed:     {fixed} / {len(error_rows)}
Opus cost: ${opus_cost:.4f}
"""

with open(COST_FILE, "a", encoding="utf-8") as f:
    f.write(addendum)

print(addendum)
