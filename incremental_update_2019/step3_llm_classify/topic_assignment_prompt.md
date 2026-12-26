# Topic Assignment Instructions — Incremental Update 2019

Saved 2026-12-26.  Reconstructed from the user's session-3 message (original
context was lost due to context-window limits); content is accurate to the
instructions as implemented and verified.

---

## Context

The 191 bills in `OUTPUT/incremental_relevant_bills.csv` were retained as
relevant after the Step-3 manual review (December 23, 2026).  They need a
topic assignment (healthcare-related | pension-related | none-related) using
the same methodology and definitions as the original 927 bills.

## Definitions (unchanged from original sample)

**healthcare-related** — group health coverage and its market rules; ACA /
employer-mandate bills; small-business health plans and health-insurance tax
credits; retiree health benefits; COBRA-style continuation; public-program
bills with a group-plan piece.

**pension-related** — pension plans; ERISA retirement-plan rules; PBGC;
retirement-savings vehicles (401k, IRA, pooled employer plans); pension claims
in bankruptcy.

**none-related** — everything else: wage, hour, overtime, minimum wage, equal
pay, child labor, family/medical and paid sick LEAVE (leave is a labor
standard, not health coverage), USERRA/servicemember employment, H-visa wage
rules, training/apprenticeship, misclassification, non-compete / no-poach,
arbitration in employment disputes, worker organizing (NLRA), executive pay,
federal contractor labor standards, and multi-topic bills with substantial
wage content.

## Methodology (7 steps)

1. **Read every CRS summary independently.**  Do not consult the preliminary
   model topic labels (`bill_category_qwen`, `bill_category_4o`,
   `bill_category_opus`) during the initial reading.  Read the summaries in
   7 batches sorted alphabetically by **official title** so reintroductions
   of the same bill sit together.

2. **Assign a topic from the three categories** based solely on the CRS
   summary and the definitions above.

3. **Preserve the original treatment of mixed-topic bills.**  Follow the
   documented precedents (see `4_step3_topic_calls_notes.txt`) rather than
   imposing a universal dominant-purpose rule.  Key precedent: the
   "Protecting Employees and Retirees in Business Bankruptcies Act" family
   is **none-related** because wage-claim priority leads.

4. **Cross-check reintroductions.**  For bills that share an official title
   or summary with an earlier bill (either in the original 927-bill sample
   or earlier in this incremental batch), verify that the topic assignment
   is consistent.  Do not inherit a topic from a title-only collision where
   the official titles differ.

5. **Post-hoc comparison with model labels.**  After all assignments are
   finalized, compare against `bill_category_qwen/4o/opus`.  Flag any bill
   where a non-blank model label differs from the assigned topic.
   Note: `wage_hour` (model label) maps to `none-related` (assigned topic);
   this is not a conflict.

6. **Flag judgment calls separately.**  Bills where the assignment is
   defensible but could go the other way — even if models are unanimous —
   should be flagged with `judgment_call = TRUE` and a note in
   `topic_consistency_flags.csv`.

7. **Produce four deliverables:**
   - `4_assign_topic_incremental.R` — reproducible R script recording all
     assignments as named character vectors; includes topic_reason vector,
     programmatic flags generation, and historical consistency check.
   - `topic_assignment_notes.txt` — methodology, borderline decisions,
     applicable original precedents, and consistency check results.
   - `OUTPUT/incremental_relevant_bills_with_topic.csv` — all 191 bills
     with `topic`, `topic_basis`, and `topic_reason` columns added.
   - `OUTPUT/topic_consistency_flags.csv` — 4 bills flagged, with
     `judgment_call` and `note` columns.

## Constraints

- Retain all 191 bills; do not change relevance decisions.
- Do not modify the original sample (927 bills) or its topic assignments.
- Do not proceed to tightening/loosening classification.
- Do not commit or push changes.
- `topic_basis` value: `"assigned by Claude from CRS summary, 2026-12-24
  (lists in 4_assign_topic_incremental.R; reasoning in topic_assignment_notes.txt)"`
