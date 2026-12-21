# Prompt Changelog — 8_llm_categorize_VT27_bills_prompt.md

This file covers the full prompt evolution history. v1 originated in the VT22 classification effort (`7_llm_categorize_VT22_bills_prompt.md`); the fixes made there were carried over wholesale when the schema was expanded to 27 categories. v2 and v3 are VT27-era revisions.

---

## v4 — 2026-06-08

**Motivation:** The opening instruction and Cat 1 used the phrase "private companies/employers", which could be misread as excluding large publicly-traded corporations (e.g., ExxonMobil, JPMorgan, Boeing) — the primary targets of Violation Tracker. The intended distinction is non-governmental vs. governmental, not privately-held vs. publicly-traded.

### Changes

**Opening instruction**
- Replaced "against private companies and employers" with an explicit clarification: "against companies and employers — whether privately-held or publicly-traded. The key distinction is non-governmental: government agencies, military branches, and public-sector entities are excluded, but large publicly-traded corporations are squarely within scope."

**Category 1 — Wage Hour & Benefits**
- Replaced "private employer or company" with "non-governmental employer or company" to match the clarified framing.

**Note:** This is a clarification of existing intent, not a scope change. The v3 full rerun output (`llm_bill_VT27_category_combined_v3.csv`) was produced under the old wording but reflects the same intended scope.

---

## v3 — 2026-06-07

**Motivation:** Sanity test on 199 targeted false-positive bills showed v2 fixes were partially effective. Cat 15 improved 67% (77→25), but Cat 1 got worse (52→59) because enumerating exclusions caused the model to pattern-match more aggressively. Cats 10 and 24 barely improved (defense/intelligence bills still leaking through).

### Changes

**Category 1 — Wage Hour & Benefits**
- Replaced negative exclusion list with positive framing: "ONLY applies when a private employer or company is the subject accused of violating wage and hour law"
- Removed the enumerated exclusion list (GI Bill, VA healthcare, etc.) which backfired in v2 by triggering more pattern-matching
- Added affirmative statement that government-administered benefits for service members/veterans "do not involve private employer misconduct and do not qualify"

**Category 10 — Securities & Investor Protection**
- Added explicit exclusion of defense authorization bills and military procurement legislation, in addition to the existing intelligence/surveillance exclusion
- Replaced "even if financial record production is mentioned" with broader "even if they contain financial oversight, contractor accountability, or business record provisions"

**Category 15 — Competition-related Offenses**
- Added title-pattern-level exclusion: bills whose titles contain phrases like "suspend temporarily the duty on", "reduce the duty on", "extend the suspension of duty on", or "amend the Harmonized Tariff Schedule" are categorically excluded
- Added defense authorization bills to the exclusion list

**Category 24 — Government Reporting & Compliance**
- Added defense authorization bills, military appropriations, intelligence agency budgets, and FISA/surveillance reform legislation to the explicit exclusion list

### Sanity test results (199 targeted false-positive bills, v1 → v3)

| Category | v1 tagged | v3 tagged | Dropped |
|---|---|---|---|
| Cat 15 — Competition-related Offenses | 77 | 23 | −70% |
| Cat 1 — Wage Hour & Benefits | 52 | 41 | −21% |
| Cat 24 — Govt Reporting & Compliance | 75 | 57 | −24% |
| Cat 10 — Securities & Investor Protection | 53 | 48 | −9% |
| **Overall (any target cat)** | **199** | **125** | **−37%** |

Cat 15 improvement is substantial. The 3 remaining tariff hits (hr5353-106, hr4555-114, s796-110) are Tariff Act Section 304 / anti-dumping bills that may be legitimate competition cases rather than routine duty suspensions. Cats 1, 10, and 24 are hitting a ceiling: persistent false positives are concentrated in defense authorization and intelligence appropriation bills that the model refuses to exclude regardless of prompt wording. Several Cat 24 survivors (FEC bills, s2098-115 CFIUS, s2738-114 Lobbying Disclosure) are correct hits. Further prompt iteration assessed as yielding diminishing returns; v3 approved for full rerun.

---

## v2 — 2026-06-07

**Motivation:** Spot-check of a random 500-bill sample from `llm_bill_VT27_category_combined.csv` revealed systematic over-assignment in four categories, producing a large number of false positives.

### Category 1 — Wage Hour & Benefits

**Problem observed:** 82/500 sampled bills were tagged, many incorrectly. Veterans/military bills kept getting assigned despite the existing exclusion. Examples: Filipino Veterans Fairness Act, Agent Orange Veterans' Disabled Children's Benefits Act, GI Bill accelerated payment bills, VA nurse scholarship programs, Guaranteed Benefits for Our Troops Act, Peace Corps Reauthorization Act (readjustment allowance).

**Root cause:** The prior exclusion said "veterans benefits" but the model still matched on the word "benefits" or "allowance" appearing in military/VA contexts.

**Change:** Expanded the exclusion to explicitly enumerate excluded benefit types: GI Bill educational assistance, military compensation, VA healthcare, readjustment allowances for service members, Peace Corps volunteer allowances. Added "even if the word 'benefits' or 'allowance' appears" to prevent surface-form matching.

### Category 10 — Securities & Investor Protection

**Problem observed:** False positives on intelligence/surveillance bills. Examples: hr754-112 (Intelligence Authorization Act FY2011), s1123-114 (USA FREEDOM Act / FISA reform). Both involve "business records" language that the model mapped to financial/securities contexts.

**Change:** Added explicit exclusion: does NOT include intelligence appropriations, surveillance reform legislation, or government national security authorities, even if financial record production or business record access is mentioned.

### Category 15 — Competition-related Offenses

**Problem observed:** The most severe over-assignment — 117/500 sampled bills were tagged. The majority were routine Miscellaneous Tariff Bill items (temporary duty suspension on chemicals, golf club putter heads, etc.) and general agriculture bills (farm direct-payment flexibility, emergency disaster assistance to farmers). These are Congressional policy adjustments, not enforcement actions against companies.

**Root cause:** The phrase "customs and trade violations including duty evasion" caused the model to tag any bill mentioning tariffs, duties, or trade — regardless of whether it involved actual enforcement against a company.

**Change:** Rewrote the trade/customs clause to say "enforcement against companies caught evading duties." Added explicit exclusions for routine tariff legislation (temporary duty suspensions, tariff schedule amendments, Miscellaneous Tariff Bill items) and general agriculture subsidy/commodity/farm program bills.

### Category 24 — Government Reporting & Compliance

**Problem observed:** 79/500 sampled bills were tagged. Many were government administrative reporting bills with no connection to corporate compliance: Secretary of Energy reporting to Congress, National Weather Service Duties Act, military intelligence authorization acts.

**Root cause:** The model generalized "reporting requirements" broadly; the prior exclusion only barred military affairs and defense policy but left open all other government reporting.

**Change:** Added affirmative scope statement ("Covers ONLY these narrow FEC/CFIUS/lobbying disclosure contexts") and expanded exclusions to bar agency/departmental reports to Congress, environmental permitting reports, and government administrative procedures.

---

## v1 — 2026-06-05 (originated in VT22 prompt)

**Note:** This revision was first applied to the 22-category prompt (`7_llm_categorize_VT22_bills_prompt.md`) and carried over into the VT27 prompt at the time of the schema expansion. Category numbers below reflect the VT22 numbering; Cat 19 (Govt Reporting & Compliance) became Cat 24 in VT27. Cats 1 and 8 have the same numbers in both schemas.

**Motivation:** Quality check on a random sample of 500 classified VT22 bills revealed systematic over-assignment in three categories. Root cause: the model was interpreting category labels too broadly rather than anchoring on corporate enforcement context.

### Opening instruction
- Removed "exactly one of the 22 categories" (output format already supports multiple categories)
- Added explicit framing: categories reflect *corporate misconduct* targeted by government enforcement (DOJ, SEC, EPA, OSHA, FTC, etc.) against private companies and employers
- Added explicit guidance that bills about immigration, foreign affairs, military/veterans affairs, general education policy, and government administration almost never qualify

### Category 1 — Wage Hour & Benefits
- Added "employment benefits" to clarify the type of benefit in scope (wages, ERISA pensions, FMLA)
- Added explicit exclusion: veterans benefits, immigration status benefits, and government social program entitlements do not qualify — the exclusion is on benefit *type*, not employer type, since OSHA/WARN can apply to public sector employers too
- *Problem observed:* immigration bills (e.g., TPS acts, naturalization), veterans assistance bills, and foreign affairs bills were being pulled in due to broad interpretation of "benefits"

### Category 8 — Campus Safety
- Added "specifically" to reinforce the Clery Act-only scope
- Added real-world examples (Michigan State/Nassar, Penn State/Sandusky) to anchor the model
- Added explicit exclusion: general K-12/higher education policy, curriculum standards, teacher recruitment, and school funding do not qualify
- *Problem observed:* nearly all Campus Safety assignments in the sample (14/15) were general education bills with no Clery Act connection

### Category 19 — Government Reporting & Compliance (Cat 24 in VT27)
- Added explicit exclusion: military affairs, defense policy, and government administrative restructuring do not qualify
- *Problem observed:* military base closure bills and National Guard restructuring bills were being assigned to this category
