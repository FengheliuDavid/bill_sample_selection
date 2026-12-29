# Step 4 - Classify regulatory direction

GPT-4o and Opus 4.6 completed all 1,162 bills. The [results CSV](OUTPUT/regulation_direction_full_4o_opus.csv)
contains both classifications. The [manual review workbook](OUTPUT/regulation_direction_full_manual_review.xlsx)
contains the 120 net-effect disagreements (102 restored and 18 incremental).
The models agreed on 825 tightening, 209 loosening, seven ambiguous and one
relevance flag. Both coded `hr460-113` as -9, so review it separately in the CSV.
No manual decisions have been applied.

The [cost report](OUTPUT/api_cost_full_4o_opus.txt) estimates $72.96 for the
2,324 saved responses at standard rates. This run used `--run --workers 12`.
The optional worker count controls concurrency and defaults to one.
Run the commands below from this directory. Generated data stay in Dropbox.

## 1. Select the bills

`python 1_select_bills.py` writes [INPUT/bills.csv](INPUT/bills.csv). The
1,162 distinct IDs do not overlap the original 1,132 Step 4 bills.

| Step 3 source | Healthcare | Pension | Other labor | Total |
|---|---:|---:|---:|---:|
| Original disagreements resolved relevant | 88 | 23 | 0 | 111 |
| Original memo exclusions attributed to topic | 428 | 280 | 0 | 708 |
| Original unflagged agreements | 92 | 60 | 0 | 152 |
| Incremental update through 2019 | 39 | 28 | 124 | 191 |
| Total | 647 | 391 | 124 | 1,162 |

The first three rows restore 971 bills. The 708 memo cases are the team's
retrospective grouping by topic. The recorded decision was `exclude`.
The selection script retains that decision and marks these rows
`memo_exclusion_inferred`. It leaves out 169 disagreement bills explicitly
judged irrelevant. The incremental sample includes every retained topic.

## 2. Prepare summaries and full texts

`python 2_prepare_texts.py` builds [INPUT/materials.zip](INPUT/materials.zip)
and [INPUT/coverage.csv](INPUT/coverage.csv). Add `--fetch` on a fresh
build to fill gaps from public GovInfo. Existing GovInfo downloads are
reused from the ZIP. Use `--db` and `--summaries` to override the local
archive and original Step 1 summary directory. Incremental summaries come
from the Step 1 Qwen ZIP.

- 362 texts came from the original Step 4 files and 761 from the frozen
  bill_text.db archive. The archive uses the original first-match convention
  except for hr3108-108, hr493-110 and hr4872-111. Their first texts were
  Senate amendments. We used the complete enrolled versions from the archive.
- 39 additional texts came from GovInfo's introduced House or Senate versions.
  The coverage file records package IDs and version codes. All 1,162 texts
  are stored in full. The model receives the first 60,000 characters of
  193 long texts, followed by the original truncation notice.
- For hr3692-107 and s3139-107 the original summary field only points to a
  different bill. Both have full text. The summary pointers are preserved
  and flagged in the coverage file.

## 3. Estimate and classify

`python 3_classify_direction.py` only updates [cost_estimate.txt](cost_estimate.txt).
It counts GPT input tokens locally, estimates Opus input using the original
October 1 run's token ratio, and uses average completion lengths from that
run. Standard rates come from [OpenAI](https://developers.openai.com/api/docs/models/gpt-4o)
and [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing).
The old cost report priced Opus at $15/$75 per million input/output tokens.
The estimate uses $5/$25 for Opus 4.6 and $2.50/$10 for GPT-4o.

Only `python 3_classify_direction.py --run` submits paid requests. It uses
the [original prompt](INPUT/tighten_loosen_prompt_9.29.26.md) and the
[original runner's](../../step4_llm_regulation_classify/LLM_on_full_sample/1_run_full_sample_4o_opus.py)
message format, model IDs, temperature 0, 1,000-token output limit and ten
response fields. Each model independently receives only the official title,
summary and text. Topic and selection history are excluded from the prompt.
[OpenAI lists January 14, 2027](https://developers.openai.com/api/docs/deprecations)
as the GPT-4o shutdown date. There is no model substitution.

Paid mode uses OPENAI_API_KEY and ANTHROPIC_API_KEY or the project's
local key file. Each successful model response is saved in
`OUTPUT/checkpoint.sqlite`. Rerunning resumes from these records.
The results CSV, net-effect disagreement workbook and cost report go in
`OUTPUT/`. Back up any edited workbook before regenerating it.

Dependencies include beautifulsoup4, lxml, requests, tiktoken, openai,
anthropic and openpyxl. Run `python test_direction.py` for offline checks
of the original request format, sample overlap, checkpoint and workbook.
