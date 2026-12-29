# Step 0 — Audit bill coverage through 2019

**Step 4 model coding is complete.** Alexa and Aneesh have 120 direction
disagreements to reconcile in the [manual review workbook](step4_llm_regulation_classify/OUTPUT/regulation_direction_full_manual_review.xlsx).
One additional bill, `hr460-113`, needs a separate relevance check.

## Why we updated the sample

Alexa asked us to revisit the bill sample because the original data pull left large
gaps near the end of the study period, especially in 2018 and 2019.

The original pull missed bills in two ways. First, our archived database
contained 102,593 measures introduced since 2000, but only 94,365 had a
Congressional Research Service (CRS) summary. The original screening required
a summary, so 8,228 measures dropped out before classification. Second, the
latest introduction date in the archive was September 27, 2019. Measures
introduced later that year were absent entirely.

We wanted to cover introductions through December 31, 2019 while preserving
the team's original coding and manual review. We screened only bills absent from the original sample and
kept the original decisions for the 337 bills whose summaries had changed.

## How we recovered missing summaries

We compared a fresh ProPublica download with the
archived database and original sample on December 20, 2026. ProPublica's 116th Congress file was last updated in December 2020,
so even the fresh download lacked summaries for 1,281 bills introduced in
2019. We used Congress.gov to fill gaps across all years because both sources
distribute CRS summaries. Where multiple versions existed, we preferred the
introduced version for the supplement.

## Summary coverage by introduction year

| Year | Original sample | Added via ProPublica | Added via Congress.gov | Updated sample |
|---|---:|---:|---:|---:|
| 2000–2016 | 83,818 | 10 | 46 | 83,874 |
| 2017 | 6,365 | 797 | 0 | 7,162 |
| 2018 | 1,703 | 2,541 | 6 | 4,250 |
| 2019 | 2,479 | 5,060 | 1,281 | 8,820 |
| **Total** | **94,365** | **8,408** | **1,333** | **104,106** |

The updated sample counts bills with summaries, before any relevance screen.
All 8,820 bills introduced in 2019 now have summaries. The only ten gaps
among the 104,116 records are reserved bill numbers.

In [step0_audit/](step0_audit/), `audit.py`, `fetch_congress.py` and `supplement.py` produce the audit. See `OUTPUT/combined/annual_coverage_audit.xlsx` for yearly counts and `OUTPUT/combined/incremental_bill_ids.csv` for the 9,741 additional bills and their summaries.

# Step 1 — Prepare incremental inputs

We paired ProPublica titles and the selected
summaries with policy areas and legislative subjects from Congress.gov.
The metadata records each summary's source in `summary_source`. All 9,741
bills had official titles and summaries. We kept bills with missing policy
areas or subjects and left those fields blank.

In [step1_pull_bills/](step1_pull_bills/), `fetch_subjects.py` and `prepare_inputs.py` build `OUTPUT/incremental_qwen_input.zip`. Keep the ZIP compressed in Dropbox and extract it on the cluster.

# Step 2 — Screen for relevance with Qwen

Qwen3.6-27B ran on the university HPC
cluster using the [original prompt](../step2_HPC/8_llm_categorize_VT27_bills_prompt_08_10.md).
It used the titles, policy area, subjects and first 4,000 summary characters
to identify bills related to wages, hours or benefits.

| Summary source | Screened | Screened out | Wage and hour | Healthcare | Pension | Sent to Step 3 |
|---|---:|---:|---:|---:|---:|---:|
| ProPublica | 8,408 | 8,204 | 121 | 52 | 31 | 204 |
| Congress.gov | 1,333 | 1,296 | 13 | 20 | 4 | 37 |
| **Total** | **9,741** | **9,500** | **134** | **72** | **35** | **241** |

The three topic columns are Qwen's preliminary labels. **All 241 candidates**
advance to Step 3, including those labeled healthcare or pension.

[step2_HPC/](step2_HPC/) contains the [classifier](step2_HPC/8_llm_categorize_VT27_bills_incremental_qwen.py) and [Slurm script](step2_HPC/run_llm_categorize_VT27_bills_incremental_qwen.sh). The merged results are in `OUTPUT/llm_bill_VT27_merged_incremental_2019_qwen.csv`.

# Step 3 — Decide which bills belong in the sample

Run these commands from `step3_llm_classify/`. To reproduce the completed
sample from the saved comparison CSV and final review workbook, start at
**3** if `consistency_check/1_links.csv` is already present. Otherwise
rebuild the links first using the review command below.

| Order | Command | Result |
|---|---|---|
| 1 | `python 1_compare_incremental.py` | Local estimate only. Add `--run` to submit paid requests for missing classifications and produce the comparison CSV and review workbook. |
| 2 | `python 2_add_introduction_dates.py` | Dated workbook for manual review |
| Review | `Rscript consistency_check/1_link_incremental_to_main.R` | After reviewers record the 54 decisions in the final workbook, check related bills and resolve exceptions before compiling. |
| 3 | `python 3_compile_relevance.py` | Apply the final decisions and retain 191 bills |
| 4 | `Rscript 4_assign_topic_incremental.R` | Rebuild topics and check linked bills |

The [consistency check](step3_llm_classify/consistency_check/1_link_incremental_to_main.R)
uses `data.table`, `Matrix` and `readxl`. Its [findings](step3_llm_classify/consistency_check/1_findings_12.23.26.txt)
explain the three additional decisions in the final workbook.

## Compare model decisions

[1_compare_incremental.py](step3_llm_classify/1_compare_incremental.py) matched the
241 bills flagged by Qwen (`category_ids = 1`) to Step 1 inputs by `bill_id`.
GPT-4o and Claude Opus 4.6 independently assessed relevance using the original
prompt, titles, policy areas, subjects and full CRS summaries.

| GPT-4o | Opus | Bills |
|---|---|---:|
| Relevant | Relevant | 165 |
| Relevant | Irrelevant | 8 |
| Irrelevant | Relevant | 46 |
| Irrelevant | Irrelevant | 22 |
| **Total** | | **241** |

The models agreed on 187 bills (77.6%). The initial review workbook included
only the 54 disagreements on relevance.
All classifications are in `step3_llm_classify/OUTPUT/compare_incremental_4o_opus.csv`.

## Prepare the dated review workbook

From `step3_llm_classify/`, run `python 2_add_introduction_dates.py` with
`openpyxl` installed. The [script](step3_llm_classify/2_add_introduction_dates.py)
matches Step 1 introduction dates by bill ID and checks them against the
comparison CSV. It adds `introduced_at` after `bill_id` in a separate copy,
preserving the original workbook. This step makes no API calls.

## Final relevance decisions

Alexa and Aneesh finished the relevance review on December 23, 2026.
They retained 191 of the 241 candidates and excluded 50.

Run [3_compile_relevance.py](step3_llm_classify/3_compile_relevance.py) from
`step3_llm_classify/` to apply the final workbook
`manual_review/manual_review_incremental_4o_opus_with_dates_AS_AR_12.23.26_final.xlsx`.

- On `Manual Review`, `manual_decision` includes 25 bills and excludes 29.
- On `additional 3 bills`, `final_decision` adds `s3126-115` and `hr1557-116`
  and removes `hr1084-116` for consistency with earlier decisions.
- The other 184 agreements stand (164 relevant and 20 irrelevant).

`OUTPUT/incremental_relevance_audit.csv` records all 241 decisions.
`OUTPUT/incremental_relevant_bills.csv` contains the 191 retained bills.

## Topic assignment

Claude read the CRS summaries of the 191 retained bills and applied the
[original topic definitions](../step3_llm_classify/OUTPUT/4_scoped_in_bills/4_compile_scoped_in_bills.R).
All three groups remain in the sample.

| Topic | Bills |
|---|---:|
| `none-related` (other labor issues) | 124 |
| `healthcare-related` | 39 |
| `pension-related` | 28 |
| **Total** | **191** |

From `step3_llm_classify/`, run `Rscript 4_assign_topic_incremental.R` with
`data.table` installed. The [script](step3_llm_classify/4_assign_topic_incremental.R)
rebuilds the saved decisions without calling an API. It uses the relevance
CSV, Step 0 summaries, `consistency_check/1_links.csv` and the original
`4_all_bills_scope_status.csv`.

- `OUTPUT/incremental_relevant_bills_with_topic.csv` adds the topic, its
  source and a bill-specific explanation to each retained bill.
- `OUTPUT/topic_consistency_flags.csv` records two model disagreements and
  two judgment calls. None changed the relevance decisions.

Of 94 bills linked to original bills with topics, 59 had a link to an
originally scoped-in bill. Two CARE Act links shared a short title across
different subjects. All other historical comparisons and all 144 links
within the update agreed. See the [decision notes](step3_llm_classify/topic_assignment_notes.txt)
and [reconstructed instructions](step3_llm_classify/topic_assignment_prompt.md).

# Step 4 — Classify whether bills tighten or loosen regulation

We combined the 191 bills retained in Step 3 with 971 previously excluded
healthcare and pension bills. None overlap the 1,132 bills already classified
in the original run.

| Source | Bills | Models agreed | Manual review |
|---|---:|---:|---:|
| Restored healthcare and pension bills | 971 | 869 | 102 |
| Newly identified bills through 2019 | 191 | 173 | 18 |
| **Total** | **1,162** | **1,042** | **120** |

## Prepare the inputs and classify each bill

1. [`1_select_bills.py`](step4_llm_regulation_classify/1_select_bills.py) restored
   608 healthcare and 363 pension bills. Of these, 263 passed relevance
   review but failed the topic screen. For the other 708, the team inferred
   the reason for exclusion from the review memo's topic labels. The
   [bill list](step4_llm_regulation_classify/INPUT/bills.csv) distinguishes these groups.
2. [`2_prepare_texts.py`](step4_llm_regulation_classify/2_prepare_texts.py) recovered
   1,123 full texts locally and downloaded 39 from GovInfo. The
   [coverage report](step4_llm_regulation_classify/INPUT/coverage.csv) records
   text versions and flags two summaries that only reference another bill.
3. [`3_classify_direction.py`](step4_llm_regulation_classify/3_classify_direction.py)
   used GPT-4o and Claude Opus 4.6 independently with the
   [original prompt](step4_llm_regulation_classify/INPUT/tighten_loosen_prompt_9.29.26.md),
   official title, CRS summary and up to 60,000 characters of legislative text.
   The [Step 4 README](step4_llm_regulation_classify/README.md) covers
   reproduction, text exceptions and the estimated $72.96 run cost.

## Results and manual review

The [full results CSV](step4_llm_regulation_classify/OUTPUT/regulation_direction_full_4o_opus.csv)
contains both models' decisions and explanations. They agreed on 825 bills
that tighten regulation, 209 that loosen it and seven with ambiguous effects.
Both questioned the relevance of `hr460-113` (Patients' Access to Treatments
Act of 2013). Because both coded it `-9`, review it separately in the CSV.

For the 120 disagreements, record the reconciled direction in
`manual_decision` in the [review workbook](step4_llm_regulation_classify/OUTPUT/regulation_direction_full_manual_review.xlsx),
following the original sample procedure. These decisions are still pending.
