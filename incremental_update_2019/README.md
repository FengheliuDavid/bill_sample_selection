# Incremental bill update through 2019

Include measures introduced from 2000-01-01 through 2019-12-31 (`hr`, `s`,
`hjres`, `sjres`). Match by bill ID including Congress number. Preserve the
archived SQLite databases and original decisions.

The archive ends on 2019-09-27. Of 102,593 measures, 94,365 entered Step 1
and 8,228 lacked summaries.

## Combined audit with Congress.gov

After completing the [ProPublica audit](step0_audit/audit.py) on December 20, 2026, we used Congress.gov to fill gaps in ProPublica's coverage because both sources provide bill summaries written by the Congressional Research Service (CRS).

Use `step0_audit/OUTPUT/combined/` for the updated sample and its parent
folder for the ProPublica-only audit. The 337 revised summaries were set aside.

Congress.gov filled 1,333 of 1,343 gaps. Together with 8,408 ProPublica
additions, this gives **9,741 bills to screen** and summaries for 104,106
of 104,116 measures. The ten remaining IDs are reserved bill numbers from
2003, 2005 and 2007.

| Year introduced | Added from Congress.gov | Remaining gaps |
|---|---:|---:|
| 2012 | 44 | 0 |
| 2013 | 2 | 0 |
| 2018 | 6 | 0 |
| 2019 | 1,281 | 0 |
| All other years | 0 | 10 |

Of the additions, 1,330 use introduced-version summaries. Three 2018
records only had public-law summaries available (`s2961-115`, `s3170-115`,
`s3367-115`). All 8,820 measures introduced in 2019 now have summaries.

| `summary_source` | Bills | Source |
|---|---:|---|
| `propublica_original` | 94,365 | Original Step 1 sample |
| `propublica_updated` | 8,408 | Refreshed ProPublica ZIPs |
| `congress_gov_supplement` | 1,333 | Congress.gov API |
| `missing` | 10 | No usable summary |

### Reproduce the supplement

From `step0_audit/`, use Python 3.12+ with `requests`, `beautifulsoup4` and `openpyxl`.

1. Run `python audit.py` to compare ProPublica records with the archive.
2. Set `DATA_GOV_API_KEY` to a data.gov key. Run `python fetch_congress.py`
   to cache responses in `INPUT/congress/`. Both scripts also read
   `INPUT/congress.zip` directly and skip cached IDs.
3. Run `python supplement.py` offline to verify IDs and rebuild the combined
   tables. It requires all responses and prefers introduced summaries,
   then the earliest available legislative action, breaking ties by latest update.

### Combined outputs

- `annual_coverage_audit.xlsx` compares both audits. The CSV reports yearly
  counts, separating unresolved archived IDs (`still_missing`) from newly
  observed IDs without summaries (`new_missing`).
- `bill_comparison.csv` records each bill?s source and both audit statuses.
- `incremental_bill_ids.csv` contains screening candidates. For Congress.gov,
  `summary_date` records the API update, `action_date` the legislative action,
  and `pp_gap` the original gap type.
- `congress_gov_checks.csv` documents text, versions, stage and retrieval details.
- `missing_summaries.csv` lists unresolved IDs.

## Model inputs and original sources

Checks indicate prompt fields, which may be blank for individual bills.
Steps 2?3 assess relevance and Step 4 assesses regulatory direction.

| Input variable | Qwen (Step 2) | GPT/Opus (Step 3) | GPT/Opus (Step 4) | Original source |
|---|:---:|:---:|:---:|---|
| Official title | ✓ | ✓ | ✓ | ProPublica |
| Short title | ✓ | ✓ | | ProPublica |
| Policy area | ✓ | ✓ | | Congress.gov |
| Legislative subjects | ✓ | ✓ | | Congress.gov |
| CRS summary | ✓ | ✓ | ✓ | ProPublica |
| Full legislative text | | | ✓ | GovInfo |

The original [Qwen script](../step2_HPC/8_llm_categorize_VT27_bills_full_qwen.py)
uses the first 4,000 characters of the Congressional Research Service (CRS)
summary. GPT-4o and Claude Opus 4.6 receive the entire summary during both
[relevance review](../step3_llm_classify/1_compare_full_sample_bills_08_10_4o_opus.py)
and [direction coding](../step4_llm_regulation_classify/LLM_on_full_sample/1_run_full_sample_4o_opus.py).
Direction coding also uses up to 60,000 characters of legislative text.
The original script marks unavailable text explicitly in the prompt.

## Workflow

Steps 0–2 are complete. Step 3 starts with the 241 bills Qwen flagged.

Record each source, retrieval date and file version where available. Keep
downloads and updated results separate from the original files.

### 0. Audit coverage (`step0_audit/`)

The completed audit compared refreshed ProPublica records with `bill.db`
and the original Step 1 sample. Only IDs outside that sample with usable
summaries proceed. These include archived bills with recovered summaries
and newly observed bills, including those introduced after the cutoff.

### 1. Prepare incremental inputs (`step1_pull_bills/`)

Run `python fetch_subjects.py` with `DATA_GOV_API_KEY` set to cache
Congress.gov policy areas and legislative subjects in `INPUT/congress_subjects.db`.
Reruns fetch only missing IDs. Run `python prepare_inputs.py` offline to
join these fields to the audited titles and summaries. Blank fields stay
blank. See `OUTPUT/input_coverage.csv` for counts by year.

Upload `OUTPUT/incremental_qwen_input.zip` to the cluster and extract it
inside the incremental run's `INPUT/` directory. It contains
`llm_input_metadata_no_prefilter.csv` with `summary_source` and
`llm_input_texts_no_prefilter/{bill_id}_summary.txt` for each bill.
Keep the ZIP compressed in Dropbox.

### 2. Qwen screening results (`step2_HPC/`)

Qwen3.6-27B screened all 9,741 bills across eight Slurm tasks. The merged
file `OUTPUT/llm_bill_VT27_merged_incremental_2019_qwen.csv` matches every
Step 1 ID exactly once, with no parse errors. Qwen screened out 9,500 bills.

| Qwen category | Bills flagged |
|---|---:|
| Wage and hour | 134 |
| Healthcare | 72 |
| Pension | 35 |
| **Total for Step 3** | **241** |

Pass all rows with `category_ids = 1` to Step 3. Apply topic exclusions
after the independent relevance review.

For a rerun, place the [original prompt](../step2_HPC/8_llm_categorize_VT27_bills_prompt_08_10.md)
beside the [incremental classifier](step2_HPC/8_llm_categorize_VT27_bills_incremental_qwen.py)
in `INCREMENTAL_update_2019/` on the cluster. The [Slurm script](step2_HPC/run_llm_categorize_VT27_bills_incremental_qwen.sh)
uses that capitalization. Merge the eight task CSVs with one header.

### 3. Reconcile relevance (`step3_llm_classify/`)

Have GPT-4o and Claude Opus 4.6 classify each candidate independently.
Alexa and Aneesh reconcile disagreements and review flagged agreements.
Apply the original healthcare and pension exclusions. Check reintroductions
and equivalent bills against both the original and incremental decisions.
Record the inclusion decision and its basis for each candidate.

### 4. Classify regulatory direction (`step4_llm_regulation_classify/`)

Retrieve full legislative text from GovInfo only for bills retained in
Step 3. Record the text version and any gaps in coverage. Run GPT-4o and
Claude Opus 4.6 independently with the original tightening/loosening prompt.
Alexa and Aneesh reconcile disagreements and resolve any relevance concerns
before finalizing direction.

### 5. Merge reviewed results (`step5_merge_original_and_incremental/`)

Check for duplicate bill IDs within and across samples. Append reviewed
additions, label each bill as original or incremental, and verify annual
counts against the audit. Write the combined sample to a separate file.
