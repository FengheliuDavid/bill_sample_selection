# Deprecated — Reclassify VT Environmental Violations (Local Model)

This folder contains a local-model pipeline for reclassifying Violation Tracker environmental violations (Air, Water, Earth, Lead) into finer subcategories using the Gemma 3 27B quantized model (`gemma-3-27b-it-q4_0.gguf`) on Yale HPC A100 nodes.

## Why deprecated

Replaced by a Claude Sonnet API-based approach. The local model approach was abandoned for this task because the Claude API offers better instruction-following for the nuanced reclassification logic required, and using the Batch API keeps costs manageable (~50% discount). Running this on the HPC cluster also requires scheduling A100 GPU jobs, which adds latency and operational overhead for a task that doesn't need the full 94k-bill scale.

## Contents

- `llm_reclassify_env_violation_prompt.md` — prompt for subcategorizing environmental violations
- `llm_reclassify_env_violation.py` — inference script (llama_cpp, SLURM array job)
- `run_llm_reclassify_env_violation.sh` — SLURM job script
- `VT_environmental_violation_with_desc.csv` — input VT environmental enforcement data
- `reclassify_env_outputs/` — partial outputs from tasks 1–10 (job was cancelled before completion)
