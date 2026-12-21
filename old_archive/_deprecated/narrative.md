# Narrative: Model Selection and Classification Pipeline

## Pipeline Overview

Bill classification proceeds in two stages. In the first stage, all ~94,000 U.S. Congressional bills in the dataset are screened by a locally-hosted open-source language model running on a university HPC cluster. Bills are classified against a detailed prompt specifying the wage, hour, and benefit violation category; each bill receives a binary flag (related or not), a bill type (`enforcement`, `tax_credit_introduction`, or `tax_credit_removal`), a subcategory (`wage_hour`, `pension`, or `healthcare`), and a one-sentence reason. Bills the first-stage model flags as related are passed to a second stage, where two leading proprietary models independently re-classify the same bills using the same prompt. Bills on which both proprietary models agree are treated as confirmed classifications; bills on which they disagree are flagged for manual review by the research team.

This two-stage design reflects a practical trade-off: the first stage needs to be fast and cheap enough to screen ~94,000 bills, while the second stage prioritizes precision and serves as a cross-model validation on the much smaller flagged subset.

---

## Stage 1: Open-Source Model Selection

### Models Evaluated

We evaluated two state-of-the-art open-source language models, both among the top-performing publicly available models at the time of this project:

- **Qwen3.6-27B** (Alibaba, released April 2026) — a 27-billion-parameter dense multimodal model.
- **Gemma 4 31B** (Google DeepMind, released April 2026) — a 31-billion-parameter multimodal model.

Both models were served locally on the cluster's NVIDIA A100 GPU nodes, using the same quantization level (Q4_K_M) and a shared context window of 8,192 tokens.

---

### Accuracy Comparison

We compared both models on a 1,000-bill stratified sample using the same classification prompt. The two models achieved a **99.2% agreement rate** (992 out of 1,000 bills classified identically), with only 8 total disagreements — 7 where Gemma flagged a bill as related to wage, hour, and benefit violations that Qwen did not, and 1 where Qwen flagged and Gemma did not. Among the 23 bills both models agreed were related to wage, hour, and benefit violations, `bill_type` assignments (`enforcement`, `tax_credit_introduction`, or `tax_credit_removal`) were **100% identical**.

| Metric | Value |
|---|---|
| Bills compared | 1,000 |
| Agreement rate | 99.2% |
| Both flag as wage/hour/benefit | 23 |
| Neither flags | 969 |
| Disagreements | 8 |
| Parse errors | 0 (both models) |

The 8 disagreements were not random noise. Qwen showed a systematic tendency to over-apply exclusion rules to ERISA-governed plans, occasionally labeling employer pension and health plan bills as "general tax policy" rather than recognizing them as private employer obligations covered by ERISA. This was a prompt-addressable issue: subsequent prompt revisions explicitly clarified ERISA scope — later versions added a "DO qualify" section directly naming ERISA amendments to employer-sponsored group health plans as qualifying, and added clarifying text distinguishing ERISA employer obligations from general insurance market regulation.

---

### Speed Comparison

Under our cluster configuration, Qwen3.6-27B ran substantially faster than Gemma 4 31B:

| | Qwen3.6-27B | Gemma 4 31B |
|---|---|---|
| Prompt evaluation | ~1,200 tok/sec | ~3.5 tok/sec |
| Generation | ~43 tok/sec | ~1.0 tok/sec |
| **Observed speedup** | **~20×** | — |

Both models were run under identical serving conditions on Yale University's HPC cluster — same quantization level (Q4_K_M), same GPU (NVIDIA A100), and same context length (8,192 tokens). The observed speed gap likely reflects differences in how each model's architecture is supported under our specific cluster configuration, rather than an inherent property of the models themselves.

---

### Decision

Given near-identical classification accuracy (99.2% agreement) and a substantially faster throughput, **Qwen3.6-27B was selected for the full production run** over the entire ~94,000-bill dataset. The full run completed in under 12 hours across 10 parallel A100 GPU jobs, whereas an equivalent Gemma 4 run would have required several weeks of compute time.

---

## Stage 2: Proprietary Model Validation

### Models Used

Bills flagged by Qwen in Stage 1 (2,529 bills) were re-classified independently by two proprietary models:

- **GPT-4o** (OpenAI) — one of the leading general-purpose large language models at the time, widely used as a benchmark for classification tasks.
- **Claude Opus** (Anthropic) — Anthropic's highest-capability model tier, prioritizing precision and adherence to detailed instructions over throughput.

### Justification for Claude Opus over Claude Sonnet

We initially evaluated both Claude Opus and Claude Sonnet on a 5,000-bill subsample. The two models agreed on 84.3% of bills (118 out of 140 flagged by either model), with Sonnet flagging slightly more bills overall (128 vs. 124 for Opus). The pattern of disagreements showed that Sonnet was systematically more permissive — more likely to flag borderline bills that Opus did not. For a research classification task where false positives (incorrectly including non-qualifying bills) carry a higher cost than false negatives at the margin, the more conservative model is preferable. Claude Opus was therefore selected over Sonnet for Stage 2.

### Disagreement and Manual Review

Of the 2,529 Qwen-flagged bills, GPT-4o and Claude Opus disagreed on **642 bills** (25.4%). Among bills introduced in 2010 or later — the period relevant to our primary analysis — the disagreement set narrows to **302 bills**, which were flagged for manual review by the research team.

| Metric | Value |
|---|---|
| Qwen-flagged bills (Stage 1 output) | 2,529 |
| GPT-4o vs. Opus disagreements (all years) | 642 (25.4%) |
| Disagreements, introduced ≥ 2010 | 302 |
| Sent for manual review | 302 |
