# Project: Identify Congressional Bills Related to Wage, Hour & Benefits (Violation Tracker Cat 1)

**Goal:** Classify ~94,365 U.S. Congressional bills using Qwen3.6-27B to identify those related to Violation Tracker Category 1 (Wage, Hour & Benefits) — covering private employer obligations on wages, overtime, pensions, group health benefits, and leave.

---

## Files

**`8_llm_categorize_VT27_bills_full_qwen.py`** — Main classification script; runs Qwen on the full 94k-bill dataset.

**`8_llm_categorize_VT27_bills_sample_qwen.py`** — Same script adapted for smaller sample runs (configure input path as needed).

**`8_llm_categorize_VT27_bills_prompt_08_10.md`** — Current prompt (v08_10) defining Cat 1 classification rules.

**`run_llm_categorize_VT27_bills_full_qwen.sh`** — SLURM job script to submit the full-dataset classification job.

**`run_llm_categorize_VT27_bills_sample_qwen.sh`** — SLURM job script for sample runs.

---

## Folders

**`INPUT/`** — Metadata CSV and individual bill text summaries for the full 94k dataset, 1000-bill sample, 5000-bill sample, and 5000-bill post-2010 sample.

**`OUTPUT/`** — Final merged classification CSVs produced by the LLM runs, plus manual review spreadsheets.

**`llm_bill_VT27_category_outputs_full_08_10_qwen/`** — Raw per-task output files from the current full-dataset run (pre-merge).

**`utils/`** — Helper scripts (e.g., sampling bills from the full dataset).

**`_deprecated/`** — Archived folders from earlier approaches no longer in use:
- `CLASSIFY_BILLS_INTO_22_CAT` — early attempt classifying bills into 22 categories before the 27-category scheme.
- `Deprecated_Prompts` — all prompt versions prior to 08_10.
- `Deprecated_Results` — intermediate result files and comparison reports from earlier runs.
- `GEMMA_SETUP` — scripts for the Gemma 4 31B model, used in an earlier accuracy comparison against Qwen.
- `RECLASSIFY_VT_ENV_VIOLATIONS` — one-off effort to reclassify environmental violation subcategories.
- `REGROUP_VT_TO_27_CATEGORIES` — earlier work regrouping raw Violation Tracker categories into 27 consolidated categories.
- `SELECT_FINANCIAL_BILLS` — earlier filtering step to isolate financially relevant bills.
- `TWO_STEP` — abandoned two-step approach (Qwen broad pass → GPT refinement); replaced by the current single-step Qwen run.
