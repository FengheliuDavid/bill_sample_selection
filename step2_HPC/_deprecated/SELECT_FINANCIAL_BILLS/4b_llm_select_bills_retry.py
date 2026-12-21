#!/usr/bin/env python3

# Re-run the 21 bills that failed with parse_error in the original job.
# Reads parse_error rows from the combined CSV, classifies them, and
# writes results to a patch CSV that can be merged into the combined output.

import re
import json
from pathlib import Path

import pandas as pd
from llama_cpp import Llama

SCRIPT_DIR  = Path(__file__).resolve().parent
TEXT_DIR    = SCRIPT_DIR / "llm_input_texts"
COMBINED    = SCRIPT_DIR / "llm_bill_selection_outputs" / "llm_bill_selection_combined.csv"
OUTPUT_PATH = SCRIPT_DIR / "llm_bill_selection_outputs" / "llm_bill_selection_patch.csv"
MODEL_PATH  = "/gpfs/home/fl488/process_RL_sasb/models/gemma-3-27b-it-q4_0.gguf"
META_CSV    = SCRIPT_DIR / "llm_input_metadata.csv"

with open(SCRIPT_DIR / "llm_bill_selection_prompt.md") as f:
    PROMPT_TEMPLATE = f.read()

# ---------------------------------------------------------------------------
# Load only the parse_error rows and join metadata
# ---------------------------------------------------------------------------
combined = pd.read_csv(COMBINED)
failed   = combined[combined["reason"] == "parse_error"][["bill_id"]].copy()
print(f"Found {len(failed)} parse_error bills to retry", flush=True)

meta = pd.read_csv(META_CSV)
for col in ["official_title", "short_title", "policy_area", "subjects"]:
    meta[col] = meta[col].fillna("").astype(str)

df = failed.merge(meta, on="bill_id")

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
# Inference loop
# ---------------------------------------------------------------------------
records = []

for _, row in df.iterrows():
    prompt   = build_prompt(row)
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
            print(f"[Retry {attempt}] Non-JSON for {row['bill_id']}: {decoded[:200]!r}", flush=True)
        except Exception as e:
            print(f"[Retry {attempt}] Inference error for {row['bill_id']}: {e}", flush=True)

    if result is None:
        print(f"[ERROR] Max retries for {row['bill_id']}. Marking as not relevant.", flush=True)
        result = {"relevant": False, "confidence": "low", "reason": "parse_error"}

    print(f"Classified {row['bill_id']}: relevant={result['relevant']} ({result['confidence']})", flush=True)
    records.append({"bill_id": row["bill_id"], **result})

# ---------------------------------------------------------------------------
# Write patch CSV
# ---------------------------------------------------------------------------
patch_df = pd.DataFrame(records)
patch_df.to_csv(OUTPUT_PATH, index=False)
print(f"Patch written to {OUTPUT_PATH} ({len(patch_df)} rows)", flush=True)

# ---------------------------------------------------------------------------
# Apply patch to combined CSV and overwrite
# ---------------------------------------------------------------------------
combined = combined[combined["reason"] != "parse_error"]
combined = pd.concat([combined, patch_df], ignore_index=True)
combined.to_csv(COMBINED, index=False)
print(f"Combined CSV updated: {len(combined)} total rows", flush=True)
print(combined["relevant"].value_counts().to_string(), flush=True)
