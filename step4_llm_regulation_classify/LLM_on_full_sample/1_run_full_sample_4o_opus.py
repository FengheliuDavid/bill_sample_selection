#!/usr/bin/env python3
"""
Classify regulatory direction (tighten / loosen) for ALL 1,132 scoped-in bills
from 4_scoped_in_bills.csv using GPT-4o and Claude Opus independently.

Inputs:
  - step3_llm_classify/OUTPUT/4_scoped_in_bills/4_scoped_in_bills.csv
  - ../INPUT/tighten_loosen_prompt_9.29.26.md   (system prompt)
  - D:/bill_summary/llm_input_texts_no_prefilter/{bill_id}_summary.txt
  - ../INPUT/full_text/{bill_id}_full_text.txt  (551 / 1,132 bills have this;
        pre-2010 bills and 14 2010+ bills not in bill_sample_final.csv will
        fall back to "[Full text not available]")

Outputs (each run in its own timestamped subfolder under OUTPUT/):
  - OUTPUT/<timestamp>/regulation_direction_full_4o_opus.csv
  - OUTPUT/<timestamp>/regulation_direction_full_4o_opus_checkpoint.csv  (deleted on success)
  - OUTPUT/<timestamp>/regulation_direction_full_manual_review.xlsx
  - OUTPUT/<timestamp>/api_cost_full_4o_opus.txt

Cost estimate: ~$0.13-0.14 per bill (GPT-4o + Opus combined)
               ~$150-160 for the full 1,132-bill run
"""

import csv
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

import anthropic
from openai import OpenAI
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

csv.field_size_limit(10_000_000)

CHECKPOINT_N   = 20        # save checkpoint every N new bills
MAX_FULL_TEXT  = 60_000    # chars; truncate very long bills to stay within context

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
KEY_FILE      = Path(r"D:\Dropbox\fengheliu\tools\keys.txt")
SCRIPT_DIR    = Path(__file__).resolve().parent
STEP5_DIR     = SCRIPT_DIR.parent
STEP3_DIR     = STEP5_DIR.parent / "step3_llm_classify"

SCOPED_IN_CSV = STEP3_DIR / "OUTPUT" / "4_scoped_in_bills" / "4_scoped_in_bills.csv"
PROMPT_MD     = STEP5_DIR / "INPUT" / "tighten_loosen_prompt_9.29.26.md"
SUMMARY_DIR   = Path(r"D:\bill_summary\llm_input_texts_no_prefilter\llm_input_texts_no_prefilter")
FULL_TEXT_DIR = STEP5_DIR / "INPUT" / "full_text"

OUTPUT_BASE   = SCRIPT_DIR / "OUTPUT"

# Each run gets its own timestamped subfolder.  If a checkpoint from a prior
# interrupted run already exists somewhere under OUTPUT, resume that run
# (use its folder) rather than creating a new one.
_ckpt_name   = "regulation_direction_full_4o_opus_checkpoint.csv"
_candidates  = sorted(OUTPUT_BASE.glob(f"*/{_ckpt_name}"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
if _candidates:
    RUN_DIR = _candidates[0].parent
    print(f"Resuming interrupted run from: {RUN_DIR.name}")
else:
    RUN_DIR = OUTPUT_BASE / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    print(f"New run folder: {RUN_DIR.name}")

OUTPUT_CSV  = RUN_DIR / "regulation_direction_full_4o_opus.csv"
CHECKPOINT  = RUN_DIR / "regulation_direction_full_4o_opus_checkpoint.csv"
REVIEW_XLS  = RUN_DIR / "regulation_direction_full_manual_review.xlsx"
COST_FILE   = RUN_DIR / "api_cost_full_4o_opus.txt"

GPT_MODEL   = "gpt-4o"
OPUS_MODEL  = "claude-opus-4-6"

EXPECTED_FIELDS = [
    "direct_increases", "direct_decreases", "potential_spillover", "net_effect",
    "increase_sentences", "decrease_sentences",
    "net_effect_uncertain", "net_effect_reason", "tax_credit_bill", "notes",
]

# ---------------------------------------------------------------------------
# Load API keys  (same loader as step3)
# ---------------------------------------------------------------------------
def load_openai_key(key_file: Path) -> str:
    if key_file.exists():
        for line in key_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("sk-") and "ant" not in line:
                return line
            if ": sk-" in line and "ant" not in line:
                return line.split(": ", 1)[1].strip()
    key = os.environ.get("OPENAI_API_KEY", "")
    if key:
        return key
    raise FileNotFoundError("No OpenAI key found.")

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

gpt_client    = OpenAI(api_key=load_openai_key(KEY_FILE))
claude_client = anthropic.Anthropic(api_key=load_anthropic_key(KEY_FILE))

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = PROMPT_MD.read_text(encoding="utf-8").strip()

# ---------------------------------------------------------------------------
# Load all scoped-in bills (no sampling — use all 1,132)
# ---------------------------------------------------------------------------
with open(SCOPED_IN_CSV, encoding="utf-8") as f:
    all_bills = list(csv.DictReader(f))

TOTAL_N = len(all_bills)
print(f"Loaded {TOTAL_N} scoped-in bills from {SCOPED_IN_CSV.name}")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def get_summary(bill_id: str) -> str:
    txt = SUMMARY_DIR / f"{bill_id}_summary.txt"
    if txt.exists():
        return txt.read_text(encoding="utf-8").strip()
    return ""

def get_full_text(bill_id: str) -> str:
    txt = FULL_TEXT_DIR / f"{bill_id}_full_text.txt"
    if not txt.exists():
        return "[Full text not available]"
    text = txt.read_text(encoding="utf-8").strip()
    if len(text) > MAX_FULL_TEXT:
        text = text[:MAX_FULL_TEXT] + f"\n\n[... truncated at {MAX_FULL_TEXT:,} chars ...]"
    return text

def build_user_message(row: dict) -> str:
    bill_id = row["bill_id"]
    return (
        f"## Bill Materials\n\n"
        f"**Official title:** {row['official_title']}\n\n"
        f"**Summary:**\n{get_summary(bill_id)}\n\n"
        f"**Full text:**\n{get_full_text(bill_id)}"
    )

def extract_json(text: str) -> str:
    """Return a parseable JSON object string from an LLM response.

    Handles:
    - Code fences  (```json ... ``` or ``` ... ```)
    - Preamble / trailing text outside the JSON object
    - Unquoted bare 'yes'/'no' values (Opus omits quotes for these)

    Uses brace-depth matching to find the correct closing brace, so stray
    '}' characters inside string values or after the JSON block don't mislead
    the extractor.
    """
    text = text.strip()
    # Strip code fence if present
    if text.startswith("```"):
        lines = text.split("\n")
        inner = lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
        text = "\n".join(inner).strip()

    # Find the JSON object via brace-depth tracking
    start = text.find("{")
    if start == -1:
        return text   # nothing to fix; let the caller raise JSONDecodeError
    depth, in_string, escape, end = 0, False, False, start
    for i, ch in enumerate(text[start:], start):
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i
                break
    text = text[start : end + 1]

    # Fix bare yes/no values that Opus emits without quotes
    # e.g.  "net_effect_uncertain": yes,  →  "net_effect_uncertain": "yes",
    text = re.sub(r':\s*yes\s*([,\n\r}])', r': "yes"\1', text)
    text = re.sub(r':\s*no\s*([,\n\r}])',  r': "no"\1',  text)
    return text

def parse_response(content: str, raw_label: str = "") -> dict:
    try:
        parsed = json.loads(extract_json(content))
        return {f: str(parsed.get(f, "API error")) for f in EXPECTED_FIELDS}
    except json.JSONDecodeError as e:
        print(f"  JSON parse error ({raw_label}): {e}")
        print(f"  Raw response (first 400 chars): {content[:400]!r}")
        raise

def empty_result() -> dict:
    return {f: "API error" for f in EXPECTED_FIELDS}

out_fields = (
    ["bill_id", "congress", "introduced_at", "official_title", "short_title"] +
    [f"{f}_4o" for f in EXPECTED_FIELDS] +
    [f"{f}_opus" for f in EXPECTED_FIELDS]
)

# ---------------------------------------------------------------------------
# Cost tracking
# ---------------------------------------------------------------------------
gpt_input_tokens = gpt_output_tokens = 0
opus_input_tokens = opus_output_tokens = 0

# ---------------------------------------------------------------------------
# Load checkpoint
# ---------------------------------------------------------------------------
done: dict[str, dict] = {}
if CHECKPOINT.exists():
    with open(CHECKPOINT, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            done[r["bill_id"]] = r
    print(f"Resumed from checkpoint: {len(done)} bills already done.")

results = list(done.values())
new_since_checkpoint = 0

# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
for idx, row in enumerate(all_bills, 1):
    bill_id = row["bill_id"]
    if bill_id in done:
        continue

    print(f"\n[{idx}/{TOTAL_N}] {bill_id}")
    user_msg = build_user_message(row)

    # --- GPT-4o ---
    gpt_result = empty_result()
    for attempt in range(1, 4):
        try:
            resp = gpt_client.chat.completions.create(
                model=GPT_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": user_msg},
                ],
                temperature=0.0,
                max_tokens=1000,
                response_format={"type": "json_object"},
            )
            gpt_result = parse_response(resp.choices[0].message.content, "GPT-4o")
            gpt_input_tokens  += resp.usage.prompt_tokens
            gpt_output_tokens += resp.usage.completion_tokens
            print(f"  GPT-4o:  net_effect={gpt_result['net_effect']}  "
                  f"increases={gpt_result['direct_increases']}  "
                  f"decreases={gpt_result['direct_decreases']}")
            break
        except Exception as e:
            print(f"  GPT-4o retry {attempt}: {e}")
            time.sleep(2 ** attempt)

    # --- Claude Opus ---
    opus_result = empty_result()
    for attempt in range(1, 4):
        try:
            resp = claude_client.messages.create(
                model=OPUS_MODEL,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
                temperature=0.0,
                max_tokens=1000,
            )
            content = resp.content[0].text
            opus_result = parse_response(content, "Opus")
            opus_input_tokens  += resp.usage.input_tokens
            opus_output_tokens += resp.usage.output_tokens
            print(f"  Opus:    net_effect={opus_result['net_effect']}  "
                  f"increases={opus_result['direct_increases']}  "
                  f"decreases={opus_result['direct_decreases']}")
            break
        except Exception as e:
            print(f"  Opus retry {attempt}: {e}")
            time.sleep(2 ** attempt)

    row_out = {
        "bill_id":        bill_id,
        "congress":       row.get("congress", ""),
        "introduced_at":  row.get("introduced_at", ""),
        "official_title": row["official_title"],
        "short_title":    row.get("short_title", ""),
        **{f"{f}_4o":   gpt_result[f]  for f in EXPECTED_FIELDS},
        **{f"{f}_opus": opus_result[f] for f in EXPECTED_FIELDS},
    }
    results.append(row_out)
    new_since_checkpoint += 1

    if new_since_checkpoint >= CHECKPOINT_N:
        with open(CHECKPOINT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=out_fields)
            writer.writeheader()
            writer.writerows(results)
        print(f"  [Checkpoint saved: {len(results)}/{TOTAL_N} rows]")
        new_since_checkpoint = 0

# ---------------------------------------------------------------------------
# Save final CSV
# ---------------------------------------------------------------------------
with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=out_fields)
    writer.writeheader()
    writer.writerows(results)

print(f"\nDone. {len(results)} rows saved to {OUTPUT_CSV}")

if CHECKPOINT.exists():
    CHECKPOINT.unlink()

# ---------------------------------------------------------------------------
# Summary stats
# ---------------------------------------------------------------------------
net_4o   = [r["net_effect_4o"]   for r in results if r["net_effect_4o"]   != "API error"]
net_opus = [r["net_effect_opus"] for r in results if r["net_effect_opus"] != "API error"]
disagree = [r for r in results if r["net_effect_4o"] != r["net_effect_opus"]
            and "API error" not in (r["net_effect_4o"], r["net_effect_opus"])]

print(f"\n=== SUMMARY ===")
print(f"Bills processed:          {len(results)}")
print(f"GPT-4o net_effect dist:   " + str({v: net_4o.count(v) for v in sorted(set(net_4o))}))
print(f"Opus net_effect dist:     " + str({v: net_opus.count(v) for v in sorted(set(net_opus))}))
print(f"net_effect disagreements: {len(disagree)}")

# ---------------------------------------------------------------------------
# Manual review xlsx  (disagreements on net_effect)
# ---------------------------------------------------------------------------
header_font        = Font(bold=True, color="FFFFFF")
header_fill_4o     = PatternFill("solid", fgColor="1F4E79")
header_fill_opus   = PatternFill("solid", fgColor="3B1A6B")
header_fill_meta   = PatternFill("solid", fgColor="404040")
header_fill_manual = PatternFill("solid", fgColor="7B2C2C")

fill_map = {"meta": header_fill_meta, "4o": header_fill_4o,
            "opus": header_fill_opus, "manual": header_fill_manual}

# columns: (header_label, result_key_or_None, width, group)
columns = [
    ("bill_id",              "bill_id",                    14, "meta"),
    ("congress",             "congress",                    8, "meta"),
    ("introduced_at",        "introduced_at",              13, "meta"),
    ("official_title",       "official_title",             55, "meta"),
    ("short_title",          "short_title",                30, "meta"),
    ("summary",              "__summary__",                55, "meta"),
    ("4o_net_effect",        "net_effect_4o",               8, "4o"),
    ("4o_increases",         "direct_increases_4o",         6, "4o"),
    ("4o_decreases",         "direct_decreases_4o",         6, "4o"),
    ("4o_spillover",         "potential_spillover_4o",      6, "4o"),
    ("4o_uncertain",         "net_effect_uncertain_4o",     7, "4o"),
    ("4o_increase_sent",     "increase_sentences_4o",      55, "4o"),
    ("4o_decrease_sent",     "decrease_sentences_4o",      55, "4o"),
    ("4o_reason",            "net_effect_reason_4o",       55, "4o"),
    ("opus_net_effect",      "net_effect_opus",             8, "opus"),
    ("opus_increases",       "direct_increases_opus",       6, "opus"),
    ("opus_decreases",       "direct_decreases_opus",       6, "opus"),
    ("opus_spillover",       "potential_spillover_opus",    6, "opus"),
    ("opus_uncertain",       "net_effect_uncertain_opus",   7, "opus"),
    ("opus_increase_sent",   "increase_sentences_opus",    55, "opus"),
    ("opus_decrease_sent",   "decrease_sentences_opus",    55, "opus"),
    ("opus_reason",          "net_effect_reason_opus",     55, "opus"),
    ("manual_decision",      None,                         16, "manual"),
    ("notes",                None,                         40, "manual"),
]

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

for row_idx, r in enumerate(disagree, 2):
    for col_idx, (_, field, _, group) in enumerate(columns, 1):
        if field == "__summary__":
            value = get_summary(r["bill_id"])[:800]   # first 800 chars in xlsx
        else:
            value = r.get(field, "") if field else ""
        cell = ws.cell(row=row_idx, column=col_idx, value=value)
        cell.alignment = Alignment(wrap_text=True, vertical="top")

ws.freeze_panes = "A2"
wb.save(REVIEW_XLS)
print(f"\nManual review saved: {REVIEW_XLS}  ({len(disagree)} disagreement rows)")

# ---------------------------------------------------------------------------
# Cost file
# ---------------------------------------------------------------------------
GPT_INPUT_PRICE   = 2.50  / 1_000_000
GPT_OUTPUT_PRICE  = 10.00 / 1_000_000
OPUS_INPUT_PRICE  = 15.00 / 1_000_000
OPUS_OUTPUT_PRICE = 75.00 / 1_000_000

gpt_cost   = gpt_input_tokens  * GPT_INPUT_PRICE  + gpt_output_tokens  * GPT_OUTPUT_PRICE
opus_cost  = opus_input_tokens * OPUS_INPUT_PRICE + opus_output_tokens * OPUS_OUTPUT_PRICE
total_cost = gpt_cost + opus_cost

cost_text = f"""API Cost - regulation_direction_full_4o_opus.py
=================================================
Run completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Prompt:        INPUT/{PROMPT_MD.name}
Bills:         {len(results)} / {TOTAL_N} total scoped-in bills

GPT-4o:        ${gpt_cost:.4f}   ({gpt_input_tokens:,} in / {gpt_output_tokens:,} out tokens)
Claude Opus:   ${opus_cost:.4f}   ({opus_input_tokens:,} in / {opus_output_tokens:,} out tokens)
TOTAL:         ${total_cost:.4f}
"""
COST_FILE.write_text(cost_text, encoding="utf-8")
print(f"Cost file saved: {COST_FILE}")
print(f"Total cost: ${total_cost:.4f}")
