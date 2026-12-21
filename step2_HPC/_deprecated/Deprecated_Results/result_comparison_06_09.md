# Prompt Comparison Results — Cat 1 (Wage Hour & Benefits)

Tracking classification quality across prompt versions on the 1,000-bill sample (`INPUT/SAMPLE_1000/`).

---

## With raw VT in prompt

**Prompt:** `8_llm_categorize_VT27_bills_prompt_06_09.md` (Cat 1 includes raw 100-row VT enforcement CSV)
**Run:** job 1139422, 3 tasks on c014, output `llm_bill_VT27_category_outputs_sample1000/`
**Combined output:** `OUTPUT/llm_bill_VT27_category_sample1000.csv`

### Cat 1 volume

| | Count | % of 1,000 bills |
|---|---|---|
| Tagged Cat 1 | 206 | 20.6% |
| Likely true positives | 98 | 48% of Cat 1 |
| Likely false positives | 108 | **52% of Cat 1** |

### Main false positive patterns

- **Armed Forces & Veterans (39 bills)** — VA healthcare appropriations, military pay, veterans benefits
- **Health (52 bills)** — Medicare/Medicaid/Social Security amendments miscategorized
- **Government Operations (14 bills)** — federal employee pay, civil service benefits
- **Social Welfare (7 bills)** — TANF, Social Security

### False positive examples

1. **hr4423-108** (Armed Forces) — VA appropriations bill funding VA hospitals, nursing homes, and medical research. Pure government spending on veterans healthcare; no employer misconduct anywhere.
2. **s630-110** (Health) — Medicare payment rate bill adjusting how Medicare Advantage organizations reimburse rural hospitals. About government reimbursement rates, not employer wage/benefit violations.
3. **hr3382-112** (Government Operations) — Smoking ban in federal buildings. Unrelated to wages or benefits.

### Assessment

The exclusion language ("government employee compensation, military pay, veterans' healthcare...") is not preventing these false positives. The model appears to over-trigger on the word "benefits" in Medicare/VA/military contexts. The raw VT CSV baked into Cat 1 may be broadening the model's association with "health" and "benefits" topics, worsening precision relative to prior runs.

---

*Next: compare against a version without raw VT data in the prompt, or with tighter exclusion language.*

---

## Without raw VT in prompt

**Prompt:** `8_llm_categorize_VT27_bills_prompt_06_09.md` (Cat 1 description only — raw VT CSV removed)
**Run:** job 1139546, 3 concurrent tasks on c014, output `llm_bill_VT27_category_outputs_sample1000/`
**Combined output:** `OUTPUT/llm_bill_VT27_category_sample1000_novec.csv`

### Cat 1 volume

| | Count | % of 1,000 bills |
|---|---|---|
| Tagged Cat 1 | 155 | 15.5% |
| Likely true positives (Labor & Employment PA) | 16 | ~10% of Cat 1 |
| Likely false positives (Armed Forces/Health/GovtOps/SocWelfare) | 86 | ~56% of Cat 1 |
| Ambiguous (Taxation, Commerce, Immigration, etc.) | 53 | ~34% of Cat 1 |

### Main false positive patterns

- **Armed Forces & Veterans (34 bills)** — VA healthcare appropriations, military vocational rehab, veterans benefits
- **Health (33 bills)** — Coal miners' benefit funds, EMS legislation, Medicare amendments
- **Taxation (27 bills)** — Employer tax credits for benefits/training (not wage enforcement)
- **Government Operations (13 bills)** — Witness protection, federal agency reporting requirements

### False positive examples

1. **hr4713-106** (Health) — Amends IRC and Surface Mining Act to restore financing stability to coal miners' benefits funds. About government trust fund solvency, not employer wage violations.
2. **hr4423-108** (Armed Forces) — VA appropriations for FY2005 (same as prior run — exclusion language still not preventing this).
3. **s2285-109** (Government Operations) — Witness, victim, and informant protection bill. No wage/benefit employer misconduct anywhere.

### Assessment vs. "With raw VT" run

Removing the raw VT CSV reduced total Cat 1 tags from 206 → 155 (a 25% reduction), but precision did not meaningfully improve: FP rate stayed around 55%+ when looking at clearly misclassified policy areas. The exclusion language for VA/military/government benefits is still not reliable. The main driver appears to be the model latching onto "benefits," "employee," or "pension" keywords in bill subjects regardless of context.

---

*Next: consider strengthening exclusion language (negative examples inline) or a post-hoc filter step for Armed Forces and Health policy areas.*

---

## With raw VT + negative examples inline

**Prompt:** `_deprecated/Deprecated Prompt/8_llm_categorize_VT27_bills_prompt_06_09_with_rawVT.md` (Cat 1 includes raw 100-row VT CSV + 6 inline negative examples)
**Run:** job 1140130, 3 concurrent tasks on c014, output `llm_bill_VT27_category_outputs_sample1000_w_exc/`
**Combined output:** `OUTPUT/llm_bill_VT27_category_sample1000_w_exc.csv`

### Cat 1 volume

| | Count | % of 1,000 bills |
|---|---|---|
| Tagged Cat 1 | 213 | 21.3% |
| Likely true positives (Labor & Employment PA) | 18 | ~8% of Cat 1 |
| Likely false positives (Armed Forces/Health/GovtOps/SocWelfare) | 110 | ~52% of Cat 1 |
| Ambiguous (Taxation, Commerce, etc.) | 85 | ~40% of Cat 1 |

### Assessment

Adding negative examples **did not help** — Cat 1 volume actually increased from 213 vs. 155 in the no-VT run. The raw VT CSV appears to overwhelm the negative examples: the model picks up broad "benefits/health/employee" associations from the CSV rows and over-applies them regardless of the exclusion language. The negative examples are being ignored or outweighed by the signal from the raw data.

### Three-way comparison

| Run | Tagged Cat 1 | Likely TPs | Likely FPs | FP rate |
|---|---|---|---|---|
| With raw VT in prompt | 206 (20.6%) | ~98 | ~108 | ~52% |
| Without raw VT | 155 (15.5%) | ~16 | ~86 | ~56% |
| With raw VT + negative examples | 213 (21.3%) | ~18 | ~110 | ~52% |

**Key takeaway:** The raw VT CSV consistently inflates Cat 1 volume and does not improve precision. The plain `06_09` prompt (no VT data) tags fewer bills overall but still has a high FP rate driven by Armed Forces (39), Health (33), and Taxation (27) policy areas. The exclusion language alone — and negative examples alongside raw VT data — are both insufficient. A post-hoc policy_area filter is likely the most reliable fix.

---

*Next: apply a post-hoc filter dropping Cat 1 bills whose policy_area is Armed Forces, Health (unless subjects contain explicit wage/overtime/pension keywords), Government Operations, or Social Welfare.*
