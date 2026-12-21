#!/usr/bin/env python3

# Use Gemma 27B (via llama_cpp) to classify whether each pre-filtered bill
# is relevant to corporate financial conduct regulation.
# Designed for SLURM array jobs; falls back to a single-task run locally.

import os
import re
import json
import math
from pathlib import Path

import pandas as pd
from llama_cpp import Llama

# ---------------------------------------------------------------------------
# SLURM array task info
# ---------------------------------------------------------------------------
task_id    = int(os.environ.get("SLURM_ARRAY_TASK_ID",    "1"))
task_count = int(os.environ.get("SLURM_ARRAY_TASK_COUNT", "1"))
print(f"Running task {task_id} of {task_count}", flush=True)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR     = Path(__file__).resolve().parent
INPUT_CSV      = SCRIPT_DIR / "llm_input_metadata.csv"
TEXT_DIR       = SCRIPT_DIR / "llm_input_texts"
OUTPUT_DIR     = SCRIPT_DIR / "llm_bill_selection_outputs"
MODEL_PATH     = "/gpfs/home/fl488/process_RL_sasb/models/gemma-3-27b-it-q4_0.gguf"
CHECKPOINT_DIR = OUTPUT_DIR / "checkpoints"
CHECKPOINT_N   = 50  # save progress every N bills

OUTPUT_DIR.mkdir(exist_ok=True)
CHECKPOINT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Prompt template
# ---------------------------------------------------------------------------
with open(SCRIPT_DIR / "llm_bill_selection_prompt.md") as f:
    PROMPT_TEMPLATE = f.read()

# ---------------------------------------------------------------------------
# Load data and compute this task's chunk
# ---------------------------------------------------------------------------
df = pd.read_csv(INPUT_CSV)
for col in ["official_title", "short_title", "policy_area", "subjects"]:
    df[col] = df[col].fillna("").astype(str)
df["bill_id"] = df["bill_id"].astype(str)

total_rows = len(df)
chunk_size = math.ceil(total_rows / task_count)
start = (task_id - 1) * chunk_size
end   = min(start + chunk_size, total_rows)
df_chunk = df.iloc[start:end].copy()
print(f"Task {task_id}: rows {start}–{end-1} ({len(df_chunk)} bills)", flush=True)

# ---------------------------------------------------------------------------
# Load checkpoint if it exists
# ---------------------------------------------------------------------------
checkpoint_path = CHECKPOINT_DIR / f"checkpoint_task{task_id:03d}.csv"
done_ids = set()
records  = []

if checkpoint_path.exists():
    ckpt_df  = pd.read_csv(checkpoint_path)
    records  = ckpt_df.to_dict("records")
    done_ids = set(ckpt_df["bill_id"].tolist())
    print(f"Task {task_id}: resumed — {len(done_ids)} bills already done", flush=True)

# ---------------------------------------------------------------------------
# Load model
# ---------------------------------------------------------------------------
llm = Llama(
    model_path=MODEL_PATH,
    chat_format="gemma",
    n_gpu_layers=-1,
    n_ctx=8192,
    verbose=True,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def build_prompt(row: pd.Series) -> str:
    summary = (TEXT_DIR / f"{row['bill_id']}_summary.txt").read_text(encoding="utf-8").strip()[:4000]
    return (
        PROMPT_TEMPLATE
        .replace("{official_title}", row["official_title"])
        .replace("{short_title}",   row["short_title"])
        .replace("{policy_area}",   row["policy_area"])
        .replace("{subjects}",      row["subjects"])
        .replace("{summary_text}",  summary)
    )


def parse_response(response: str):
    cleaned = re.sub(r"```(?:json)?\s*", "", response).strip().rstrip("`").strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            result = json.loads(match.group())
            if "relevant" in result:
                return {
                    "relevant":   bool(result["relevant"]),
                    "confidence": str(result.get("confidence", "")).lower(),
                    "reason":     str(result.get("reason", "")),
                }
        except json.JSONDecodeError:
            pass
    return None


# ---------------------------------------------------------------------------
# Main inference loop
# ---------------------------------------------------------------------------
rows_since_checkpoint = 0

for idx, row in df_chunk.iterrows():
    bill_id = row["bill_id"]
    if bill_id in done_ids:
        continue

    prompt = build_prompt(row)
    messages = [
        {
            "role": "system",
            "content": (
                "You are a legislative analyst who determines whether Congressional bills "
                "relate to corporate financial conduct regulation. Respond only in JSON."
            ),
        },
        {"role": "user", "content": prompt},
    ]

    result = None
    for attempt in range(1, 4):
        try:
            response = llm.create_chat_completion(
                messages=messages,
                max_tokens=256,
                temperature=0.1,
                seed=42,
            )
            decoded = response["choices"][0]["message"]["content"]
            result  = parse_response(decoded)
            if result is not None:
                break
            print(f"[Retry {attempt}] Non-JSON for {bill_id}: {decoded[:200]!r}", flush=True)
        except Exception as e:
            print(f"[Retry {attempt}] Inference error for {bill_id}: {e}", flush=True)

    if result is None:
        print(f"[ERROR] Max retries for {bill_id}. Marking as not relevant.", flush=True)
        result = {"relevant": False, "confidence": "low", "reason": "parse_error"}

    print(f"Classified {bill_id}: relevant={result['relevant']} ({result['confidence']})", flush=True)
    records.append({
        "bill_id":    bill_id,
        "relevant":   result["relevant"],
        "confidence": result["confidence"],
        "reason":     result["reason"],
    })

    rows_since_checkpoint += 1
    if rows_since_checkpoint >= CHECKPOINT_N:
        pd.DataFrame(records).to_csv(checkpoint_path, index=False)
        print(f"[Checkpoint] Task {task_id}: saved {len(records)} records", flush=True)
        rows_since_checkpoint = 0

# ---------------------------------------------------------------------------
# Save final output and remove checkpoint
# ---------------------------------------------------------------------------
out_df   = pd.DataFrame(records)
out_path = OUTPUT_DIR / f"llm_bill_selection_output_task{task_id:03d}.csv"
out_df.to_csv(out_path, index=False)
print(f"Task {task_id}: written {len(out_df)} rows to {out_path}", flush=True)

if checkpoint_path.exists():
    checkpoint_path.unlink()
    print(f"Task {task_id}: checkpoint removed.", flush=True)
