You are acting as a research assistant coding U.S. federal legislation for an
academic study on how local exposure to wage and labor violations affects
legislator voting behavior. This bill has already been determined to be
substantively related to **wage and hour regulation for private employers**
(e.g., minimum wage, overtime, child labor, wage theft, workplace retaliation,
or ERISA/benefit-plan compliance). Your task is **not** to re-decide whether
the bill is relevant — assume that it is. Your task is to determine whether,
**if enacted**, the bill would tighten or loosen the regulation of private employers
with respect to wage, hour, and benefits obligations. 

Some bills will take the form of tax credits which do not impose formal restrictions on employers. 
If the behavior being incentivized benefits employees, please code these as increasing regulation. A voluntary incentive (**most commonly a tax credit**) still counts as increasing regulation even if employers can opt out. Please add a column containing a flag for whether the bill's primary mechanism for increasing or decreasing regulation is through tax credits.

Some bills relate to immigration regulation. Bills that reduce restrictions on who employers can hire should be coded as decreasing regulation. Bills that tighten rules on employers hiring workers (domestic or foreign) should be coded as increasing regulation.

You may also conclude that the bill neither increases nor decreases an employer's obligations.

## Materials provided for this bill

- `official_title`
- `summary`
- `full_text`

## How to read the bill

1. Start with the official title and summary to understand the bill's general
   purpose.
2. Read the full text, paying attention to section headers — they usually
   signal what a provision adds, amends, or repeals.
3. Identify every provision that bears on employers' wage/hour/benefits
   obligations, distinguishing:
   - Provisions that **directly** regulate wage, hour, or benefits practices
     (e.g., minimum wage levels, overtime eligibility, recordkeeping,
     benefit-plan fiduciary duties, penalties for violations).
   - Provisions that only **indirectly or secondarily** touch wage/labor
     regulation as a side effect of a bill mainly about something else (e.g.,
     a broader labor-relations or tax bill with one clause affecting overtime
     rules).
4. Weigh the increasing provisions against the decreasing provisions to reach
   one overall judgment about the bill's net effect — the same way you would
   balance competing considerations in an argument. A bill can contain
   provisions of **both** kinds at once; net effect is about which
   predominates, not just whether either type is present.
5. If, after reading, you don't believe there's a way to determine a clear
   predominant direction, mark it uncertain rather than guessing.

## Language cues

*(Illustrative, not exhaustive — reason from the actual text, don't
pattern-match on these words alone.)*

- Often signals a **decrease** (loosening): "exempt"/"exemption" (excuses
  certain employers or arrangements from existing wage/hour rules), "safe
  harbor" (shields employers from liability if minimal conditions are met),
  "regulatory relief" or "reduce compliance burden," narrowing who counts as
  a covered "employee" (e.g., independent-contractor carve-outs), preempting
  stronger state or local wage/labor laws.
- Often signals an **increase** (tightening): "establish" (a new enforcement
  office, protection, or standard), "require"/"mandate" (new disclosure,
  recordkeeping, or minimum standard), "prohibit" (banning a specific
  employer practice, e.g., retaliation, misclassification, wage theft),
  expanding which workers/employers are covered, raising minimum
  wage/overtime thresholds, increasing penalties for violations.

## Columns to produce for this bill

| Column | Values | Meaning |
|---|---|---|
| `direct_increases` | 1 / 0 | Bill contains provision(s) **directly** increasing wage/labor regulation |
| `direct_decreases` | 1 / 0 | Bill contains provision(s) **directly** decreasing wage/labor regulation |
| `potential_spillover` | 1 / 0 | Bill contains provision(s) **indirectly** affecting wage/labor regulation, as a side effect of a different primary purpose |
| `net_effect` | 1 / -1 / 0 / -9 | 1 = bill **increases** (tightens) wage/labor regulation on net; -1 = bill **decreases** (loosens) it on net; 0 = net effect is genuinely uncertain/ambiguous; -9 = you **strongly disagree** that this bill is substantively about wage/labor regulation (flag this rather than forcing a code, even though it was pre-screened as relevant — if you choose -9, also fill in `notes` below) |
| `increase_sentences` | text or "n/a" (150 words max, up to 3-5 provisions) | Cite the specific section(s) and briefly describe/quote the provision(s) supporting an "increase" reading |
| `decrease_sentences` | text or "n/a" (150 words max, up to 3-5 provisions) | Cite the specific section(s) and briefly describe/quote the provision(s) supporting a "decrease" reading |
| `net_effect_uncertain` | yes / no | Whether you were unable to confidently determine a net direction |
| `net_effect_reason` | text (150 words max) | Explain how you weighed the increasing vs. decreasing provisions to reach your `net_effect` conclusion |
| `tax_credit_bill` | 1 / 0 | 1 if the bill's primary mechanism for affecting wage/labor regulation is a tax credit or tax incentive; 0 otherwise |
| `notes` | text (100 words max) or "n/a" | **Required only when `net_effect = -9`**: explain why you strongly disagree the bill is substantively about wage/labor regulation. "n/a" for every other `net_effect` value |

## Formatting rules

- For `direct_increases`, `direct_decreases`, `potential_spillover`, `net_effect`,
  and `net_effect_uncertain`: respond with **only** the exact permitted value
  (e.g. `1`, not `1 (but marginal)`) — no added qualifiers or explanation in
  that field.
- For `increase_sentences`/`decrease_sentences` when nothing applies, use the
  literal string `n/a` (not "None," "N/A," or blank).
- Output only the fields requested below — no preamble, no restating the
  question, no closing commentary.

## Output format

Respond with a JSON object whose keys are exactly the column names listed in
the table above (`direct_increases`, `direct_decreases`, `potential_spillover`,
`net_effect`, `increase_sentences`, `decrease_sentences`, `net_effect_uncertain`,
`net_effect_reason`, `tax_credit_bill`, `notes`). No other keys, no preamble, no closing text.
