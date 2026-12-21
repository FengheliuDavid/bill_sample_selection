#!/usr/bin/env python3

# For the 822 healthcare bills in llm_bill_VT27_compare_full_08_10_4o_opus.csv,
# use Qwen to sub-classify each as "healthcare_womens_health" or "healthcare_general".
# Non-healthcare bills get bill_category_detail copied from bill_category_qwen.
# Output: llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag.csv

import re
import json
from pathlib import Path

import pandas as pd
from llama_cpp import Llama

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR     = Path(__file__).resolve().parent
PROJECT_DIR    = SCRIPT_DIR.parent
INPUT_CSV      = SCRIPT_DIR / "llm_bill_VT27_compare_full_08_10_4o_opus.csv"
OUTPUT_CSV     = SCRIPT_DIR / "llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag.csv"
CHECKPOINT     = SCRIPT_DIR / "checkpoint_womens_flag.csv"
TEXT_DIR       = PROJECT_DIR / "INPUT" / "llm_input_texts_no_prefilter"
MODEL_PATH     = "/gpfs/home/fl488/process_RL_sasb/models/Qwen3.6-27B-Q4_K_M.gguf"
CHECKPOINT_N   = 50

VALID_SUBCATS = {"healthcare_womens_health", "healthcare_general"}

# ---------------------------------------------------------------------------
# Prompt template
# ---------------------------------------------------------------------------
with open(SCRIPT_DIR / "prompt_womens_health.md") as f:
    PROMPT_TEMPLATE = f.read()

# ---------------------------------------------------------------------------
# Load input
# ---------------------------------------------------------------------------
df = pd.read_csv(INPUT_CSV)
for col in ["official_title", "short_title", "policy_area", "subjects"]:
    if col not in df.columns:
        df[col] = ""
    df[col] = df[col].fillna("").astype(str)
df["bill_id"] = df["bill_id"].astype(str)

print(f"Total rows: {len(df)}")
hc_df = df[df["bill_category_qwen"] == "healthcare"]
print(f"Healthcare bills to classify: {len(hc_df)}")

# ---------------------------------------------------------------------------
# Load checkpoint
# ---------------------------------------------------------------------------
done_ids = {}
if CHECKPOINT.exists():
    ckpt = pd.read_csv(CHECKPOINT)
    done_ids = dict(zip(ckpt["bill_id"].astype(str), ckpt["bill_category_detail"].astype(str)))
    print(f"Resumed from checkpoint: {len(done_ids)} bills already done")

# ---------------------------------------------------------------------------
# Load model
# ---------------------------------------------------------------------------
llm = Llama(
    model_path=MODEL_PATH,
    n_gpu_layers=-1,
    n_ctx=8192,
    verbose=True,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
SYSTEM_MSG = (
    "You are a legislative analyst who classifies Congressional bills. "
    "Respond only in JSON."
)

def build_prompt(row: pd.Series) -> str:
    text_file = TEXT_DIR / f"{row['bill_id']}_summary.txt"
    summary = text_file.read_text(encoding="utf-8").strip()[:4000] if text_file.exists() else ""
    return (
        PROMPT_TEMPLATE
        .replace("{official_title}", row["official_title"])
        .replace("{short_title}",   row["short_title"])
        .replace("{policy_area}",   row["policy_area"])
        .replace("{subjects}",      row["subjects"])
        .replace("{summary_text}",  summary)
    )


def build_chatml(user_content: str) -> str:
    return (
        f"<|im_start|>system\n{SYSTEM_MSG}\n<|im_end|>\n"
        f"<|im_start|>user\n{user_content}\n<|im_end|>\n"
        f"<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def parse_response(response: str):
    cleaned = re.sub(r"```(?:json)?\s*", "", response).strip().rstrip("`").strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            result = json.loads(match.group())
            subcat = str(result.get("subcategory", "")).strip().lower()
            reason = str(result.get("reason", "")).strip()
            if subcat in VALID_SUBCATS:
                return {"bill_category_detail": subcat, "detail_reason": reason}
        except json.JSONDecodeError:
            pass
    return None


# ---------------------------------------------------------------------------
# Classify healthcare bills
# ---------------------------------------------------------------------------
rows_since_checkpoint = 0
checkpoint_records = list(done_ids.items())  # (bill_id, subcat) pairs

for _, row in hc_df.iterrows():
    bill_id = row["bill_id"]
    if bill_id in done_ids:
        continue

    full_prompt = build_chatml(build_prompt(row))

    result = None
    for attempt in range(1, 4):
        try:
            response = llm(
                full_prompt,
                max_tokens=256,
                temperature=0.1,
                seed=42,
                stop=["<|im_end|>"],
            )
            decoded = response["choices"][0]["text"]
            result  = parse_response(decoded)
            if result is not None:
                break
            print(f"[Retry {attempt}] Non-JSON for {bill_id}: {decoded[:200]!r}", flush=True)
        except Exception as e:
            print(f"[Retry {attempt}] Inference error for {bill_id}: {e}", flush=True)

    if result is None:
        print(f"[ERROR] Max retries for {bill_id}. Marking as parse_error.", flush=True)
        result = {"bill_category_detail": "parse_error", "detail_reason": ""}

    print(f"Classified {bill_id}: {result['bill_category_detail']}", flush=True)
    done_ids[bill_id] = result["bill_category_detail"]
    checkpoint_records.append((bill_id, result["bill_category_detail"], result["detail_reason"]))

    rows_since_checkpoint += 1
    if rows_since_checkpoint >= CHECKPOINT_N:
        pd.DataFrame(checkpoint_records, columns=["bill_id", "bill_category_detail", "detail_reason"]).to_csv(CHECKPOINT, index=False)
        print(f"[Checkpoint] {len(done_ids)} bills done", flush=True)
        rows_since_checkpoint = 0

# ---------------------------------------------------------------------------
# Build output: add bill_category_detail column to full dataframe
# ---------------------------------------------------------------------------
detail_reason_map = {r[0]: r[2] for r in checkpoint_records if len(r) == 3}

def get_detail(row):
    if row["bill_category_qwen"] != "healthcare":
        return row["bill_category_qwen"]
    return done_ids.get(str(row["bill_id"]), "parse_error")

def get_detail_reason(row):
    if row["bill_category_qwen"] != "healthcare":
        return ""
    return detail_reason_map.get(str(row["bill_id"]), "")

df["bill_category_detail"] = df.apply(get_detail, axis=1)
df["detail_reason"]        = df.apply(get_detail_reason, axis=1)

# Insert bill_category_detail right after bill_category_qwen
cols = df.columns.tolist()
qwen_idx = cols.index("bill_category_qwen")
cols.insert(qwen_idx + 1, cols.pop(cols.index("bill_category_detail")))
cols.insert(qwen_idx + 2, cols.pop(cols.index("detail_reason")))
df = df[cols]

df.to_csv(OUTPUT_CSV, index=False)
print(f"\nDone. Saved to {OUTPUT_CSV}")

# Summary
print(df["bill_category_detail"].value_counts())

if CHECKPOINT.exists():
    CHECKPOINT.unlink()
    print("Checkpoint removed.")
