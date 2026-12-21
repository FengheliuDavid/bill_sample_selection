#!/usr/bin/env python3

# Reclassify "environmental violation" catch-all records in VT into specific
# sub-categories using Gemma 27B. Designed for SLURM array jobs.

import os
import re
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
INPUT_CSV      = SCRIPT_DIR / "VT_environmental_violation_with_desc.csv"
OUTPUT_DIR     = SCRIPT_DIR / "reclassify_env_outputs"
MODEL_PATH     = "/gpfs/home/fl488/process_RL_sasb/models/gemma-3-27b-it-q4_0.gguf"
CHECKPOINT_DIR = OUTPUT_DIR / "checkpoints"
CHECKPOINT_N   = 50

OUTPUT_DIR.mkdir(exist_ok=True)
CHECKPOINT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Valid output labels
# ---------------------------------------------------------------------------
VALID_LABELS = {
    "air pollution violation",
    "asbestos violation",
    "fuel economy (CAFE) violation",
    "water pollution violation",
    "drinking water violation",
    "MTBE violation",
    "PCB violation",
    "PFAS violation",
    "oil spill",
    "animal feeding operation violation",
    "hazardous waste violation",
    "radioactive waste violation",
    "underground storage tank violation",
    "pipeline safety violation",
    "oil or gas drilling violation",
    "mining environmental violation",
    "pesticide violation",
    "solid waste violation",
    "lead violation",
    "energy conservation violation",
    "environmental violation",  # fallback if no specific category fits
}

# ---------------------------------------------------------------------------
# Prompt template
# ---------------------------------------------------------------------------
with open(SCRIPT_DIR / "llm_reclassify_env_violation_prompt.md") as f:
    PROMPT_TEMPLATE = f.read()

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
df = pd.read_csv(INPUT_CSV, dtype=str)
df["agency"]      = df["agency"].fillna("")
df["description"] = df["description"].fillna("")
df = df.reset_index(drop=True)
print(f"Total records to reclassify: {len(df)}", flush=True)

# ---------------------------------------------------------------------------
# Chunk for this task
# ---------------------------------------------------------------------------
total_rows = len(df)
chunk_size = math.ceil(total_rows / task_count)
start = (task_id - 1) * chunk_size
end   = min(start + chunk_size, total_rows)
df_chunk = df.iloc[start:end].copy()
print(f"Task {task_id}: rows {start}–{end-1} ({len(df_chunk)} records)", flush=True)

# ---------------------------------------------------------------------------
# Load checkpoint if it exists
# ---------------------------------------------------------------------------
checkpoint_path = CHECKPOINT_DIR / f"checkpoint_task{task_id:03d}.csv"
done_ids = set()
records  = []

if checkpoint_path.exists():
    ckpt_df  = pd.read_csv(checkpoint_path, dtype=str)
    records  = ckpt_df.to_dict("records")
    done_ids = set(ckpt_df["unique_id"].tolist())
    print(f"Task {task_id}: resumed — {len(done_ids)} records already done", flush=True)

# ---------------------------------------------------------------------------
# Load model
# ---------------------------------------------------------------------------
llm = Llama(
    model_path=MODEL_PATH,
    chat_format="gemma",
    n_gpu_layers=-1,
    n_ctx=4096,
    verbose=True,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def build_prompt(row: pd.Series) -> str:
    record_text = f"Agency: {row['agency']}\nDescription: {row['description']}"
    return PROMPT_TEMPLATE + f"\n\n## Record to Classify\n\n```\n{record_text}\n```"


def parse_response(response: str) -> str | None:
    cleaned = response.strip().strip("`").strip().lower()
    # Try exact match first
    for label in VALID_LABELS:
        if label in cleaned:
            return label
    return None


# ---------------------------------------------------------------------------
# Main inference loop
# ---------------------------------------------------------------------------
rows_since_checkpoint = 0

for _, row in df_chunk.iterrows():
    uid = row["unique_id"]
    if uid in done_ids:
        continue

    prompt   = build_prompt(row)
    messages = [
        {
            "role": "system",
            "content": (
                "You are an environmental enforcement analyst. "
                "Respond with only the category label — no explanation, no punctuation, no extra text."
            ),
        },
        {"role": "user", "content": prompt},
    ]

    result = None
    for attempt in range(1, 4):
        try:
            response = llm.create_chat_completion(
                messages=messages,
                max_tokens=32,
                temperature=0.1,
                seed=42,
            )
            decoded = response["choices"][0]["message"]["content"]
            result  = parse_response(decoded)
            if result is not None:
                break
            print(f"[Retry {attempt}] Unrecognized label for {uid}: {decoded!r}", flush=True)
        except Exception as e:
            print(f"[Retry {attempt}] Inference error for {uid}: {e}", flush=True)

    if result is None:
        print(f"[ERROR] Max retries for {uid}. Retaining original label.", flush=True)
        result = "environmental violation"

    print(f"Reclassified {uid}: {result}", flush=True)
    records.append({"unique_id": uid, "reclassified_category": result})

    rows_since_checkpoint += 1
    if rows_since_checkpoint >= CHECKPOINT_N:
        pd.DataFrame(records).to_csv(checkpoint_path, index=False)
        print(f"[Checkpoint] Task {task_id}: saved {len(records)} records", flush=True)
        rows_since_checkpoint = 0

# ---------------------------------------------------------------------------
# Save final output and remove checkpoint
# ---------------------------------------------------------------------------
out_df   = pd.DataFrame(records)
out_path = OUTPUT_DIR / f"reclassify_env_output_task{task_id:03d}.csv"
out_df.to_csv(out_path, index=False)
print(f"Task {task_id}: written {len(out_df)} rows to {out_path}", flush=True)

if checkpoint_path.exists():
    checkpoint_path.unlink()
    print(f"Task {task_id}: checkpoint removed.", flush=True)
