"""Incremental Step 3. Defaults to a local estimate. Only --run sends bills to providers."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'OUTPUT'
REVIEW = ROOT / 'manual_review/manual_review_incremental_4o_opus.xlsx'
INPUT = ROOT.parent / 'step1_pull_bills/OUTPUT/incremental_qwen_input.zip'
QWEN = ROOT.parent / 'step2_HPC/OUTPUT/llm_bill_VT27_merged_incremental_2019_qwen.csv'
PROMPT_MD = ROOT.parents[1] / 'step2_HPC/8_llm_categorize_VT27_bills_prompt_08_10.md'
KEY_FILE = Path(r'D:\Dropbox\fengheliu\tools\keys.txt')
MODELS = {'4o': 'gpt-4o', 'opus': 'claude-opus-4-6'}
# Standard USD per million tokens, December 2026. Ignore discounts in estimates.
RATES = {'4o': (2.50, 10), 'opus': (5, 25)}
csv.field_size_limit(10_000_000)


def build_system_prompt(md_path: Path) -> str:
    text = md_path.read_text(encoding="utf-8")
    before = text.split("## Bill Information")[0].rstrip()
    output = "## Output" + text.split("## Output")[1].rstrip()
    return before + "\n\n" + output


def build_user_message(row: dict, summary: str) -> str:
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


def index(stream):
    result = {}
    for row in csv.DictReader(stream):
        i = row['bill_id']
        if not i or i in result:
            raise ValueError(f'Invalid or duplicate ID {i}')
        result[i] = row
    return result


def load():
    system = build_system_prompt(PROMPT_MD)
    with QWEN.open(encoding='utf-8-sig', newline='') as f:
        qwen = index(f)
    bills = {}
    with ZipFile(INPUT) as z:
        with io.TextIOWrapper(z.open('llm_input_metadata_no_prefilter.csv'), encoding='utf-8-sig', newline='') as f:
            meta = index(f)
        if len(meta) != 9741 or meta.keys() != qwen.keys():
            raise ValueError('HPC results and Step 1 IDs do not match')
        for i, q in qwen.items():
            label = q['category_ids'].strip()
            if label in ('', '0', '0.0'):
                continue
            if label not in ('1', '1.0'):
                raise ValueError(f'Check Qwen result for {i}')
            summary = z.read(f'llm_input_texts_no_prefilter/{i}_summary.txt').decode('utf-8').strip()
            if not summary or not meta[i]['official_title'].strip():
                raise ValueError(f'Missing Step 1 input for {i}')
            bills[i] = (meta[i], q, summary, build_user_message(meta[i], summary))
    if len(bills) != 241:
        raise ValueError(f'Expected 241 candidates, got {len(bills)}')
    return system, bills


def price(k, inputs, outputs):
    a, b = RATES[k]
    return (a * inputs + b * outputs) / 1_000_000


def estimate(system, bills):
    import tiktoken
    os.environ.setdefault('TIKTOKEN_CACHE_DIR', str(ROOT / 'INPUT/tokenizer'))
    enc = tiktoken.get_encoding('o200k_base')
    n = len(bills)
    tokens = n * (len(enc.encode_ordinary(system)) + 11)
    tokens += sum(len(enc.encode_ordinary(b[3])) for b in bills.values())
    print(n, 'candidates', Counter(b[1]['bill_category'] for b in bills.values()))
    print('Estimated GPT input tokens:', tokens, 'Opus proxy: GPT + 15%')
    for length in (80, 120, 200, 400):
        gpt = price('4o', tokens, n * length)
        opus = price('opus', tokens * 1.15, n * length)
        print(f'{length} output tokens/call: GPT ${gpt:.2f}, Opus ${opus:.2f}, total ${gpt+opus:.2f}')
    print('One pass, no cache discounts or retries. No model requests made.')


def parse(text):
    # Opus sometimes precedes the final fenced answer with explanatory prose.
    # A self-correction can contain two answers. Require the last object to
    # reach the end of the response, apart from an optional closing fence.
    answer = text.strip().removesuffix('```').strip()
    start = answer.rfind('{')
    data = json.loads(answer[start:])
    cats, kind, topic, reason = (data[k] for k in ('categories','bill_type','bill_category','reason'))
    if cats not in ([], [1]) or not isinstance(reason, str) or not reason.strip():
        raise ValueError('Invalid category or rationale')
    if cats:
        if kind not in ('enforcement','tax_credit_introduction','tax_credit_removal') or topic not in ('wage_hour','healthcare','pension'):
            raise ValueError('Unknown type or topic')
    elif kind or topic:
        raise ValueError('Unexpected type or topic for excluded bill')
    return ('1' if cats else '', kind, topic, reason)


def clients():
    from openai import OpenAI
    from anthropic import Anthropic
    keys = KEY_FILE.read_text(encoding='utf-8').splitlines() if KEY_FILE.exists() else []
    def key(env, anthropic):
        if os.environ.get(env):
            return os.environ[env]
        for line in keys:
            value = line.split(':', 1)[-1].strip()
            if value.startswith('sk-') and value.startswith('sk-ant-') == anthropic:
                return value
        raise RuntimeError(f'Set {env}')
    return {'4o': OpenAI(api_key=key('OPENAI_API_KEY', False), max_retries=0, timeout=120),
            'opus': Anthropic(api_key=key('ANTHROPIC_API_KEY', True), max_retries=0, timeout=120)}


def request(client, k, system, user, limit):
    args = dict(model=MODELS[k], temperature=0.0, max_tokens=limit)
    message = {'role':'user', 'content':user}
    if k == '4o':
        resp = client.chat.completions.create(**args, response_format={'type':'json_object'},
            messages=[{'role':'system','content':system}, message])
        return resp.choices[0].message.content or '', resp.usage.prompt_tokens, resp.usage.completion_tokens
    resp = client.messages.create(**args, system=system, messages=[message])
    text = ''.join(b.text for b in resp.content if b.type == 'text')
    return text, resp.usage.input_tokens, resp.usage.output_tokens


def review(disagree_rows, bills, REVIEW_XLS):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    def get_summary(i):
        return ' '.join(bills[i][2].split()[:150])
    def is_flagged(value):
        return value == '1'

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Manual Review"

    header_font        = Font(bold=True, color="FFFFFF")
    header_fill_4o     = PatternFill("solid", fgColor="1F4E79")   # dark blue   = GPT-4o
    header_fill_opus   = PatternFill("solid", fgColor="3B1A6B")   # dark purple = Opus
    header_fill_meta   = PatternFill("solid", fgColor="404040")   # dark grey   = metadata
    header_fill_manual = PatternFill("solid", fgColor="7B2C2C")   # dark red    = manual columns

    fill_4o_yes   = PatternFill("solid", fgColor="BDD7EE")   # light blue
    fill_opus_yes = PatternFill("solid", fgColor="D9C9F0")   # light purple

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

    fill_map = {
        "meta":   header_fill_meta,
        "4o":     header_fill_4o,
        "opus":   header_fill_opus,
        "manual": header_fill_manual,
    }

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
def classify(db, providers, i, k, system, user):
    fingerprint = hashlib.sha256(json.dumps([MODELS[k], system, user]).encode()).hexdigest()
    prior = db.execute('SELECT rowid, response, valid FROM attempts WHERE bill=? AND model=? AND fingerprint=?',
                       (i, k, fingerprint)).fetchall()
    for rowid, text, valid in prior:
        if valid:
            return parse(text)
    for rowid, text, _ in prior:
        try:
            recovered = parse(text)
        except (ValueError, KeyError, TypeError):
            continue
        with db:
            db.execute('UPDATE attempts SET valid=1 WHERE rowid=?', (rowid,))
        return recovered
    # Match the full run's 400-token cap, then the Opus recovery script on a parse failure.
    limit = 1500 if k == 'opus' and prior else 400
    for attempt in range(2):
        text, inp, out = request(providers[k], k, system, user, limit)
        try:
            result = parse(text)
        except (ValueError, KeyError, TypeError):
            result = None
        with db:
            db.execute('INSERT INTO attempts VALUES (?,?,?,?,?,?,?)',
                       (i, k, fingerprint, text, inp, out, int(result is not None)))
        if result is not None:
            return result
        if k == 'opus':
            limit = 1500
    raise RuntimeError(f'{i}: invalid {k} responses. Inspect attempts before resuming.')


def run(system, bills):
    OUT.mkdir(exist_ok=True)
    REVIEW.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(OUT / 'checkpoint.sqlite')
    db.execute('CREATE TABLE IF NOT EXISTS attempts (bill TEXT, model TEXT, fingerprint TEXT, '
               'response TEXT, input_tokens INTEGER, output_tokens INTEGER, valid INTEGER)')
    rows = []
    try:
        providers = clients()
        for i, (meta, q, summary, user) in bills.items():
            row = {f:meta[f] for f in ('bill_id','official_title','short_title','policy_area','subjects')}
            keys = ('category','bill_type','bill_category','reason')
            for field in keys:
                row[field+'_qwen'] = q['category_ids' if field=='category' else field]
            for k in MODELS:
                values = classify(db, providers, i, k, system, user)
                row.update({f+'_'+k:v for f,v in zip(keys, values)})
            row.update({f:meta[f] for f in ('introduced_at','congress_term','summary_source')})
            rows.append(row)
            if len(rows) % 20 == 0:
                print(len(rows), 'complete', flush=True)
    finally:
        usage = {}
        for k, n, inp, out in db.execute('SELECT model,count(*),sum(input_tokens),sum(output_tokens) '
                                          'FROM attempts GROUP BY model'):
            usage[MODELS[k]] = dict(responses=n, input_tokens=inp, output_tokens=out,
                                    estimated_usd=price(k, inp, out))
        db.close()
        usage['total_usd_before_discounts'] = sum(v['estimated_usd'] for v in usage.values())
        (OUT/'usage.json').write_text(json.dumps(usage, indent=2), encoding='utf-8')
    with (OUT/'compare_incremental_4o_opus.csv').open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    disagreements = [r for r in rows if r['category_4o'] != r['category_opus']]
    if REVIEW.exists():
        print('Preserving existing manual review workbook:', REVIEW)
    else:
        review(disagreements, bills, REVIEW)
    print(len(rows), 'complete;', len(disagreements), 'relevance disagreements')
    print(usage)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Submit paid requests and resume from checkpoint')
    args = parser.parse_args()
    (run if args.run else estimate)(*load())
