"""Step 4. Default: estimate locally. Only --run submits paid requests."""
import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import csv
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
INPUT = HERE / "INPUT"
OUT = HERE / "OUTPUT"
PROMPT_MD = INPUT / "tighten_loosen_prompt_9.29.26.md"
SYSTEM_PROMPT = PROMPT_MD.read_text(encoding="utf-8").strip()
MAX_FULL_TEXT = 60_000
RATES = {"4o": (2.50, 10), "opus": (5, 25)}  # USD per million, standard API
KEY_FILE = Path(os.getenv("BILL_KEY_FILE", r"D:\Dropbox\fengheliu\tools\keys.txt"))

GPT_MODEL   = "gpt-4o"
OPUS_MODEL  = "claude-opus-4-6"

EXPECTED_FIELDS = [
    "direct_increases", "direct_decreases", "potential_spillover", "net_effect",
    "increase_sentences", "decrease_sentences",
    "net_effect_uncertain", "net_effect_reason", "tax_credit_bill", "notes",
]

# Load keys only in paid mode.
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

summaries = {}
texts = {}


def load():
    with (INPUT / "bills.csv").open(encoding="utf-8-sig", newline="") as f:
        bills = list(csv.DictReader(f))
    if len(bills) != 1162 or len({b["bill_id"] for b in bills}) != len(bills):
        raise ValueError("Unexpected sample. Rebuild inputs first.")
    old_prompt = HERE.parents[1] / "step4_llm_regulation_classify/INPUT" / PROMPT_MD.name
    if old_prompt.read_bytes() != PROMPT_MD.read_bytes():
        raise ValueError("Prompt differs from original")
    with ZipFile(INPUT / "materials.zip") as z:
        for b in bills:
            i = b["bill_id"]
            summaries[i] = z.read(i+"_summary.txt").decode().strip()
            texts[i] = z.read(i+"_full_text.txt").decode().strip()
            if not (texts[i] and summaries[i] and b["official_title"].strip()):
                raise ValueError("Missing materials: "+i)
    return bills


def get_summary(bill_id):
    return summaries[bill_id]


def get_full_text(bill_id):
    text = texts[bill_id]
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

out_fields = (
    ["bill_id", "congress", "introduced_at", "official_title", "short_title"] +
    [f"{f}_4o" for f in EXPECTED_FIELDS] +
    [f"{f}_opus" for f in EXPECTED_FIELDS]
)


def price(model, inputs, outputs):
    a, b = RATES[model]
    return (a*inputs + b*outputs)/1_000_000


def estimate(bills):
    import tiktoken
    cache = HERE.parent / "step3_llm_classify/INPUT/tokenizer"
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(cache if cache.exists() else INPUT / "tokenizer"))
    enc = tiktoken.get_encoding("o200k_base")
    n = len(bills)
    overhead = len(enc.encode_ordinary(SYSTEM_PROMPT)) + 11
    gpt = sum(overhead + len(enc.encode_ordinary(build_user_message(b))) for b in bills)
    # Ratios and average completions from the original 2026-10-01 run.
    opus = round(gpt * 6521385 / 5725898)
    lines = [f"Bills: {n}. Full texts shortened at 60,000 characters: {sum(len(t)>MAX_FULL_TEXT for t in texts.values())}",
             f"Estimated input tokens: GPT-4o {gpt:,}, Opus 4.6 {opus:,} (historical ratio)",
             "USD per million input/output tokens: GPT 2.50/10, Opus 5/25.",
             "One pass, no discounts, retries or taxes. Opus token counts are approximate."]
    for label, a, b in [("Historical output average", round(n*215509/1132), round(n*402979/1132)),
                        ("Both outputs at 1,000 tokens", n*1000, n*1000)]:
        x, y = price("4o", gpt, a), price("opus", opus, b)
        lines.append(f"{label} ({a:,} and {b:,} output tokens): GPT ${x:.2f}, Opus ${y:.2f}, total ${x+y:.2f}")
    print(*lines, sep="\n")
    (HERE / "cost_estimate.txt").write_text("\n".join(lines)+"\n", encoding="utf-8")


def request(model, user_msg, gpt_client, claude_client):
    if model == "4o":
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
        return resp.choices[0].message.content, resp.usage.prompt_tokens, resp.usage.completion_tokens
    resp = claude_client.messages.create(
        model=OPUS_MODEL,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
        temperature=0.0,
        max_tokens=1000,
    )
    return resp.content[0].text, resp.usage.input_tokens, resp.usage.output_tokens


def review(results, REVIEW_XLS):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    disagree = [r for r in results if r["net_effect_4o"] != r["net_effect_opus"]
                and "API error" not in (r["net_effect_4o"], r["net_effect_opus"])]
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


def run(bills, workers=1):
    import anthropic
    from openai import OpenAI
    gpt = OpenAI(api_key=os.getenv("OPENAI_API_KEY") or load_openai_key(KEY_FILE))
    opus = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY") or load_anthropic_key(KEY_FILE))
    OUT.mkdir(exist_ok=True)
    # Commit each successful provider response immediately. The request hash
    # prevents reuse across different materials, prompts or model versions.
    db = sqlite3.connect(OUT / "checkpoint.sqlite")
    db.execute("CREATE TABLE IF NOT EXISTS answers (id TEXT, model TEXT, digest TEXT, raw TEXT, inputs INT, outputs INT, PRIMARY KEY(id,model))")
    models = [("4o", GPT_MODEL), ("opus", OPUS_MODEL)]
    pending = []
    results = {row["bill_id"]: {k:row[k] for k in out_fields[:5]} for row in bills}
    totals = {"4o": 0., "opus": 0.}

    def record(i, model, parsed, a, b):
        totals[model] += price(model, a, b)
        results[i].update({f"{k}_{model}":v for k,v in parsed.items()})

    for row in bills:
        i = row["bill_id"]
        user = build_user_message(row)
        for model, name in models:
            digest = hashlib.sha256(json.dumps([name,SYSTEM_PROMPT,user]).encode()).hexdigest()
            saved = db.execute("SELECT digest,raw,inputs,outputs FROM answers WHERE id=? AND model=?", (i,model)).fetchone()
            if saved:
                old, raw, a, b = saved
                if old != digest:
                    raise ValueError("Inputs changed for "+i+". Archive prior OUTPUT before a fresh run.")
                record(i,model,parse_response(raw, name),a,b)
            else:
                pending.append((i,model,user,digest))

    def classify(i, model, user, digest):
        for attempt in range(1,4):
            try:
                raw, a, b = request(model, user, gpt, opus)
                parsed = parse_response(raw, model)
                if "API error" in parsed.values():
                    raise ValueError("Missing fields for "+i)
                return raw, a, b, parsed
            except Exception as e:
                if attempt == 3 or getattr(e,"status_code",None) in (400,401,403,404):
                    raise
                time.sleep(2**attempt)

    # A single writer saves completed calls, even if a concurrent request fails.
    jobs = {}
    failure = None
    sent = 0
    completed = len(bills)*2 - len(pending)
    print("Cached:", completed, "Remaining:", len(pending), flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while jobs or (not failure and sent < len(pending)):
            limit = min(workers, 2 if completed < 2 else workers)
            while not failure and len(jobs) < limit and sent < len(pending):
                task = pending[sent]
                jobs[pool.submit(classify, *task)] = task
                sent += 1
            for job in wait(jobs, return_when=FIRST_COMPLETED).done:
                i, model, _, digest = jobs.pop(job)
                try:
                    raw, a, b, parsed = job.result()
                except Exception as e:
                    failure = e
                    print("Failed:", i, model, type(e).__name__, getattr(e,"status_code",None),flush=True)
                    continue
                with db:
                    db.execute("INSERT INTO answers VALUES (?,?,?,?,?,?)",(i,model,digest,raw,a,b))
                record(i,model,parsed,a,b)
                completed += 1
                if completed <= 2 or completed % 25 == 0 or completed == 2*len(bills):
                    print(completed, "responses, estimated USD",round(sum(totals.values()),2),flush=True)
    results = list(results.values())
    db.close()
    if failure:
        raise failure
    with (OUT/"regulation_direction_full_4o_opus.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f,fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(results)
    (OUT/"api_cost_full_4o_opus.txt").write_text(
        f"Estimated USD for saved responses only: {totals}, total {sum(totals.values()):.2f}", encoding="utf-8")
    review(results, OUT/"regulation_direction_full_manual_review.xlsx")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="Submit paid requests or resume from checkpoint")
    parser.add_argument("--workers", type=int, choices=range(1,25), default=1)
    args = parser.parse_args()
    if args.run:
        run(load(), args.workers)
    else:
        estimate(load())
